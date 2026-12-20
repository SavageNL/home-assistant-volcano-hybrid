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
