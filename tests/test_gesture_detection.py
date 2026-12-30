"""Unit tests for landmark geometry and configurable gesture detectors."""

from __future__ import annotations

from dataclasses import replace

import pytest

from air_mouse.gestures.context import GestureContext
from air_mouse.gestures.detectors import (
    ClosedFistDetector,
    CursorMovementDetector,
    DetectorFactory,
    DoublePinchDetector,
    Finger,
    FingerPose,
    FingerStateDetector,
    FingerStates,
    GestureDetectionConfig,
    OpenPalmDetector,
    PinchDetector,
    PinchHoldDetector,
    ThumbsUpDetector,
    TwoFingerScrollDetector,
    VictorySignDetector,
    ZoomDetector,
    angle_degrees,
    distance,
    hand_size,
    normalized_distance,
)
from air_mouse.hand_tracking import Hand, Landmark


def make_hand(
    *,
    index: int = 0,
    center_x: float = 0.0,
    center_y: float = 0.5,
    pinch_gap: float = 0.1,
    confidence: float = 0.9,
) -> Hand:
    points = [Landmark(center_x, center_y, 0.0) for _ in range(21)]
    points[5] = Landmark(center_x - 0.5, center_y, 0.0)
    points[17] = Landmark(center_x + 0.5, center_y, 0.0)
    points[4] = Landmark(center_x, center_y, 0.0)
    points[8] = Landmark(center_x + pinch_gap, center_y, 0.0)
    points[12] = Landmark(center_x + 0.2, center_y, 0.0)
    return Hand(index, "Left", confidence, tuple(points))


def context(*hands: Hand, timestamp: float = 0.0) -> GestureContext:
    return GestureContext(tuple(hands), timestamp=timestamp)


def states(
    thumb: FingerPose,
    index: FingerPose,
    middle: FingerPose,
    ring: FingerPose,
    pinky: FingerPose,
) -> FingerStates:
    return FingerStates(thumb, index, middle, ring, pinky)


def test_geometry_and_hand_normalization() -> None:
    first = Landmark(0.0, 0.0, 0.0)
    second = Landmark(3.0, 4.0, 12.0)
    assert distance(first, second) == pytest.approx(5.0)
    assert distance(first, second, include_depth=True) == pytest.approx(13.0)
    assert angle_degrees(
        Landmark(-1, 0, 0), Landmark(0, 0, 0), Landmark(1, 0, 0)
    ) == 180
    assert angle_degrees(first, first, second) == 0
    hand = make_hand(pinch_gap=0.2)
    assert hand_size(hand) == pytest.approx(1.0)
    assert normalized_distance(hand, 4, 8) == pytest.approx(0.2)


def test_finger_angle_classification_and_states() -> None:
    hand = make_hand()
    points = list(hand.landmarks)
    points[5], points[6], points[7] = (
        Landmark(0, 0, 0), Landmark(1, 0, 0), Landmark(2, 0, 0)
    )
    points[9], points[10], points[11] = (
        Landmark(0, 0, 0), Landmark(1, 0, 0), Landmark(1, 1, 0)
    )
    points[13], points[14], points[15] = (
        Landmark(1, 0, 0), Landmark(0, 0, 0), Landmark(1, 0, 0)
    )
    result = FingerStateDetector().classify(replace(hand, landmarks=tuple(points)))
    assert result.pose(Finger.INDEX) is FingerPose.EXTENDED
    assert result.pose(Finger.MIDDLE) is FingerPose.BENT
    assert result.pose(Finger.RING) is FingerPose.CURLED
    assert result.all_extended((Finger.INDEX,))
    assert not result.all_curled((Finger.INDEX, Finger.RING))


def test_detection_config_validation_and_mapping() -> None:
    config = GestureDetectionConfig.from_mapping({"pinch_threshold": 0.25})
    assert config.pinch_threshold == 0.25
    for kwargs in (
        {"pinch_threshold": 0.6, "pinch_release_threshold": 0.5},
        {"double_pinch_min_interval": 0.5, "double_pinch_max_interval": 0.4},
        {"finger_curl_angle": 155},
        {"thumb_up_vertical_margin": -0.1},
        {"minimum_hand_confidence": 1.1},
        {"cursor_landmark_index": 21},
    ):
        with pytest.raises(ValueError):
            GestureDetectionConfig(**kwargs)


def test_cursor_detector_selects_high_confidence_and_handles_tracking_loss() -> None:
    detector = CursorMovementDetector()
    low = make_hand(index=1, confidence=0.1)
    high = make_hand(index=2, center_x=0.3, confidence=0.88)
    assert detector.detect(context(low, high)) == pytest.approx(0.88)
    assert detector.selected_hand_index == 2
    assert detector.position == (0.4, 0.5)
    assert detector.detect(context()) == 0
    assert detector.position is None
    assert detector.selected_hand_index is None


def test_pinch_confidence_and_no_hand_reset() -> None:
    detector = PinchDetector()
    assert detector.detect(context(make_hand(pinch_gap=0.2))) == 1.0
    assert detector.detect(context(make_hand(pinch_gap=0.425))) == pytest.approx(0.5)
    assert detector.detect(context(make_hand(pinch_gap=0.7))) == 0.0
    assert detector.normalized_gap == pytest.approx(0.7)
    assert detector.detect(context()) == 0.0
    assert detector.normalized_gap is None


