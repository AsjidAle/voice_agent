// Appearance from Settings (this device). Dark (the landing page's navy) unless they chose "light" or "system".
// Loaded in <head> so it applies before the page paints (a separate file: the CSP doesn't allow inline scripts).
(function () {
  var t = null;
  try { t = localStorage.getItem("va_theme"); } catch (e) {}
  if (t === "light") document.documentElement.setAttribute("data-theme", "light");
  else if (t !== "system") document.documentElement.setAttribute("data-theme", "dark");
})();
