"""The deprecation guard recognises Home Assistant's reports, and only ours."""

from __future__ import annotations

import logging

import pytest

from .deprecations import deprecation_reports

# Verbatim from Home Assistant 2026.12.3 running 1.2.1-alpha2.
FRAME_REPORT = (
    "homeassistant.helpers.frame",
    (
        "Detected that custom integration 'volcano_hybrid' calls "
        "`device_registry.async_get_device`, which is deprecated because device "
        "identifiers and connections are no longer unique across config entries"
    ),
)
CLASS_REPORT = (
    "custom_components.volcano_hybrid.climate",
    (
        "custom_components.volcano_hybrid.climate::VolcanoHybridClimate provides the "
        "deprecated _attr_temperature_unit, this will stop working in Home Assistant "
        "2027.11, use _attr_native_temperature_unit instead"
    ),
)
MEMBER_REPORT = (
    "custom_components.volcano_hybrid.climate",
    (
        "Detected code that writes the deprecated "
        "VolcanoHybridClimate._attr_current_temperature, use "
        "_attr_native_current_temperature instead. This will stop working in Home "
        "Assistant 2027.11"
    ),
)


def _record(name: str, message: str, level: int = logging.WARNING) -> logging.LogRecord:
    return logging.LogRecord(name, level, __file__, 1, message, None, None)


@pytest.mark.parametrize("report", [FRAME_REPORT, CLASS_REPORT, MEMBER_REPORT])
def test_reports_about_this_integration_are_caught(report: tuple[str, str]) -> None:
    """Each way Home Assistant reports a deprecation is recognised."""
    assert deprecation_reports([_record(*report)]) == [f"{report[0]}: {report[1]}"]


@pytest.mark.parametrize(
    ("name", "message", "level"),
    [
        # Another integration's deprecation is not ours to fix.
        (
            "homeassistant.helpers.frame",
            (
                "Detected that custom integration 'bermuda' uses "
                "`device_registry.devices` as a mapping, which is deprecated"
            ),
            logging.WARNING,
        ),
        # Our own warnings that are not about deprecations.
        (
            "custom_components.volcano_hybrid.coordinator",
            "Bluetooth read failed",
            logging.WARNING,
        ),
        # Below warning level, Home Assistant does not report it to users.
        (*CLASS_REPORT, logging.INFO),
    ],
)
def test_other_records_are_ignored(name: str, message: str, level: int) -> None:
    """Unrelated warnings and other integrations do not fail our tests."""
    assert deprecation_reports([_record(name, message, level)]) == []
