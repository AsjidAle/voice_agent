/* Careers pages (app/api/careers.py). Everything works without this. On a role page it shows the chosen CV's name and
   size, warns about a file over the limit or of the wrong type before sending, and highlights the box while a file is
   dragged. (The phone menu: /site/nav.js.) */
(function () {
  // the form posts to /careers/<role>#apply (so a mistake shows at the form); the thank-you page it goes on to
  // inherits that #apply, which means nothing there
  if (/\/thanks$/.test(location.pathname) && location.hash && history.replaceState) {
    history.replaceState(null, "", location.pathname + location.search);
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
