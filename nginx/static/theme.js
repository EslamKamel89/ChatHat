(() => {
  const root = document.documentElement;
  const key = "chathat.theme";

  function restoreTheme() {
    try {
      root.dataset.theme =
        localStorage.getItem(key) === "light" ? "light" : "dark";
    } catch {
      // Storage may be disabled. Keep the current page usable.
    }
  }

  restoreTheme();
  window.addEventListener("pageshow", restoreTheme);
  window.addEventListener("storage", restoreTheme);
  document.addEventListener("click", (event) => {
    if (!event.target.closest("[data-theme-toggle]")) return;
    const theme = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = theme;
    try {
      localStorage.setItem(key, theme);
    } catch {
      // The selection still applies until navigation.
    }
  });
})();
