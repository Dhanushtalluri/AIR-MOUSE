"""MediaPipe Hand Landmarker integration with RGB input and drawing helpers."""

import logging
import time
from pathlib import Path
from typing import Callable

import cv2
import mediapipe as mp
import numpy as np
from numpy.typing import NDArray

from air_mouse.exceptions import HandLandmarkerModelError, HandTrackerError
from air_mouse.hand_tracking.models import Hand, Landmark
from air_mouse.utils.paths import project_path

logger = logging.getLogger(__name__)
RGBFrame = NDArray[np.uint8]

# MediaPipe's 21-point hand topology, represented as landmark index pairs.
HAND_CONNECTIONS: tuple[tuple[int, int], ...] = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
)


class HandTracker:
    """Detect one or two hands and return their 21 normalized landmarks.

    Input frames must be RGB ``uint8`` arrays, such as those returned by
    ``CameraManager.read()``. An empty result is returned when no hand is visible,
    allowing callers to treat temporary tracking loss as a normal frame outcome.

    MediaPipe's handedness category score is exposed as ``Hand.confidence``. The
    Hand Landmarker task does not expose a separate overall detection score.
    """

    def __init__(
        self,
        model_path: str | Path = Path("models") / "hand_landmarker.task",
        *,
        num_hands: int = 2,
        min_hand_detection_confidence: float = 0.5,
        min_hand_presence_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
        clock_ms: Callable[[], int] | None = None,
    ) -> None:
        """Create the tracker and load a MediaPipe ``.task`` model.

        Args:
            model_path: Path to the official Hand Landmarker task model.
            num_hands: Maximum number of hands, either one or two.
            min_hand_detection_confidence: Minimum detection score in [0, 1].
            min_hand_presence_confidence: Minimum presence score in [0, 1].
            min_tracking_confidence: Minimum tracking score in [0, 1].
            clock_ms: Optional monotonic millisecond clock, useful for integrations.

        Raises:
            HandLandmarkerModelError: If the model is missing or cannot be loaded.
            ValueError: If a supplied option is outside its valid range.
        """
        if num_hands not in (1, 2):
            raise ValueError("num_hands must be either 1 or 2.")
        self._validate_confidence(
            "min_hand_detection_confidence", min_hand_detection_confidence
        )
        self._validate_confidence(
            "min_hand_presence_confidence", min_hand_presence_confidence
        )
        self._validate_confidence(
            "min_tracking_confidence", min_tracking_confidence
        )

        resolved_model = project_path(model_path)
        if not resolved_model.is_file():
            raise HandLandmarkerModelError(
                f"Hand Landmarker model was not found: {resolved_model}"
            )

        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(resolved_model)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=num_hands,
            min_hand_detection_confidence=min_hand_detection_confidence,
            min_hand_presence_confidence=min_hand_presence_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        try:
            self._landmarker = (
                mp.tasks.vision.HandLandmarker.create_from_options(options)
            )
        except (OSError, RuntimeError, ValueError) as error:
            raise HandLandmarkerModelError(
                f"Unable to load Hand Landmarker model at {resolved_model}."
            ) from error

        self._clock_ms = clock_ms or (lambda: time.monotonic_ns() // 1_000_000)
        self._last_timestamp_ms = -1
        self._last_hands: tuple[Hand, ...] = ()
        self._closed = False

    @property
    def last_hands(self) -> tuple[Hand, ...]:
        """Return detections from the most recently processed frame."""
        return self._last_hands

    def detect(self, frame_rgb: RGBFrame) -> list[Hand]:
        """Detect hands and return each hand's 21 normalized landmarks.

        A frame with no hands returns an empty list and clears ``last_hands``.
        Detection failures are wrapped as ``HandTrackerError``.
        """
        if self._closed:
            raise HandTrackerError("HandTracker is closed.")
        frame = np.asarray(frame_rgb)
        if frame.dtype != np.uint8 or frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError("frame_rgb must be an HxWx3 RGB uint8 array.")
        if frame.shape[0] == 0 or frame.shape[1] == 0:
            raise ValueError("frame_rgb cannot have an empty width or height.")

        timestamp_ms = max(int(self._clock_ms()), self._last_timestamp_ms + 1)
        self._last_timestamp_ms = timestamp_ms
        image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=np.ascontiguousarray(frame),
        )
        try:
            result = self._landmarker.detect_for_video(image, timestamp_ms)
        except (RuntimeError, ValueError) as error:
            self._last_hands = ()
            raise HandTrackerError(
                "MediaPipe failed to process the input frame."
            ) from error

        hands: list[Hand] = []
        for index, normalized_landmarks in enumerate(result.hand_landmarks or []):
            if len(normalized_landmarks) != 21:
                logger.warning(
                    "Ignoring hand %d with unexpected landmark count %d.",
                    index,
                    len(normalized_landmarks),
                )
                continue

            handedness = "Unknown"
            confidence = 0.0
            if index < len(result.handedness) and result.handedness[index]:
                category = result.handedness[index][0]
                handedness = category.category_name or "Unknown"
                confidence = float(category.score)

            landmarks = tuple(
                Landmark(x=float(point.x), y=float(point.y), z=float(point.z))
                for point in normalized_landmarks
            )
            hands.append(
                Hand(
                    index=index,
                    handedness=handedness,
                    confidence=confidence,
                    landmarks=landmarks,
                )
            )

        self._last_hands = tuple(hands)
        return hands

    def draw(
        self,
        frame_rgb: RGBFrame,
        hands: tuple[Hand, ...] | list[Hand],
    ) -> RGBFrame:
        """Return a copy of ``frame_rgb`` annotated with points and connections."""
        frame = np.asarray(frame_rgb)
        if frame.dtype != np.uint8 or frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError("frame_rgb must be an HxWx3 RGB uint8 array.")

        annotated = np.ascontiguousarray(frame).copy()
        height, width = annotated.shape[:2]
        colors: tuple[tuple[int, int, int], ...] = ((40, 220, 40), (40, 180, 255))
        for hand in hands:
            points = [
                (
                    min(max(int(point.x * width), 0), width - 1),
                    min(max(int(point.y * height), 0), height - 1),
                )
                for point in hand.landmarks
            ]
            color = colors[hand.index % len(colors)]
            for start, end in HAND_CONNECTIONS:
                cv2.line(annotated, points[start], points[end], color, 2, cv2.LINE_AA)
            for x, y in points:
                cv2.circle(annotated, (x, y), 4, (255, 255, 255), -1, cv2.LINE_AA)
                cv2.circle(annotated, (x, y), 2, color, -1, cv2.LINE_AA)

            wrist_x, wrist_y = points[0]
            label = f"{hand.handedness} {hand.confidence:.2f}"
            cv2.putText(
                annotated,
                label,
                (wrist_x, max(wrist_y - 10, 15)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                1,
                cv2.LINE_AA,
            )
        return annotated

    def close(self) -> None:
        """Release the MediaPipe task; safe to call more than once."""
        if not self._closed:
            self._landmarker.close()
            self._closed = True
            self._last_hands = ()

    def __enter__(self) -> "HandTracker":
        """Return this already initialized tracker for context-manager use."""
        if self._closed:
            raise HandTrackerError("HandTracker is closed and cannot be reused.")
        return self

    def __exit__(self, *_: object) -> None:
        """Close MediaPipe resources when leaving a context manager."""
        self.close()

    @staticmethod
    def _validate_confidence(name: str, value: float) -> None:
        """Ensure a MediaPipe confidence threshold lies in the closed unit range."""
        if not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} must be between 0 and 1.")
