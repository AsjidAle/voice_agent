/* The site header's phone menu (landing.site_nav) on pages other than the home page (which has its own copy in
   landing.js): it opens without this; this closes it after a tap on a link, on Escape or on a tap outside. */
(function () {
  var m = document.querySelector(".mmenu");
  if (m) {
    var sum = m.querySelector("summary");
    var sync = function () { sum.setAttribute("aria-expanded", String(m.open)); };
    m.addEventListener("toggle", sync); sync();
    m.querySelectorAll(".mm-panel a").forEach(function (a) { a.addEventListener("click", function () { m.open = false; }); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && m.open) { m.open = false; sum.focus(); } });
    document.addEventListener("click", function (e) { if (m.open && !m.contains(e.target)) m.open = false; });
  }
})();
