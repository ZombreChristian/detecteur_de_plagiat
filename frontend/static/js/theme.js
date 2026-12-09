/* TDRDOC-SCAN — thème clair / sombre / système et menu mobile.
   Le thème est appliqué dès le <head> (voir le script en ligne des gabarits)
   pour éviter un flash ; ce fichier gère les boutons et les préférences. */
(() => {
  const KEY = "docsec-theme";
  const media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

  function read() {
    try { return localStorage.getItem(KEY) || "system"; } catch (e) { return "system"; }
  }
  function resolve(choice) {
    if (choice === "light" || choice === "dark") return choice;
    return media && media.matches ? "dark" : "light";
  }
  function apply(choice, save) {
    document.documentElement.dataset.theme = resolve(choice);
    if (save) { try { localStorage.setItem(KEY, choice); } catch (e) {} }
    document.querySelectorAll('input[name="theme-choice"]').forEach((input) => {
      input.checked = input.value === choice;
    });
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      const dark = document.documentElement.dataset.theme === "dark";
      button.setAttribute("aria-label", dark ? "Passer en mode clair" : "Passer en mode sombre");
      button.setAttribute("title", dark ? "Passer en mode clair" : "Passer en mode sombre");
    });
  }

  apply(read(), false);
  if (media && media.addEventListener) {
    media.addEventListener("change", () => { if (read() === "system") apply("system", false); });
  }

  function init() {
    apply(read(), false);
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.addEventListener("click", () => {
        apply(document.documentElement.dataset.theme === "dark" ? "light" : "dark", true);
      });
    });
    document.querySelectorAll('input[name="theme-choice"]').forEach((input) => {
      input.addEventListener("change", () => apply(input.value, true));
    });
    document.querySelectorAll("[data-nav-toggle]").forEach((button) => {
      button.addEventListener("click", () => {
        const open = document.documentElement.dataset.nav === "open";
        document.documentElement.dataset.nav = open ? "" : "open";
        button.setAttribute("aria-expanded", String(!open));
      });
    });
    document.querySelector(".main")?.addEventListener("click", (event) => {
      if (document.documentElement.dataset.nav === "open" && !event.target.closest("[data-nav-toggle]")) {
        document.documentElement.dataset.nav = "";
      }
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
