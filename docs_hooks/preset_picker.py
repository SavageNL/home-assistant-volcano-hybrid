"""
MkDocs hook: a preset picker above a script's YAML.

A line `<!-- preset-picker: ladders -->` (or `whip-sessions`) in a page becomes a
drop-down of the presets in examples/presets/<kind>.md, the same table the
Presets page shows, so the two cannot drift apart. docs/javascripts/
copy-values.js writes the chosen values into the YAML block below it, and the
block's copy button then copies the YAML with those values.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

PRESETS = Path(__file__).parent.parent / "examples" / "presets"
MARKER = re.compile(
    r"^(?P<indent>[ \t]*)<!-- preset-picker: (?P<kind>[a-z-]+) -->$", re.MULTILINE
)


def _rows(kind: str) -> list[list[str]]:
    lines = (PRESETS / f"{kind}.md").read_text("utf-8").strip().splitlines()
    return [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in lines[2:]
    ]


def _picker(kind: str) -> str:
    options = []
    for cells in _rows(kind):
        name, temperatures = cells[0], cells[1].strip("`")
        data: dict[str, Any] = {"temperatures": temperatures}
        label = name
        if kind == "whip-sessions":
            hold = cells[2]
            data["hold_minutes"] = hold.split()[0]
            label = f"{name} · {hold}"
        value = html.escape(json.dumps(data))
        options.append(f'<option value="{value}">{html.escape(label)}</option>')
    return (
        f'<div class="preset-picker" data-kind="{kind}">'
        f"<label>Preset <select>{''.join(options)}</select></label> "
        f'<a href="../../presets/#{kind}">About the presets</a>'
        "</div>"
    )


def on_page_markdown(markdown: str, **_: Any) -> str:
    """Replace every preset-picker marker in a page with its drop-down."""
    return MARKER.sub(lambda m: m["indent"] + _picker(m["kind"]), markdown)
