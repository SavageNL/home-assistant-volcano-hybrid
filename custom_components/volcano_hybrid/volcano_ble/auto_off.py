"""When a portable switches off, worked out from its auto-off countdown."""

from __future__ import annotations

from datetime import datetime, timedelta

# How far a newly worked out moment has to be off before it replaces the last
# one: the countdown is in whole seconds and arrives with a varying delay.
AUTO_OFF_JITTER = timedelta(seconds=5)


class AutoOffClock:
    """
    Turns a countdown into the moment it ends, which stays put while it runs.

    The countdown is only trusted once it has been seen going down. It may
    stand still while the device heats up (the vendor app only shows a Crafty's
    once it is at temperature), and a Crafty reports one with the heater off.
    """

    def __init__(self) -> None:
        """Start without a countdown."""
        self.ends_at: datetime | None = None
        self._last: int | None = None

    def update(self, countdown: int | None, *, heating: bool, now: datetime) -> None:
        """Take over a reading of the countdown, in seconds."""
        if not heating or not countdown:
            self.ends_at = None
            self._last = None
            return
        last, self._last = self._last, countdown
        if last is None or countdown == last:
            return
        if countdown > last and self.ends_at is None:
            # Started over before it was ever seen running.
            return
        ends_at = now + timedelta(seconds=countdown)
        if self.ends_at is None or abs(ends_at - self.ends_at) > AUTO_OFF_JITTER:
            self.ends_at = ends_at
