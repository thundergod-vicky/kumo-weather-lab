/* Theme manager with localStorage persistence & chart re-theming hook */

const ThemeManager = {
  KEY: "weather_ai_theme",

  init() {
    const saved = localStorage.getItem(this.KEY);
    // Always default to Light Mode unless user explicitly chose Dark Mode
    const preferred = saved === "dark" ? "dark" : "light";
    this.apply(preferred);

    const sidebarBtn = document.getElementById("themeToggleBtn");
    const settingsBtn = document.getElementById("settingsThemeBtn");
    if (sidebarBtn) sidebarBtn.addEventListener("click", () => this.toggle());
    if (settingsBtn) settingsBtn.addEventListener("click", () => this.toggle());
  },

  apply(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(this.KEY, theme);
    const label = document.getElementById("themeLabel");
    if (label) label.textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
    window.dispatchEvent(new CustomEvent("themechanged", { detail: { theme } }));
  },

  toggle() {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    this.apply(current === "dark" ? "light" : "dark");
  },

  cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }
};
