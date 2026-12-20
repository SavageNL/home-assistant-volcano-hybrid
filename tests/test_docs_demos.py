"""
The examples site names only entities a Volcano Hybrid really creates.

The dashboards in examples/ are pasted by users and rendered as live demos
against the made-up states in examples/demo/; a renamed entity would leave both
pointing at nothing without any build failing.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.util.yaml import load_yaml

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant_custom_component.common import MockConfigEntry

ROOT = Path(__file__).parent.parent
DEMO_STATES = ROOT / "examples" / "demo" / "volcano_hybrid.yaml"
# The dashboards shown live on the site; the rest only have a code block.
LIVE_DASHBOARDS = [
    ROOT / "examples" / "dashboards" / "complete.yaml",
    ROOT / "examples" / "dashboards" / "grid.yaml",
    ROOT / "examples" / "dashboards" / "presets.yaml",
]
# Every page and example a user copies entity ids from.
SOURCES = sorted([*(ROOT / "examples").rglob("*.yaml"), *(ROOT / "docs").rglob("*.md")])
ENTITY_ID = re.compile(r"\b[a-z_]+\.volcano_hybrid(?:_[a-z0-9_]+)?\b")


def _entity_ids(path: Path) -> set[str]:
    return set(ENTITY_ID.findall(path.read_text("utf-8")))


@pytest.fixture
def real_entity_ids(
    hass: HomeAssistant,
    entity_registry_enabled_by_default: None,
    init_integration: MockConfigEntry,
) -> set[str]:
    """Entity ids of a Volcano Hybrid set up under its default name."""
    registry = er.async_get(hass)
    return {
        entry.entity_id
        for entry in er.async_entries_for_config_entry(
            registry, init_integration.entry_id
        )
    }


def test_sources_are_found() -> None:
    """The globs find the examples (an empty list would pass every test)."""
    assert DEMO_STATES in SOURCES
    assert all(path in SOURCES for path in LIVE_DASHBOARDS)


async def test_docs_name_real_entities(real_entity_ids: set[str]) -> None:
    """Every Volcano entity id on the site or in the examples exists."""
    unknown = {
        f"{path.relative_to(ROOT).as_posix()}: {entity_id}"
        for path in SOURCES
        for entity_id in _entity_ids(path) - real_entity_ids
    }
    assert not unknown


@pytest.mark.parametrize("path", LIVE_DASHBOARDS, ids=lambda path: path.stem)
def test_live_dashboard_has_demo_states(path: Path) -> None:
    """A live demo has a made-up state for every entity it shows."""
    demo_ids = {state["entity_id"] for state in load_yaml(DEMO_STATES)}
    assert _entity_ids(path) <= demo_ids
