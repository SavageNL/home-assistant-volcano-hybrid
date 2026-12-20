"""The deprecation guard recognises Home Assistant's reports, and only ours."""

from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path

import pytest

from .deprecations import DOMAIN, deprecation_reports

# Verbatim from Home Assistant (2026.7.4 and 2026.12.3) running 1.2.1-alpha2.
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
FUNCTION_REPORT = (
    "homeassistant.util.unit_conversion",
    (
        "The deprecated function convert_interval was called from volcano_hybrid. "
        "It will be removed in HA Core 2026.12.0. Use "
        "TemperatureDeltaConverter.convert instead, please create a bug report at "
        "https://github.com/SavageNL/home-assistant-volcano-hybrid/issues"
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


@pytest.mark.parametrize(
    "report", [FRAME_REPORT, FUNCTION_REPORT, CLASS_REPORT, MEMBER_REPORT]
)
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


def test_importing_the_integration_reports_no_deprecation() -> None:
    """
    No module of the integration uses a deprecated API when it is imported.

    Home Assistant reports some deprecations when a class is defined, such as an
    entity providing a deprecated _attr_ member. That happens once, when the
    module is first imported, outside any test the autouse guard watches, so
    import every module afresh in a new interpreter and read what it logs.
    """
    package = Path(__file__).parent.parent / "custom_components" / DOMAIN
    modules = sorted(
        ".".join(path.relative_to(package.parent.parent).with_suffix("").parts)
        for path in package.rglob("*.py")
    )
    script = (
        "import importlib, logging, sys\n"
        "logging.basicConfig(stream=sys.stdout, level=logging.WARNING,\n"
        "    format='%(name)s\\x1f%(levelno)s\\x1f%(message)s')\n"
        f"for module in {modules!r}:\n"
        "    importlib.import_module(module.removesuffix('.__init__'))\n"
    )
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", script],
        cwd=package.parent.parent,
        capture_output=True,
        text=True,
        check=True,
    )
    records = [
        _record(name, message, int(level))
        for name, level, message in (
            line.split("\x1f", 2)
            for line in result.stdout.splitlines()
            if "\x1f" in line
        )
    ]
    assert deprecation_reports(records) == []