def test_pinch_hold_releases_and_restarts_after_tracking_loss() -> None:
    detector = PinchHoldDetector(GestureDetectionConfig(pinch_hold_seconds=0.4))
    pinched = make_hand(pinch_gap=0.1)
    open_hand = make_hand(pinch_gap=0.8)
    assert detector.detect(context(pinched, timestamp=1.0)) == 0
    assert detector.detect(context(pinched, timestamp=1.3)) == 0
    assert detector.detect(context(open_hand, timestamp=1.35)) == 0
    assert detector.detect(context(pinched, timestamp=1.4)) == 0
    assert detector.detect(context(pinched, timestamp=1.81)) == 1
    assert detector.detect(context(timestamp=1.9)) == 0


def test_double_pinch_recognizes_edges_and_times_out() -> None:
    detector = DoublePinchDetector(
        GestureDetectionConfig(
            double_pinch_min_interval=0.05,
            double_pinch_max_interval=0.4,
        )
    )
    pinch = make_hand(pinch_gap=0.1)
    release = make_hand(pinch_gap=0.8)
    assert detector.detect(context(pinch, timestamp=0.0)) == 0
    assert detector.detect(context(pinch, timestamp=0.05)) == 0
    assert detector.detect(context(release, timestamp=0.1)) == 0
    assert detector.detect(context(pinch, timestamp=0.2)) == 1
    assert detector.detect(context(pinch, timestamp=0.21)) == 0
    assert detector.detect(context(release, timestamp=0.3)) == 0
    detector.detect(context(pinch, timestamp=1.0))
    assert detector.detect(context(release, timestamp=1.1)) == 0
    assert detector.detect(context(pinch, timestamp=1.6)) == 0


def test_two_finger_scroll_tracks_vertical_motion_and_loss(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    detector = TwoFingerScrollDetector()
    pose = states(
        FingerPose.CURLED,
        FingerPose.EXTENDED,
        FingerPose.EXTENDED,
        FingerPose.CURLED,
        FingerPose.CURLED,
    )
    monkeypatch.setattr(detector.finger_state_detector, "classify", lambda _hand: pose)

    first = make_hand()
    assert detector.detect(context(first, timestamp=0.0)) == 0
    moved_points = list(first.landmarks)
    moved_points[8] = replace(moved_points[8], y=0.4)
    moved_points[12] = replace(moved_points[12], y=0.4)
    moved = replace(first, landmarks=tuple(moved_points))
    assert detector.detect(context(moved, timestamp=0.1)) == 1
    assert detector.amount > 0
    assert detector.direction == 1
    assert detector.detect(context()) == 0
    assert detector.amount == 0


def test_zoom_detects_spread_and_resets_without_two_pinching_hands() -> None:
    detector = ZoomDetector()
    first = make_hand(index=0, center_x=0.0)
    second = make_hand(index=1, center_x=1.0)
    assert detector.detect(context(first, second, timestamp=0)) == 0
    farther = make_hand(index=1, center_x=1.2)
    assert detector.detect(context(first, farther, timestamp=0.1)) == 1
    assert detector.direction == "in"
    assert detector.amount > 0
    assert detector.detect(context(first)) == 0
    assert detector.direction is None
    assert detector.amount == 0


@pytest.mark.parametrize(
    ("detector_type", "pose", "expected"),
    [
        (OpenPalmDetector, states(*([FingerPose.EXTENDED] * 5)), 1.0),
        (ClosedFistDetector, states(*([FingerPose.CURLED] * 5)), 1.0),
        (
            VictorySignDetector,
            states(
                FingerPose.CURLED,
                FingerPose.EXTENDED,
                FingerPose.EXTENDED,
                FingerPose.CURLED,
                FingerPose.CURLED,
            ),
            1.0,
        ),
        (
            OpenPalmDetector,
            states(*([FingerPose.CURLED] * 5)),
            0.0,
        ),
    ],
)
def test_static_pose_detectors(
    detector_type: type,
    pose: FingerStates,
    expected: float,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    detector = detector_type()
    monkeypatch.setattr(detector.finger_state_detector, "classify", lambda _hand: pose)
    assert detector.detect(context(make_hand())) == expected


def test_thumbs_up_requires_upright_thumb(monkeypatch: pytest.MonkeyPatch) -> None:
    detector = ThumbsUpDetector()
    pose = states(
        FingerPose.EXTENDED,
        FingerPose.CURLED,
        FingerPose.CURLED,
        FingerPose.CURLED,
        FingerPose.CURLED,
    )
    monkeypatch.setattr(detector.finger_state_detector, "classify", lambda _hand: pose)
    hand = make_hand()
    points = list(hand.landmarks)
    points[4] = Landmark(0, 0.1, 0)
    points[2] = Landmark(0, 0.5, 0)
    assert detector.detect(context(replace(hand, landmarks=tuple(points)))) == 1
    points[4] = Landmark(0, 0.6, 0)
    assert detector.detect(context(replace(hand, landmarks=tuple(points)))) == 0


def test_factory_builds_all_detectors_and_rejects_unknown_name() -> None:
    detectors = DetectorFactory.create_all()
    assert set(detectors) == {
        "cursor_movement", "pinch", "pinch_hold", "double_pinch",
        "two_finger_scroll", "zoom", "open_palm", "closed_fist", "victory",
        "thumbs_up",
    }
    with pytest.raises(ValueError, match="Unknown"):
        DetectorFactory.create("not-a-gesture")

