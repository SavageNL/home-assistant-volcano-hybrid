"""Recognise Home Assistant's deprecation reports about this integration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

DOMAIN = "volcano_hybrid"
OWN_LOGGER = f"custom_components.{DOMAIN}"
ISSUE_TRACKER = "github.com/SavageNL/home-assistant-volcano-hybrid/issues"
# How Home Assistant's reporters name the integration that called a deprecated
# API from a logger of its own: the frame helper, and deprecated_function.
NAMED_BY_HOME_ASSISTANT = (
    f"custom integration '{DOMAIN}'",
    f"called from {DOMAIN}",
    ISSUE_TRACKER,
)


def deprecation_reports(records: Iterable[logging.LogRecord]) -> list[str]:
    """
    Return the deprecation warnings Home Assistant logged about this integration.

    Home Assistant reports a deprecated API through the log rather than Python's
    warnings. A deprecated entity member, or a class of ours providing one, is
    logged under our own module. Everything else is logged under Home
    Assistant's loggers and names us instead: the frame helper says "custom
    integration 'volcano_hybrid'", a deprecated function says "was called from
    volcano_hybrid", and both point at our issue tracker.
    """
    reports = []
    for record in records:
        if record.levelno < logging.WARNING:
            continue
        message = record.getMessage()
        if "deprecat" not in message.lower():
            continue
        ours = record.name == OWN_LOGGER or record.name.startswith(OWN_LOGGER + ".")
        if ours or any(name in message for name in NAMED_BY_HOME_ASSISTANT):
            reports.append(f"{record.name}: {message}")
    return reports
