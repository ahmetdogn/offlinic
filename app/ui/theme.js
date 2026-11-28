// Offlinic theme switch. Themes: "light" (Sprechstunde), "dark" (Nachtdienst), "contrast" (Kontrast), "auto" (follow macOS).
(function () {
  const KEY = "offlinic-theme";
  function setTheme(t) {
    if (t === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.dataset.theme = t;
    try { localStorage.setItem(KEY, t); } catch (e) {}
  }
  let saved = "auto";
  try { saved = localStorage.getItem(KEY) || "auto"; } catch (e) {}
  setTheme(saved);
  window.offlinicTheme = { set: setTheme, get: () => document.documentElement.dataset.theme || "auto" };
})();
