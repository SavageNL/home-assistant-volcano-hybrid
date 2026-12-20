"""
Home Assistant's test helpers, from whichever package provides them.

From 2026.11 Home Assistant publishes its own test package, pytest-homeassistant,
released with every Home Assistant version; the run against the newest release
(scripts/test_latest_ha) uses it. The pinned environment in requirements.txt
still uses pytest-homeassistant-custom-component, which stopped following Home
Assistant at 2026.10. Import the helpers from here so the tests run on both.
"""

from __future__ import annotations

try:
    from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
except ImportError:
    from pytest_homeassistant_custom_component.common import (
        MockConfigEntry,
        async_fire_time_changed,
    )

__all__ = ["MockConfigEntry", "async_fire_time_changed"]
