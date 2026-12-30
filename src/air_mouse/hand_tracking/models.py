"""Typed result models for normalized hand landmark detections."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Landmark:
    """One normalized screen landmark from the MediaPipe hand model.

    ``x`` and ``y`` are normalized to the input image dimensions and usually lie in
    the range 0..1. ``z`` is MediaPipe's relative depth estimate, in roughly the
    same scale as normalized ``x``; smaller values are closer to the camera.
    """

    x: float
    y: float
    z: float


@dataclass(frozen=True, slots=True)
class Hand:
    """A detected hand with its handedness, score, and 21 landmarks."""

    index: int
    handedness: str
    confidence: float
    landmarks: tuple[Landmark, ...]

    def __post_init__(self) -> None:
        """Validate invariants expected from a single MediaPipe hand result."""
        if self.index < 0:
            raise ValueError("Hand index cannot be negative.")
        if len(self.landmarks) != 21:
            raise ValueError("A hand must contain exactly 21 landmarks.")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("Hand confidence must be between 0 and 1.")
