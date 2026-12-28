"""Tests for working out when a portable switches off."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from custom_components.volcano_hybrid.volcano_ble.auto_off import AutoOffClock

START = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)


def _at(seconds: float) -> datetime:
    return START + timedelta(seconds=seconds)


def test_the_moment_stays_put_while_counting_down() -> None:
    """A running countdown gives one moment, whatever the delay of a reading."""
    clock = AutoOffClock()
    clock.update(120, heating=True, now=_at(0))
    assert clock.ends_at is None
    clock.update(119, heating=True, now=_at(1))
    assert clock.ends_at == _at(120)

    for second in range(2, 100):
        delay = 0.9 * (second % 3)
        clock.update(120 - second, heating=True, now=_at(second + delay))
        assert clock.ends_at == _at(120)


def test_a_restarted_countdown_moves_the_moment() -> None:
    """A draw starts the countdown over."""
    clock = AutoOffClock()
    clock.update(100, heating=True, now=_at(0))
    clock.update(99, heating=True, now=_at(1))
    assert clock.ends_at == _at(100)
    clock.update(119, heating=True, now=_at(2))
    assert clock.ends_at == _at(121)


def test_a_held_countdown_is_not_running() -> None:
    """While heating up the countdown stands still: there is no moment yet."""
    clock = AutoOffClock()
    for second in range(30):
        clock.update(119, heating=True, now=_at(second))
    assert clock.ends_at is None
    clock.update(120, heating=True, now=_at(30))
    assert clock.ends_at is None


def test_no_moment_with_the_heater_off() -> None:
    """The heater going off, or the countdown running out, clears it."""
    clock = AutoOffClock()
    clock.update(100, heating=True, now=_at(0))
    clock.update(99, heating=True, now=_at(1))
    clock.update(98, heating=False, now=_at(2))
    assert clock.ends_at is None
    # A Crafty counts something with the heater off too.
    clock.update(97, heating=False, now=_at(3))
    assert clock.ends_at is None

    clock.update(2, heating=True, now=_at(4))
    clock.update(1, heating=True, now=_at(5))
    assert clock.ends_at is not None
    clock.update(0, heating=True, now=_at(6))
    assert clock.ends_at is None
