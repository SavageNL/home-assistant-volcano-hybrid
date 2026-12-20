// A copy button next to each value in a table that the page asks readers to
// paste somewhere (the ladders on the Presets page), like the button Material
// puts on code blocks.
(() => {
  const ICON =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 21H8V7h11m0-2H8a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2m-3-4H4a2 2 0 0 0-2 2v14h2V3h12z"/></svg>';
  const copy = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const area = document.createElement("textarea");
      area.value = text;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.append(area);
      area.select();
      document.execCommand("copy");
      area.remove();
    }
  };
  for (const code of document.querySelectorAll(".md-typeset table code")) {
    if (!code.textContent.trim().startsWith("[")) {
      continue;
    }
    const button = document.createElement("button");
    button.type = "button";
    button.className = "copy-value";
    button.title = "Copy";
    button.setAttribute("aria-label", `Copy ${code.textContent}`);
    button.innerHTML = ICON;
    button.addEventListener("click", async () => {
      await copy(code.textContent);
      button.classList.add("copied");
      button.title = "Copied";
      setTimeout(() => {
        button.classList.remove("copied");
        button.title = "Copy";
      }, 1500);
    });
    code.after(button);
  }
})();

// Preset drop-downs above a script's YAML (built by docs_hooks/preset_picker.py):
// the chosen preset's values are written into the YAML block right after it,
// so the block's own copy button copies the script with that preset filled in.
(() => {
  // Each pattern's first group is a value the picker replaces.
  const PATTERNS = {
    temperatures: [
      /\btemperatures:\n(?:.*\n)*?\s+default: (\[[^\]\n]*\])/d,
      /temperatures \| default\((\[[^\]\n]*\])\)/d,
    ],
    hold_minutes: [
      /\bhold_minutes:\n(?:.*\n)*?\s+default: ([\d.]+)/d,
      /hold_minutes \| default\(([\d.]+)\)/d,
    ],
  };

  const textNodes = (root) => {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) {
      nodes.push(walker.currentNode);
    }
    return nodes;
  };

  // Replaces characters start..end of the element's text, which the syntax
  // highlighter may have split over several spans, keeping the spans.
  const replaceRange = (root, start, end, text) => {
    let pos = 0;
    let placed = false;
    for (const node of textNodes(root)) {
      const from = pos;
      const to = pos + node.data.length;
      pos = to;
      if (to <= start || from >= end) {
        continue;
      }
      const head = node.data.slice(0, Math.max(0, start - from));
      const tail = node.data.slice(Math.max(0, Math.min(node.data.length, end - from)));
      node.data = head + (placed ? "" : text) + tail;
      placed = true;
    }
  };

  const current = (code, key) => {
    const match = PATTERNS[key][0].exec(code.textContent);
    return match ? match[1] : null;
  };

  const apply = (code, values) => {
    for (const [key, value] of Object.entries(values)) {
      for (const pattern of PATTERNS[key] ?? []) {
        const match = pattern.exec(code.textContent);
        if (match) {
          const [start, end] = match.indices[1];
          replaceRange(code, start, end, String(value));
        }
      }
    }
  };

  const normal = (text) => (text ?? "").replace(/\s+/g, "");

  for (const picker of document.querySelectorAll(".preset-picker")) {
    let next = picker.nextElementSibling;
    while (next && !next.querySelector("pre code")) {
      next = next.nextElementSibling;
    }
    const code = next?.querySelector("pre code");
    const select = picker.querySelector("select");
    if (!code || !select) {
      continue;
    }
    // Start on the preset the YAML already holds.
    for (const option of select.options) {
      const values = JSON.parse(option.value);
      if (
        Object.entries(values).every(([key, value]) => normal(current(code, key)) === normal(value))
      ) {
        option.selected = true;
        break;
      }
    }
    select.addEventListener("change", () => apply(code, JSON.parse(select.value)));
  }
})();
