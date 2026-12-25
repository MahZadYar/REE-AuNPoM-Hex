/**
 * Unified Light / Dark Theme Controller for Raman Enhancement Efficacy Companion Suite.
 * Persists preference in localStorage ("ree-theme"), applies data-theme on <html>,
 * swaps [data-light-src][data-dark-src] images, and notifies studio.js to re-render
 * active PDF.js / SVG plates in-place on the neutral G20 (#161616) dark canvas.
 */

const STORAGE_KEY = "ree-theme";

function getActiveTheme() {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

function syncThemedImages(theme) {
  document.querySelectorAll("img[data-light-src][data-dark-src]").forEach((img) => {
    const next = theme === "dark" ? img.dataset.darkSrc : img.dataset.lightSrc;
    if (next && img.getAttribute("src") !== next) {
      img.setAttribute("src", next);
    }
  });
}

function updateToggleButton(btn, theme) {
  if (!btn) return;
  const isDark = theme === "dark";
  btn.textContent = isDark ? "☀ Light" : "☾ Dark";
  btn.setAttribute("aria-pressed", String(isDark));
  btn.setAttribute("title", isDark ? "Switch to Light Theme" : "Switch to Dark Theme");
}

function applyTheme(theme, { persist = true, emit = true } = {}) {
  const normalized = theme === "dark" ? "dark" : "light";
  if (normalized === "dark") {
    document.documentElement.dataset.theme = "dark";
  } else {
    delete document.documentElement.dataset.theme;
  }
  if (persist) {
    try {
      localStorage.setItem(STORAGE_KEY, normalized);
    } catch (_) {}
  }
  syncThemedImages(normalized);
  updateToggleButton(document.getElementById("theme-toggle-btn"), normalized);
  if (emit) {
    window.dispatchEvent(new CustomEvent("ree-theme-change", { detail: { theme: normalized } }));
  }
}

function initTheme() {
  let initial = "dark";
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "dark" || saved === "light") initial = saved;
  } catch (_) {}
  applyTheme(initial, { persist: false, emit: false });

  const btn = document.getElementById("theme-toggle-btn");
  if (btn) {
    btn.addEventListener("click", () => {
      const next = getActiveTheme() === "dark" ? "light" : "dark";
      applyTheme(next);
      if (typeof window.gtag === "function") {
        window.gtag("event", "theme_toggle", { theme: next });
      }
    });
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initTheme, { once: true });
} else {
  initTheme();
}

export { getActiveTheme, applyTheme };
