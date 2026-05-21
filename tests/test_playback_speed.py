"""Tests for the pure playback-speed stepping logic."""

from classifier.playback_speed import (
    SPEED_DEFAULT,
    SPEED_MAX,
    SPEED_MIN,
    clamp_speed,
    step_down,
    step_up,
)


def test_default_is_full_speed():
    assert SPEED_DEFAULT == 1.0


def test_step_down_from_full_speed():
    # Arrange / Act
    result = step_down(1.0)
    # Assert
    assert result == 0.8


def test_step_down_floors_at_minimum():
    assert step_down(0.2) == SPEED_MIN
    assert step_down(0.2) == 0.2


def test_step_up_caps_at_maximum():
    assert step_up(1.0) == SPEED_MAX
    assert step_up(1.0) == 1.0


def test_full_sweep_down_then_up_has_no_float_drift():
    speed = 1.0
    for _ in range(4):
        speed = step_down(speed)
    assert speed == 0.2  # 1.0 -> 0.8 -> 0.6 -> 0.4 -> 0.2
    for _ in range(4):
        speed = step_up(speed)
    assert speed == 1.0


def test_clamp_speed_bounds():
    assert clamp_speed(5.0) == SPEED_MAX
    assert clamp_speed(0.0) == SPEED_MIN
    assert clamp_speed(0.6) == 0.6
