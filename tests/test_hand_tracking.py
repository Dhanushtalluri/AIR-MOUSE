"""MediaPipe tracker integration tests with a fully controlled task double."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import air_mouse.hand_tracking.tracker as tracker_module
from air_mouse.exceptions import HandLandmarkerModelError, HandTrackerError
from air_mouse.hand_tracking import Hand, HandTracker, Landmark


class FakeLandmarker:
    """Return queued fake task results and record lifecycle calls."""

    def __init__(self, results: list[object]) -> None:
        self.results = iter(results)
        self.timestamps: list[int] = []
        self.closed = False

    def detect_for_video(self, _image: object, timestamp_ms: int) -> object:
        self.timestamps.append(timestamp_ms)
        result = next(self.results)
        if isinstance(result, Exception):
            raise result
        return result

    def close(self) -> None:
        self.closed = True


def make_result(hand_count: int = 1) -> SimpleNamespace:
    points = [SimpleNamespace(x=i / 20, y=(20 - i) / 20, z=-0.01) for i in range(21)]
    landmarks = [points for _ in range(hand_count)]
    handedness = [
        [SimpleNamespace(category_name="Left", score=0.91)]
        for _ in range(hand_count)
    ]
    return SimpleNamespace(hand_landmarks=landmarks, handedness=handedness)


def install_fake_mediapipe(
    monkeypatch: pytest.MonkeyPatch,
    model_file: Path,
    results: list[object],
) -> FakeLandmarker:
    instance = FakeLandmarker(results)
    factory = SimpleNamespace(create_from_options=lambda _options: instance)
    vision = SimpleNamespace(
        HandLandmarker=factory,
        RunningMode=SimpleNamespace(VIDEO="video"),
        HandLandmarkerOptions=lambda **kwargs: SimpleNamespace(**kwargs),
    )
    fake_mp = SimpleNamespace(
        tasks=SimpleNamespace(BaseOptions=lambda **kwargs: kwargs, vision=vision),
        Image=lambda **kwargs: SimpleNamespace(**kwargs),
        ImageFormat=SimpleNamespace(SRGB="srgb"),
    )
    monkeypatch.setattr(tracker_module, "mp", fake_mp)
    monkeypatch.setattr(tracker_module, "project_path", lambda _path: model_file)
    return instance


def test_hand_and_landmark_invariants() -> None:
    points = tuple(Landmark(float(i), 0.5, -0.1) for i in range(21))
    hand = Hand(index=0, handedness="Left", confidence=0.8, landmarks=points)
    assert len(hand.landmarks) == 21
    with pytest.raises(ValueError, match="exactly 21"):
        Hand(0, "Left", 0.8, points[:-1])
    with pytest.raises(ValueError, match="between 0 and 1"):
        Hand(0, "Left", 1.1, points)
    with pytest.raises(ValueError, match="negative"):
        Hand(-1, "Left", 0.8, points)


def test_tracker_initializes_and_returns_all_normalized_landmarks(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    model = tmp_path / "model.task"
    model.touch()
    fake = install_fake_mediapipe(monkeypatch, model, [make_result(2)])
    tracker = HandTracker(model, num_hands=2, clock_ms=lambda: 100)

    hands = tracker.detect(np.zeros((4, 6, 3), dtype=np.uint8))
    assert len(hands) == 2
    assert len(hands[0].landmarks) == 21
    assert hands[0].landmarks[8] == Landmark(0.4, 0.6, -0.01)
    assert hands[0].handedness == "Left"
    assert hands[0].confidence == pytest.approx(0.91)
    assert tracker.last_hands == tuple(hands)
    assert fake.timestamps == [100]


def test_tracker_timestamps_are_strict_and_tracking_loss_clears_state(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    model = tmp_path / "model.task"
    model.touch()
    fake = install_fake_mediapipe(
        monkeypatch,
        model,
        [make_result(), SimpleNamespace(hand_landmarks=[], handedness=[])],
    )
    tracker = HandTracker(model, clock_ms=lambda: 5)
    assert tracker.detect(np.zeros((2, 2, 3), dtype=np.uint8))
    assert tracker.detect(np.zeros((2, 2, 3), dtype=np.uint8)) == []
    assert tracker.last_hands == ()
    assert fake.timestamps == [5, 6]


@pytest.mark.parametrize(
    "frame",
    [
        np.zeros((3, 3), dtype=np.uint8),
        np.zeros((3, 3, 4), dtype=np.uint8),
        np.zeros((3, 3, 3), dtype=np.float32),
        np.zeros((0, 3, 3), dtype=np.uint8),
    ],
)
def test_tracker_rejects_invalid_frame_arrays(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    frame: np.ndarray,
) -> None:
    model = tmp_path / "model.task"
    model.touch()
    install_fake_mediapipe(monkeypatch, model, [])
    tracker = HandTracker(model)
    with pytest.raises(ValueError):
        tracker.detect(frame)


def test_tracker_wraps_runtime_errors_and_closes_idempotently(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    model = tmp_path / "model.task"
    model.touch()
    fake = install_fake_mediapipe(monkeypatch, model, [RuntimeError("bad frame")])
    tracker = HandTracker(model)
    with pytest.raises(HandTrackerError, match="failed to process"):
        tracker.detect(np.zeros((2, 2, 3), dtype=np.uint8))
    assert tracker.last_hands == ()
    tracker.close()
    tracker.close()
    assert fake.closed
    with pytest.raises(HandTrackerError, match="closed"):
        tracker.detect(np.zeros((2, 2, 3), dtype=np.uint8))
    with pytest.raises(HandTrackerError, match="cannot be reused"):
        tracker.__enter__()


def test_tracker_model_loading_and_confidence_validation(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing.task"
    with pytest.raises(HandLandmarkerModelError, match="not found"):
        HandTracker(missing)
    model = tmp_path / "model.task"
    model.touch()
    with pytest.raises(ValueError, match="num_hands"):
        HandTracker(model, num_hands=3)
    with pytest.raises(ValueError, match="min_tracking_confidence"):
        HandTracker(model, min_tracking_confidence=1.1)

    fake = install_fake_mediapipe(monkeypatch, model, [])
    del fake
    monkeypatch.setattr(
        tracker_module.mp.tasks.vision,
        "HandLandmarker",
        SimpleNamespace(
            create_from_options=lambda _options: (_ for _ in ()).throw(
                OSError("bad model")
            )
        ),
    )
    with pytest.raises(HandLandmarkerModelError, match="Unable to load"):
        HandTracker(model)


def test_draw_annotates_without_mutating_original_frame() -> None:
    frame = np.zeros((80, 100, 3), dtype=np.uint8)
    hand = Hand(
        0,
        "Left",
        0.95,
        tuple(Landmark(i / 20, i / 20, 0.0) for i in range(21)),
    )
    tracker = object.__new__(HandTracker)
    result = tracker.draw(frame, [hand])
    assert result.shape == frame.shape
    assert np.any(result != frame)
    assert not np.any(frame)


def test_tracker_skips_malformed_hands_and_missing_handedness(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    model = tmp_path / "model.task"
    model.touch()
    good_points = [SimpleNamespace(x=0.2, y=0.3, z=0.0) for _ in range(21)]
    result = SimpleNamespace(
        hand_landmarks=[good_points, good_points[:-1]],
        handedness=[],
    )
    install_fake_mediapipe(monkeypatch, model, [result])
    tracker = HandTracker(model)
    found = tracker.detect(np.zeros((2, 2, 3), dtype=np.uint8))
    assert len(found) == 1
    assert found[0].handedness == "Unknown"
    assert found[0].confidence == 0.0

