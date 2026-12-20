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
        if (heating && current < target && next >= target) {
          notify(provider, "Automation", `${attrs.friendly_name} reached ${target} °C`);
        }
        pumpTimer(provider, id, entity);
      }
    }
  };
  setInterval(tick, 1000);

  // Nobody runs the pump for long: like the Fill a bag script, the demo
  // switches it off again after a few seconds.
  const PUMP_SECONDS = 5;
  const pumpSince = new Map();
  const pumpTimer = (provider, id, entity) => {
    const key = `${provider.id}/${id}`;
    if (entity.attributes.fan_mode !== "on") {
      pumpSince.delete(key);
      return;
    }
    const since = pumpSince.get(key) ?? Date.now();
    pumpSince.set(key, since);
    if (Date.now() - since >= PUMP_SECONDS * 1000) {
      pumpSince.delete(key);
      entity.update({ attributes: { fan_mode: "off" } });
      notify(provider, "Script", `Pump off after ${PUMP_SECONDS} seconds`);
    }
  };

  // A notification like Home Assistant's own, shown at the bottom of the demo
  // that is on screen (it stays in view while the demo scrolls past) and only
  // while one is. The label says what sends it in a real setup, as the
  // dashboard YAML does not include it.
  const frames = new Map();
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      frames.set(entry.target, entry.isIntersecting);
    }
  });
  const frameOf = (el) => el.closest(".browser") ?? el.closest(".ha-demo") ?? el.parentElement;
  for (const el of document.querySelectorAll("ha-embed-dashboard, ha-embed-section, ha-embed-card")) {
    const frame = frameOf(el);
    if (!frames.has(frame)) {
      frames.set(frame, false);
      observer.observe(frame);
    }
  }
  const notify = (provider, source, text) => {
    const frame = [...frames.keys()].find(
      (f) => frames.get(f) && f.querySelector(`[provider="${provider.id}"]`)
    );
    if (!frame) {
      return;
    }
    let stack = frame.querySelector(":scope > .ha-demo-toasts");
    if (!stack) {
      stack = document.createElement("div");
      stack.className = "ha-demo-toasts";
      stack.setAttribute("role", "status");
      frame.append(stack);
    }
    const toast = document.createElement("div");
    toast.className = "ha-demo-toast";
    const label = document.createElement("span");
    label.className = "ha-demo-toast-source";
    label.textContent = source;
    toast.append(label, text);
    stack.append(toast);
    requestAnimationFrame(() => requestAnimationFrame(() => toast.classList.add("shown")));
    setTimeout(() => {
      toast.classList.remove("shown");
      setTimeout(() => toast.remove(), 300);
    }, 4000);
  };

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
