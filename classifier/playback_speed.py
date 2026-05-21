"""Pure playback-speed stepping logic.

Speed ranges from 20% to 100% in 20% steps: 0.2, 0.4, 0.6, 0.8, 1.0.
Kept free of any Qt dependency so the stepping rules are unit-testable.
"""

from __future__ import annotations

SPEED_MIN = 0.2
SPEED_MAX = 1.0
SPEED_STEP = 0.2
SPEED_DEFAULT = 1.0

# Rounding guards against binary float drift (e.g. 0.6000000000000001).
_ROUND_DP = 2


def clamp_speed(speed: float) -> float:
    """Clamp *speed* into [SPEED_MIN, SPEED_MAX] and round to 2 dp."""
    bounded = max(SPEED_MIN, min(SPEED_MAX, speed))
    return round(bounded, _ROUND_DP)


def step_up(speed: float) -> float:
    """Increase speed by one step, capped at SPEED_MAX."""
    return clamp_speed(round(speed + SPEED_STEP, _ROUND_DP))


def step_down(speed: float) -> float:
    """Decrease speed by one step, floored at SPEED_MIN."""
    return clamp_speed(round(speed - SPEED_STEP, _ROUND_DP))
