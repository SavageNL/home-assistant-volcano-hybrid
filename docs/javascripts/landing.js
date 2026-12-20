// The landing page (overrides/home.html): the hero illustration's numbers,
// the latest release under the hero buttons, and the header link of the
// section in view. Everything here is decoration; the page works without it.
(() => {
  const root = document.querySelector(".vl#top");
  if (!root) {
    return;
  }

  // The display and the climate tile follow the 10 s cycle of the CSS
  // animations: heat up to the target, then run the pump into the bag.
  const display = document.getElementById("vl-display");
  const tile = document.getElementById("vl-tile-state");
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (display && tile && !reduced) {
    const period = 10000;
    const start = performance.now();
    const target = 185;
    const from = 152;
    let last = "";
    const frame = (now) => {
      const t = ((now - start) % period) / period;
      let temp = target;
      let state;
      if (t < 0.36) {
        const p = t / 0.36;
        temp = Math.round(from + (target - from) * (1 - (1 - p) ** 2));
        state = `Heating · ${temp} °C`;
      } else if (t < 0.4) {
        state = `Ready · ${target} °C`;
      } else if (t < 0.8) {
        state = `Pump on · ${target} °C`;
      } else {
        state = `Heat · ${target} °C`;
      }
      const text = `${temp}°|${state}`;
      if (text !== last) {
        display.textContent = `${temp}°`;
        tile.textContent = state;
        last = text;
      }
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  }

  // Latest release, from GitHub's public API. Leaves the line empty when the
  // request fails or is rate limited.
  const version = document.getElementById("vl-version");
  if (version) {
    const repo = "SavageNL/home-assistant-volcano-hybrid";
    fetch(`https://api.github.com/repos/${repo}/releases/latest`)
      .then((response) => (response.ok ? response.json() : null))
      .then((release) => {
        if (!release || !release.tag_name) {
          return;
        }
        const days = Math.floor(
          (Date.now() - new Date(release.published_at).getTime()) / 86400000,
        );
        const when =
          days <= 0 ? "today" : days === 1 ? "yesterday" : `${days} days ago`;
        const link = document.createElement("a");
        link.href = release.html_url;
        link.textContent = release.tag_name;
        version.append("Latest release ", link, ` · ${when} · MIT licensed`);
      })
      .catch(() => {});
  }

  // Underline the header link of the section in view.
  const links = new Map();
  for (const link of document.querySelectorAll(".vl nav.links a")) {
    if (!link.getAttribute("href").startsWith("#")) {
      continue;
    }
    const section = document.getElementById(link.getAttribute("href").slice(1));
    if (section) {
      links.set(section, link);
    }
  }
  if (links.size > 0) {
    // The section whose top has passed just below the header is the active
    // one. Measured on scroll, so it follows a nav click straight away.
    const setActive = () => {
      const line = 120;
      let current = null;
      for (const section of links.keys()) {
        if (section.getBoundingClientRect().top <= line) {
          current = section;
        }
      }
      const atBottom =
        window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2;
      if (atBottom) {
        current = [...links.keys()].pop();
      }
      for (const [section, link] of links) {
        link.classList.toggle("active", section === current);
      }
    };
    let queued = false;
    window.addEventListener(
      "scroll",
      () => {
        if (!queued) {
          queued = true;
          requestAnimationFrame(() => {
            queued = false;
            setActive();
          });
        }
      },
      { passive: true },
    );
    setActive();
  }
})();
