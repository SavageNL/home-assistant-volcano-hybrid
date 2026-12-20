"""Recognise Home Assistant's deprecation reports about this integration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

DOMAIN = "volcano_hybrid"
OWN_LOGGER = f"custom_components.{DOMAIN}"


def deprecation_reports(records: Iterable[logging.LogRecord]) -> list[str]:
    """
    Return the deprecation warnings Home Assistant logged about this integration.

    Home Assistant reports a deprecated API through three channels, and all three
    reach the log rather than Python's warnings: the frame helper names the
    custom integration ("Detected that custom integration 'volcano_hybrid' ...");
    a deprecated entity member is logged under the module that uses it; and a
    class providing a deprecated member is logged under the class's module.
    """
    reports = []
    for record in records:
        if record.levelno < logging.WARNING:
            continue
        message = record.getMessage()
        if "deprecat" not in message.lower():
            continue
        ours = record.name == OWN_LOGGER or record.name.startswith(OWN_LOGGER + ".")
        if ours or f"custom integration '{DOMAIN}'" in message:
            reports.append(f"{record.name}: {message}")
    return reports
