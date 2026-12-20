// Live dashboard demos: cards rendered by Home Assistant's own frontend
// against made-up states, so no Home Assistant instance is needed. The script
// is only fetched on pages that have a demo, and the demos follow the site's
// light/dark toggle rather than the browser's preference, except where a
// provider is marked data-fixed-color-scheme (the always-dark landing page).
(() => {
  const providers = document.querySelectorAll("ha-embed-provider");
  if (providers.length === 0) {
    return;
  }

  const syncColorScheme = () => {
    const scheme =
      document.body.getAttribute("data-md-color-scheme") === "slate"
        ? "dark"
        : "light";
    for (const provider of providers) {
      if (provider.hasAttribute("data-fixed-color-scheme")) {
        continue;
      }
      provider.setAttribute("color-scheme", scheme);
    }
  };
  syncColorScheme();
  new MutationObserver(syncColorScheme).observe(document.body, {
    attributes: true,
    attributeFilter: ["data-md-color-scheme"],
  });

  // Follows the current Home Assistant release; there is no pinned version.
  import("https://demo.home-assistant.io/embed.js");

  // The made-up device warms up and cools down: each second the current
  // temperature moves toward the target while heating is on, and back toward
  // room temperature when it is off, so a new setting visibly takes effect.
  const ROOM = 21;
  const tick = () => {
    for (const provider of providers) {
      const entities = provider.hass?.mockEntities ?? {};
      for (const [id, entity] of Object.entries(entities)) {
        if (!id.startsWith("climate.")) {
          continue;
        }
        const attrs = entity.attributes;
        const current = Number(attrs.current_temperature);
        const target = Number(attrs.temperature);
        if (!Number.isFinite(current) || !Number.isFinite(target)) {
          continue;
        }
        const heating = entity.state !== "off";
        const goal = heating ? target : ROOM;
        const diff = goal - current;
        // Heats quickly, easing in near the target; cools slowly.
        const step =
          diff > 0 ? Math.max(1, Math.round(diff * 0.2)) : Math.min(-1, Math.round(diff * 0.05));
        const next = diff === 0 ? current : Math.abs(diff) <= Math.abs(step) ? goal : current + step;
        const action = !heating ? "off" : next < target ? "heating" : "idle";
        if (next !== current || action !== attrs.hvac_action) {
          entity.update({ attributes: { current_temperature: next, hvac_action: action } });
        }
      }
    }
  };
  setInterval(tick, 1000);

  // A dashboard gets a fixed height before it renders; once it has, grow it
  // to fit its content, so the demo never scrolls inside the page (a phone
  // stacks the sections and needs much more room than a wide screen).
  const findScroller = (root) => {
    for (const el of root.querySelectorAll("*")) {
      if (el.classList.contains("scroller")) {
        return el;
      }
      const inner = el.shadowRoot && findScroller(el.shadowRoot);
      if (inner) {
        return inner;
      }
    }
    return null;
  };
  const fit = () => {
    for (const dashboard of document.querySelectorAll("ha-embed-dashboard")) {
      const scroller = findScroller(dashboard.shadowRoot ?? dashboard);
      if (scroller && scroller.scrollHeight > scroller.clientHeight + 1) {
        const extra = scroller.scrollHeight - scroller.clientHeight;
        dashboard.style.height = `${dashboard.getBoundingClientRect().height + extra}px`;
      }
    }
  };
  setInterval(fit, 500);
})();
