(() => {
  const KEY = "meshop.theme";
  const CHANNEL = "meshop-cop";

  function current() {
    return localStorage.getItem(KEY) === "night" ? "night" : "day";
  }

  function paintButtons(theme) {
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.textContent = theme === "night" ? "Mode jour" : "Mode nuit";
      button.setAttribute("aria-pressed", theme === "night" ? "true" : "false");
      button.title = theme === "night" ? "Passer en mode jour" : "Passer en mode nuit";
    });
  }

  function apply(theme) {
    const next = theme === "night" ? "night" : "day";
    document.documentElement.dataset.theme = next;
    document.documentElement.style.colorScheme = next === "night" ? "dark" : "light";
    paintButtons(next);
    return next;
  }

  function setTheme(theme) {
    const next = apply(theme);
    localStorage.setItem(KEY, next);
    try {
      new BroadcastChannel(CHANNEL).postMessage({ type: "theme", theme: next });
    } catch {
      /* Le navigateur peut refuser le canal entre fenêtres. */
    }
    return next;
  }

  function toggle() {
    return setTheme(current() === "night" ? "day" : "night");
  }

  apply(current());
  document.addEventListener("DOMContentLoaded", () => paintButtons(current()));

  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-theme-toggle]");
    if (!button) return;
    toggle();
  });

  window.addEventListener("storage", (event) => {
    if (event.key === KEY) apply(current());
  });

  try {
    const channel = new BroadcastChannel(CHANNEL);
    channel.addEventListener("message", (event) => {
      if (event.data && event.data.type === "theme") apply(event.data.theme);
    });
  } catch {
    /* Pas de synchronisation entre fenêtres. */
  }

  window.MeshOPTheme = { current, apply, setTheme, toggle };
})();
