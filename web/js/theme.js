// Sáng / Tối / Theo máy: chosen on /web (localStorage visa_web_theme: light | dark | empty = follow the device).
// Runs before the page is drawn (no flash); the same block is in index.html, guide.html and stats.html.
(() => {
  const mq = matchMedia("(prefers-color-scheme: dark)");
  const saved = () => {
    try {
      return localStorage.getItem("visa_web_theme") || "";
    } catch (e) {
      return "";
    }
  };
  window.applyTheme = (choice = saved()) => {
    const dark = choice === "dark" || (choice !== "light" && mq.matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  };
  applyTheme();
  mq.addEventListener("change", () => applyTheme());
  addEventListener("storage", (e) => {
    if (e.key === "visa_web_theme" || e.key === null) applyTheme();
  });
})();
