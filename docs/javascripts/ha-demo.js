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
})();
