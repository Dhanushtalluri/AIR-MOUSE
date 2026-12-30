"""Configuration models for gesture thresholds and engine scheduling."""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class GesturePolicy:
    """Optional per-gesture confidence, cooldown, and priority overrides."""

    confidence_threshold: float = 0.75
    cooldown_seconds: float | None = None
    priority: int | None = None

    def __post_init__(self) -> None:
        """Validate confidence and cooldown policy values."""
        if (
            not math.isfinite(self.confidence_threshold)
            or not 0.0 <= self.confidence_threshold <= 1.0
        ):
            raise ValueError("confidence_threshold must be in the range [0, 1].")
        if self.cooldown_seconds is not None and (
            not math.isfinite(self.cooldown_seconds) or self.cooldown_seconds < 0
        ):
            raise ValueError("cooldown_seconds must be finite and non-negative.")

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "GesturePolicy":
        """Load one policy from a gesture-specific settings mapping."""
        return cls(
            confidence_threshold=values.get("confidence_threshold", 0.75),
            cooldown_seconds=values.get("cooldown_seconds"),
            priority=values.get("priority"),
        )


@dataclass(frozen=True, slots=True)
class GestureEngineConfig:
    """Engine dispatch limits and optional per-gesture policies."""

    max_actions_per_frame: int = 1
    policies: Mapping[str, GesturePolicy] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Require a positive action limit for each processing frame."""
        if self.max_actions_per_frame <= 0:
            raise ValueError("max_actions_per_frame must be greater than zero.")

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "GestureEngineConfig":
        """Load engine policies from the ``gesture_engine`` YAML section."""
        raw_policies = values.get("gestures", {})
        if not isinstance(raw_policies, Mapping):
            raise ValueError("gesture_engine.gestures must be a mapping.")
        policies: dict[str, GesturePolicy] = {}
        for gesture_id, policy_values in raw_policies.items():
            if not isinstance(policy_values, Mapping):
                raise ValueError(f"Policy for '{gesture_id}' must be a mapping.")
            policies[str(gesture_id)] = GesturePolicy.from_mapping(policy_values)
        return cls(
            max_actions_per_frame=values.get("max_actions_per_frame", 1),
            policies=policies,
        )
