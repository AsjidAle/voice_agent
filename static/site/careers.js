/* Careers pages (app/api/careers.py). Everything works without this. On a role page it shows the chosen CV's name and
   size, warns about a file over the limit or of the wrong type before sending, and highlights the box while a file is
   dragged. (The phone menu: /site/nav.js.) */
(function () {
  // the form posts to /careers/<role>#apply (so a mistake shows at the form); the thank-you page it goes on to
  // inherits that #apply, which means nothing there
  if (/\/thanks$/.test(location.pathname) && location.hash && history.replaceState) {
    history.replaceState(null, "", location.pathname + location.search);
  }

  // /careers: the team menu marks the team being read
  var tnav = document.querySelector(".tnav");
  if (tnav && "IntersectionObserver" in window) {
    var links = tnav.querySelectorAll("a"), seen = {};
    var mark = function (id) { links.forEach(function (a) { a.setAttribute("aria-current", String(a.getAttribute("href") === "#" + id)); }); };
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (x) { seen[x.target.id] = x.isIntersecting; });
      var first = [].find.call(document.querySelectorAll(".tsec"), function (sec) { return seen[sec.id]; });
      mark(first ? first.id : "roles");
    }, { rootMargin: "-90px 0px -55% 0px" });
    document.querySelectorAll(".tsec").forEach(function (sec) { io.observe(sec); });
  }

  // Dropdowns drawn in the site's style. The browser's own list can't be styled (on a Mac it is always the light system
  // menu), so each <select> in the form gets a button and a list of ours; the <select> stays underneath, hidden, and
  // still holds the value, sends it and checks it is filled in. Mouse, touch and keyboard (arrows, Enter, Escape, typing).
  [].forEach.call(document.querySelectorAll(".selw select"), function (sel, n) {
    var wrap = sel.parentNode, id = "sl-" + n;
    var btn = document.createElement("button"), list = document.createElement("ul");
    btn.type = "button"; btn.className = "sel-btn";
    btn.setAttribute("aria-haspopup", "listbox"); btn.setAttribute("aria-expanded", "false"); btn.setAttribute("aria-controls", id);
    var lab = sel.id && document.querySelector("label[for='" + sel.id + "']");
    btn.setAttribute("aria-label", (lab ? lab.textContent.replace(/\(optional\)/, "").trim() : sel.getAttribute("aria-label") || "Choose"));
    list.id = id; list.className = "sel-list"; list.setAttribute("role", "listbox"); list.hidden = true;
    var opts = [].filter.call(sel.options, function (o) { return o.value || !sel.required; });
    opts.forEach(function (o) {
      var li = document.createElement("li");
      li.setAttribute("role", "option"); li.textContent = o.value ? o.textContent : "None";
      if (!o.value) li.className = "none";
      li.addEventListener("mousedown", function (e) { e.preventDefault(); });
      li.addEventListener("click", function () { pick(opts.indexOf(o)); close(true); });
      list.appendChild(li);
    });
    var items = list.children, act = -1;
    wrap.classList.add("js"); sel.tabIndex = -1; sel.setAttribute("aria-hidden", "true");
    wrap.appendChild(btn); wrap.appendChild(list);
    function paint() {
      var o = sel.options[sel.selectedIndex];
      btn.textContent = o ? o.textContent : "";
      btn.classList.toggle("ph", !sel.value);
      for (var i = 0; i < items.length; i++) items[i].setAttribute("aria-selected", String(opts[i] === o));
    }
    function hi(i) {
      if (!items.length) return;
      act = (i + items.length) % items.length;
      for (var j = 0; j < items.length; j++) items[j].classList.toggle("act", j === act);
      var it = items[act];
      if (it.offsetTop < list.scrollTop) list.scrollTop = it.offsetTop;
      else if (it.offsetTop + it.offsetHeight > list.scrollTop + list.clientHeight) list.scrollTop = it.offsetTop + it.offsetHeight - list.clientHeight;
    }
    function pick(i) {
      sel.value = opts[i].value; paint();
      sel.dispatchEvent(new Event("change", { bubbles: true }));
    }
    function open() {
      if (!list.hidden) return;
      list.hidden = false; btn.setAttribute("aria-expanded", "true");
      var r = btn.getBoundingClientRect();
      list.classList.toggle("up", innerHeight - r.bottom < Math.min(300, list.scrollHeight + 12) && r.top > innerHeight - r.bottom);
      hi(Math.max(0, opts.indexOf(sel.options[sel.selectedIndex])));
    }
    function close(focus) {
      if (list.hidden) return;
      list.hidden = true; btn.setAttribute("aria-expanded", "false");
      if (focus) btn.focus();
    }
    btn.addEventListener("click", function () { list.hidden ? open() : close(); });
    btn.addEventListener("keydown", function (e) {
      var k = e.key;
      if (k === "ArrowDown" || k === "ArrowUp") { e.preventDefault(); if (list.hidden) open(); else hi(act + (k === "ArrowDown" ? 1 : -1)); }
      else if (k === "Home" || k === "End") { if (!list.hidden) { e.preventDefault(); hi(k === "Home" ? 0 : items.length - 1); } }
      else if (k === "Enter" || k === " ") { e.preventDefault(); if (list.hidden) open(); else { if (act >= 0) pick(act); close(true); } }
      else if (k === "Escape") { if (!list.hidden) { e.preventDefault(); close(true); } }
      else if (k === "Tab") { if (!list.hidden) { if (act >= 0) pick(act); close(); } }
      else if (k.length === 1 && /\S/.test(k)) {
        for (var i = 1; i <= items.length; i++) {
          var j = ((list.hidden ? opts.indexOf(sel.options[sel.selectedIndex]) : act) + i) % items.length;
          if (items[j].textContent.toLowerCase().indexOf(k.toLowerCase()) === 0) { if (list.hidden) pick(j); else hi(j); break; }
        }
      }
    });
    document.addEventListener("mousedown", function (e) { if (!wrap.contains(e.target)) close(); });
    sel.addEventListener("focus", function () { btn.focus(); });   // the browser's "please fill this in" goes to our button
    sel.addEventListener("invalid", function () { btn.classList.add("bad"); });
    sel.addEventListener("change", function () { btn.classList.remove("bad"); paint(); });
    paint();
  });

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
