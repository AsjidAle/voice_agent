/* Careers pages (app/api/careers.py). Everything works without this. It closes the phone menu after a tap on a link,
   on Escape or on a tap outside (as on the home page), and on a role page shows the chosen CV's name and size, warns
   about a file over the limit or of the wrong type before sending, and highlights the box while a file is dragged. */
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

  var input = document.getElementById("f-cv");
  if (!input) return;
  var box = input.closest(".drop"), name = box.querySelector("[data-name]"), hint = box.querySelector("[data-hint]");
  var first = [name.textContent, hint.textContent], max = parseInt(input.getAttribute("data-max"), 10) || 5242880;
  function show() {
    var f = input.files && input.files[0];
    box.classList.remove("has", "bad");
    input.setCustomValidity("");
    if (!f) { name.textContent = first[0]; hint.textContent = first[1]; return; }
    var okType = /\.(pdf|docx?)$/i.test(f.name), okSize = f.size <= max;
    name.textContent = f.name;
    if (!okType) { box.classList.add("bad"); hint.textContent = "Please choose a PDF or Word file."; input.setCustomValidity("Please choose a PDF or Word file."); return; }
    if (!okSize) { box.classList.add("bad"); hint.textContent = "This file is over 5 MB. Please choose a smaller one."; input.setCustomValidity("Your CV must be 5 MB or smaller."); return; }
    box.classList.add("has");
    hint.textContent = (f.size < 1048576 ? Math.max(1, Math.round(f.size / 1024)) + " KB" : (f.size / 1048576).toFixed(1) + " MB") + " · choose again to change it";
  }
  input.addEventListener("change", show);
  ["dragenter", "dragover"].forEach(function (t) { input.addEventListener(t, function () { box.classList.add("over"); }); });
  ["dragleave", "drop"].forEach(function (t) { input.addEventListener(t, function () { box.classList.remove("over"); }); });
  show();
})();
