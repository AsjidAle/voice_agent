/* Platform admin (the SaaS operator): a small hash-routed single-page app. No build step, no dependencies.
   Looks like the owner dashboard: it uses /admin/app.css and adds only what's missing in app.css. */
(function () {
  "use strict";

  var TOKEN_KEY = "va_platform_token";
  var main = document.getElementById("main");
  var me = null;
  var twoFactor = null;   // "required" (enter the code) | "setup" (first time) when the password worked but the code is due
  var cleanups = [];

  // ---------- utilities (same as the owner dashboard) ----------
  /** The Reyoz mark (static/site/reyoz-mark.svg): white ring and live dot on .logo's gradient tile. */
  var LOGO_SVG = '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false"><path fill="none" stroke="#fff" stroke-width="5.5" stroke-linecap="round" d="M47.45 27.86A16 16 0 1 1 36.14 16.55"/><circle cx="32" cy="32" r="5" fill="#fff"/><circle cx="43.31" cy="20.69" r="4.5" fill="#4ADE80"/></svg>';
  function logoMark() { var s = h("span.logo", { "aria-hidden": "true" }); s.innerHTML = LOGO_SVG; return s; }

  function store(key, value) {
    try { value == null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch (e) { /* ignore */ }
  }
  function read(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }
  var token = read(TOKEN_KEY);

  /** h("div.card", {onclick: fn}, child, "text") -> element. Text is always set safely. */
  function h(sel, attrs) {
    var parts = sel.split("."), el = document.createElement(parts[0] || "div");
    if (parts.length > 1) el.className = parts.slice(1).join(" ");
    var kids = Array.prototype.slice.call(arguments, 2);
    if (attrs && (attrs.nodeType || typeof attrs !== "object" || Array.isArray(attrs))) { kids.unshift(attrs); attrs = null; }
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (v == null || v === false) return;
      if (k.slice(0, 2) === "on") el.addEventListener(k.slice(2), v);
      else if (k === "html") el.innerHTML = v;           // only for trusted static markup
      else if (k in el && k !== "list" && typeof v !== "string") el[k] = v;
      else if (k === "value" || k === "checked" || k === "disabled" || k === "hidden") el[k] = v;
      else el.setAttribute(k, v === true ? "" : v);
    });
    kids.forEach(function add(c) {
      if (c == null || c === false) return;
      if (Array.isArray(c)) return c.forEach(add);
      el.appendChild(c.nodeType ? c : document.createTextNode(String(c)));
    });
    return el;
  }
  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }
  function uid() { return "f" + Math.random().toString(36).slice(2, 9); }
  function humanise(key) { var s = String(key == null ? "" : key).replace(/_/g, " "); return s.charAt(0).toUpperCase() + s.slice(1); }
  function when(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    return isNaN(d) ? "" : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
  }
  function day(iso) {
    if (!iso) return "—";
    var d = new Date(iso);
    return isNaN(d) ? "—" : d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
  }
  function ago(iso) {
    var t = new Date(iso).getTime(); if (isNaN(t)) return "";
    var s = Math.round((Date.now() - t) / 1000);
    if (s < 60) return "just now";
    if (s < 3600) return Math.floor(s / 60) + " min ago";
    if (s < 86400) return Math.floor(s / 3600) + " h ago";
    if (s < 7 * 86400) return Math.floor(s / 86400) + " d ago";
    return new Date(t).toLocaleDateString(undefined, { day: "numeric", month: "short" });
  }
  var SYM = { gbp: "£", usd: "$" };
  function money(cents, cur) {
    var v = (cents || 0) / 100, s = SYM[(cur || "usd").toLowerCase()] || "";
    return s + (v % 1 ? v.toFixed(2) : v.toLocaleString());
  }
  function toCents(v) { var n = parseFloat(String(v).replace(/[^0-9.]/g, "")); return isNaN(n) ? 0 : Math.round(n * 100); }
  function fromCents(c) { return c == null ? "" : String((c || 0) / 100); }

  var toastTimer;
  function toast(msg, bad) {
    var t = document.getElementById("toast");
    t.textContent = msg; t.className = "toast show" + (bad ? " bad" : "");
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.className = "toast"; }, 3500);
  }
  function errText(detail) {
    if (Array.isArray(detail)) return detail.map(function (d) { return (d.loc || []).slice(-1)[0] + ": " + d.msg; }).join("; ");
    return typeof detail === "string" ? detail : "";
  }
  /** Every call to our API, in one place. The platform APIs answer {success, message, data} (app/api/base.py): this
   *  returns the data, or throws an Error carrying the server's message, the HTTP status and any field errors.
   *  opts: {json} sends JSON, {body} sends a file as it is, {headers} adds headers. */
  function request(method, path, opts) {
    opts = opts || {};
    var headers = Object.assign({}, opts.headers || {}), body = opts.body;
    if (token) headers.Authorization = "Bearer " + token;
    if (opts.json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.json); }
    return fetch(path, { method: method, headers: headers, body: body }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (res) {
        if (r.status === 401 && token && path.indexOf("/api/auth/login") !== 0) { logout(); throw new Error("Please log in again"); }
        if (!r.ok || res.success === false) {
          var e = new Error(errMessage(res) || "Request failed (" + r.status + ")"); e.status = r.status; e.errors = res.errors; throw e;
        }
        return res && res.success === true && "data" in res ? res.data : res;
      });
    });
  }
  function errMessage(res) { return !res ? "" : res.success === false && typeof res.message === "string" ? res.message : errText(res.detail); }
  function api(method, path, body) { return request(method, path, { json: body }); }
  function fail(e) { toast(e.message || "Something went wrong", true); }
  function busy(btn, promise) {
    btn.disabled = true;
    return promise.catch(fail).then(function (v) { btn.disabled = false; return v; });
  }
  function copyText(text, btn) {
    (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject())
      .then(function () { if (btn) { var t = btn.textContent; btn.textContent = "Copied"; setTimeout(function () { btn.textContent = t; }, 1500); } else toast("Copied"); })
      .catch(function () { toast("Select the text and copy it manually", true); });
  }
  function copyBtn(getText, label) {
    return h("button.btn.sm", { type: "button", onclick: function (e) { e.stopPropagation(); copyText(getText(), e.currentTarget); } }, label || "Copy");
  }
  function switchEl(label, checked, onchange) {
    return h("label.switch", h("input", { type: "checkbox", role: "switch", checked: !!checked, onchange: onchange }), label);
  }
  function field(label, input, help) {
    var id = input.id || (input.id = uid());
    return h("div.field", h("label", { for: id }, label, help ? h("span.help", help) : null), input);
  }
  function input(type, value, attrs) { return h("input", Object.assign({ type: type || "text", value: value == null ? "" : String(value) }, attrs || {})); }
  function select(options, value, attrs) {
    var s = h("select", attrs || {}, options.map(function (o) { return h("option", { value: o[0] }, o[1]); }));
    s.value = value == null ? "" : value;
    return s;
  }
  function multiSelect(options, values, placeholder) {
    var s = h("select", { multiple: true, "data-placeholder": placeholder || "Choose…" }, options.map(function (o) {
      return h("option", { value: o[0], selected: (values || []).indexOf(o[0]) !== -1 }, o[1]);
    }));
    s.values = function () { return Array.prototype.filter.call(s.options, function (o) { return o.selected; }).map(function (o) { return o.value; }); };
    return s;
  }

  // Copied from static/admin/app.js so selects match the owner dashboard. Keep the two in step.
  // ---------- Select (react-select style) ----------
  // Every <select> in the dashboard is upgraded on insertion: a searchable, keyboard-friendly control
  // in the style of react-select. The native <select> stays in the DOM, hidden, as the source of
  // truth: code keeps reading and setting .value and listening for "change" as before.
  var NATIVE_VALUE = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");
  var openSelect = null;

  function enhanceSelect(sel) {
    if (sel._rs || sel.closest(".rs-skip")) return;
    var multi = sel.multiple, focused = -1, shown = [], query = "";
    var input = h("input.rs-input", { type: "text", autocomplete: "off", spellcheck: false, "aria-autocomplete": "list",
      role: "combobox", "aria-expanded": "false", "aria-haspopup": "listbox" });
    var shownValue = h("span.rs-disp");     // chips / value / placeholder; the input stays put so it keeps focus
    var valueBox = h("div.rs-value", shownValue, input);
    var clearBtn = h("span.rs-clear", { "aria-hidden": "true", title: "Clear", html:
      '<svg viewBox="0 0 20 20" width="16" height="16"><path d="M14.3 5.7a1 1 0 0 0-1.4 0L10 8.6 7.1 5.7a1 1 0 1 0-1.4 1.4L8.6 10l-2.9 2.9a1 1 0 1 0 1.4 1.4l2.9-2.9 2.9 2.9a1 1 0 0 0 1.4-1.4L11.4 10l2.9-2.9a1 1 0 0 0 0-1.4z" fill="currentColor"/></svg>' });
    var chevron = h("span.rs-chev", { "aria-hidden": "true", html:
      '<svg viewBox="0 0 20 20" width="18" height="18"><path d="M4.5 7.5 10 13l5.5-5.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>' });
    var menu = h("div.rs-menu", { role: "listbox", id: uid(), hidden: true, "aria-multiselectable": multi ? "true" : null });
    var control = h("div.rs-control", valueBox, h("div.rs-ind", clearBtn, h("span.rs-sep"), chevron));
    var wrap = h("div.rs" + (multi ? ".rs-multi" : ""), control, menu);
    input.setAttribute("aria-controls", menu.id);
    sel.classList.add("rs-native");
    sel.tabIndex = -1;
    sel.setAttribute("aria-hidden", "true");
    sel.parentNode.insertBefore(wrap, sel);
    wrap.appendChild(sel);
    sel._rs = { input: input, sync: sync };

    // keep the control in step when code sets .value directly
    Object.defineProperty(sel, "value", { configurable: true,
      get: function () { return NATIVE_VALUE.get.call(sel); },
      set: function (v) { NATIVE_VALUE.set.call(sel, v); sync(); } });
    sel.focus = function () { input.focus(); };
    new MutationObserver(sync).observe(sel, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled"] });
    sel.addEventListener("change", sync);

    function opts() { return Array.prototype.slice.call(sel.options); }
    function chosen() { return opts().filter(function (o) { return o.selected && o.value !== ""; }); }
    function placeholder() {
      var empty = opts().filter(function (o) { return o.value === ""; })[0];
      return sel.getAttribute("data-placeholder") || (empty ? empty.textContent : "Select…");
    }
    function clearable() { return multi || sel.hasAttribute("data-clearable"); }

    function sync() {
      clear(shownValue);
      wrap.classList.toggle("disabled", sel.disabled);
      input.disabled = sel.disabled;
      var picked = chosen();
      if (multi) {
        picked.forEach(function (o) {
          shownValue.appendChild(h("span.rs-chip", h("span", o.textContent),
            h("span.rs-chip-x", { role: "button", "aria-label": "Remove " + o.textContent, onmousedown: function (e) {
              e.preventDefault(); e.stopPropagation(); o.selected = false; changed();
            }, html: '<svg viewBox="0 0 20 20" width="14" height="14"><path d="M14.3 5.7a1 1 0 0 0-1.4 0L10 8.6 7.1 5.7a1 1 0 1 0-1.4 1.4L8.6 10l-2.9 2.9a1 1 0 1 0 1.4 1.4l2.9-2.9 2.9 2.9a1 1 0 0 0 1.4-1.4L11.4 10l2.9-2.9a1 1 0 0 0 0-1.4z" fill="currentColor"/></svg>' })));
        });
      }
      var single = !multi && picked[0];
      if (!query) {
        if (single) shownValue.appendChild(h("span.rs-single", single.textContent));
        else if (!picked.length) shownValue.appendChild(h("span.rs-ph", placeholder()));
      }
      clearBtn.hidden = !(clearable() && picked.length && !sel.disabled);
      control.querySelector(".rs-sep").hidden = clearBtn.hidden;
      input.setAttribute("aria-label", (sel.labels && sel.labels[0] ? sel.labels[0].textContent + ": " : "")
        + (picked.map(function (o) { return o.textContent; }).join(", ") || placeholder()));
    }

    function changed() {
      sel.dispatchEvent(new Event("change", { bubbles: true }));
      sel.dispatchEvent(new Event("input", { bubbles: true }));
    }

    function render() {
      clear(menu);
      var q = query.trim().toLowerCase();
      shown = opts().filter(function (o) {
        return !(o.value === "" && (multi || clearable())) && (!multi || !o.selected)
          && (!q || o.textContent.toLowerCase().indexOf(q) !== -1);
      });
      // sel.createOption(typed) -> a new value to offer ("Use …"), or { error } to say why the typed text can't be used
      var made = q && sel.createOption ? sel.createOption(query.trim()) : null;
      if (typeof made === "string" && !opts().some(function (o) { return o.value === made; }))
        shown.push({ value: made, textContent: "Use " + made, isNew: true });
      if (!shown.length) { menu.appendChild(h("div.rs-empty", made && made.error ? made.error : q ? "No options" : "Nothing left to choose")); return; }
      if (focused >= shown.length) focused = shown.length - 1;
      shown.forEach(function (o, i) {
        menu.appendChild(h("div.rs-opt", { role: "option", id: menu.id + "-" + i,
          class: "rs-opt" + (i === focused ? " focused" : "") + (o.selected ? " selected" : "") + (o.disabled ? " off" : ""),
          "aria-selected": String(o.selected), "aria-disabled": o.disabled ? "true" : null,
          onmousedown: function (e) { e.preventDefault(); choose(i); },
          onmousemove: function () { if (focused !== i) { focused = i; mark(); } } }, o.textContent));
      });
      if (sel.createHint && !q) menu.appendChild(h("div.rs-hint", sel.createHint));
      mark();
    }
    function mark() {
      Array.prototype.forEach.call(menu.children, function (el, i) { el.classList.toggle("focused", i === focused); });
      var el = menu.children[focused];
      if (el && el.classList.contains("rs-opt")) {
        input.setAttribute("aria-activedescendant", el.id);
        if (el.offsetTop < menu.scrollTop) menu.scrollTop = el.offsetTop;
        else if (el.offsetTop + el.offsetHeight > menu.scrollTop + menu.clientHeight) menu.scrollTop = el.offsetTop + el.offsetHeight - menu.clientHeight;
      } else input.removeAttribute("aria-activedescendant");
    }

    function open() {
      if (sel.disabled || !menu.hidden) return;
      if (openSelect && openSelect !== close) openSelect();
      openSelect = close;
      menu.hidden = false; wrap.classList.add("open"); input.setAttribute("aria-expanded", "true");
      var current = multi ? -1 : shownIndexOfSelected();
      render();
      focused = current >= 0 ? current : 0;
      mark();
      var el = menu.children[focused];   // show the current choice in the middle of the list
      if (el && current >= 0) menu.scrollTop = Math.max(0, el.offsetTop - (menu.clientHeight - el.offsetHeight) / 2);
      // open upwards when there's no room below
      var r = control.getBoundingClientRect();
      wrap.classList.toggle("up", window.innerHeight - r.bottom < Math.min(280, menu.scrollHeight + 12) && r.top > window.innerHeight - r.bottom);
    }
    function shownIndexOfSelected() {
      shown = opts().filter(function (o) { return !(o.value === "" && clearable()); });
      return shown.findIndex(function (o) { return o.selected; });
    }
    function close() {
      if (menu.hidden) return;
      menu.hidden = true; wrap.classList.remove("open", "up"); input.setAttribute("aria-expanded", "false");
      query = ""; input.value = ""; focused = -1;
      if (openSelect === close) openSelect = null;
      sync();
    }
    function choose(i) {
      var o = shown[i];
      if (!o || o.disabled) return;
      if (o.isNew) { var opt = h("option", { value: o.value }, o.value); sel.appendChild(opt); o = opt; }
      if (multi) { o.selected = true; query = ""; input.value = ""; changed(); render(); }
      else {
        var was = sel.value;
        NATIVE_VALUE.set.call(sel, o.value);
        close();
        if (was !== o.value) changed();
      }
    }

    control.addEventListener("mousedown", function (e) {
      if (sel.disabled) return;
      if (e.target.closest(".rs-clear")) {
        e.preventDefault();
        opts().forEach(function (o) { o.selected = false; });
        if (!multi) NATIVE_VALUE.set.call(sel, "");
        changed(); input.focus(); return;
      }
      if (e.target !== input) e.preventDefault();
      input.focus();
      menu.hidden ? open() : (e.target.closest(".rs-chev") ? close() : null);
    });
    input.addEventListener("focus", function () { wrap.classList.add("focus"); });
    input.addEventListener("blur", function () { wrap.classList.remove("focus"); close(); });
    input.addEventListener("input", function () {
      query = input.value; open(); focused = 0; render(); sync();
    });
    input.addEventListener("keydown", function (e) {
      var k = e.key;
      if (k === "ArrowDown" || k === "ArrowUp") {
        e.preventDefault();
        if (menu.hidden) return open();
        focused = Math.max(0, Math.min(shown.length - 1, focused + (k === "ArrowDown" ? 1 : -1))); mark();
      } else if (k === "Home" && !menu.hidden && !query) { e.preventDefault(); focused = 0; mark(); }
      else if (k === "End" && !menu.hidden && !query) { e.preventDefault(); focused = shown.length - 1; mark(); }
      else if (k === "PageDown" || k === "PageUp") {
        if (menu.hidden) return;
        e.preventDefault(); focused = Math.max(0, Math.min(shown.length - 1, focused + (k === "PageDown" ? 8 : -8))); mark();
      } else if (k === "Enter") {
        e.preventDefault();               // like a native select: Enter never submits the form
        menu.hidden ? open() : choose(focused);
      } else if (k === " " && !query) {
        e.preventDefault(); menu.hidden ? open() : choose(focused);
      } else if (k === "Escape") {
        if (!menu.hidden) { e.preventDefault(); e.stopPropagation(); close(); }
      } else if (k === "Tab") { close(); }
      else if (k === "Backspace" && multi && !input.value) {
        var last = chosen().slice(-1)[0];
        if (last) { last.selected = false; changed(); }
      }
    });
    sync();
  }

  function enhanceSelects(root) {
    if (root.tagName === "SELECT") return enhanceSelect(root);
    if (root.querySelectorAll) Array.prototype.forEach.call(root.querySelectorAll("select:not(.rs-native)"), enhanceSelect);
    enhanceNumbers(root);
  }
  /** Number fields: the browser's own up/down arrows are hidden (they clash with the design); a neat − / + pair sits
   *  inside the right edge instead. The input stays a real number input, so typing, validation and form values are unchanged. */
  function enhanceNumber(inp) {
    if (inp._num || inp.type !== "number" || inp.closest(".num-skip") || !inp.parentNode) return;
    inp._num = true;
    var wrap = document.createElement("span");
    wrap.className = "num-wrap";
    inp.parentNode.insertBefore(wrap, inp);
    wrap.appendChild(inp);
    function step(dir) {
      if (inp.disabled || inp.readOnly) return;
      try { if (dir > 0) inp.stepUp(); else inp.stepDown(); }
      catch (e) { var v = parseFloat(inp.value) || 0; inp.value = String(v + dir * (parseFloat(inp.step) || 1)); }
      inp.dispatchEvent(new Event("input", { bubbles: true }));
      inp.dispatchEvent(new Event("change", { bubbles: true }));
    }
    function btn(dir, label, path) {
      var b = document.createElement("button");
      b.type = "button"; b.tabIndex = -1; b.className = "num-btn"; b.setAttribute("aria-label", label);
      b.innerHTML = '<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path d="' + path + '" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>';
      var timer, rep;
      b.addEventListener("mousedown", function (e) { e.preventDefault(); step(dir); timer = setTimeout(function () { rep = setInterval(function () { step(dir); }, 70); }, 380); });
      ["mouseup", "mouseleave"].forEach(function (ev) { b.addEventListener(ev, function () { clearTimeout(timer); clearInterval(rep); }); });
      b.addEventListener("click", function (e) { if (e.detail === 0) step(dir); });   // keyboard / assistive tech
      return b;
    }
    var box = document.createElement("span");
    box.className = "num-btns";
    box.appendChild(btn(-1, "Decrease", "M4 8h8"));
    box.appendChild(btn(1, "Increase", "M4 8h8M8 4v8"));
    wrap.appendChild(box);
    function sync() { wrap.classList.toggle("disabled", !!inp.disabled); }
    new MutationObserver(sync).observe(inp, { attributes: true, attributeFilter: ["disabled"] });
    sync();
  }
  function enhanceNumbers(root) {
    if (root.tagName === "INPUT") return enhanceNumber(root);
    if (root.querySelectorAll) Array.prototype.forEach.call(root.querySelectorAll('input[type="number"]'), enhanceNumber);
  }
  new MutationObserver(function (records) {
    records.forEach(function (r) { r.addedNodes.forEach(function (n) { if (n.nodeType === 1) enhanceSelects(n); }); });
  }).observe(document.body, { childList: true, subtree: true });
  enhanceSelects(document.body);
  // clicking a <label for=…> of an upgraded select focuses (and opens) the control
  document.addEventListener("click", function (e) {
    var label = e.target.closest && e.target.closest("label[for]");
    var target = label && document.getElementById(label.htmlFor);
    if (target && target._rs) { e.preventDefault(); target._rs.input.focus(); }
  });

  // ---------- icons (stroke, 24px grid) ----------
  var ICONS = {
    phone: "M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2",
    home: "M3 10.5 12 3l9 7.5M5 9v11h5v-6h4v6h5V9",
    org: "M4 21V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v16M16 9h2a2 2 0 0 1 2 2v10M3 21h18M8 7h4M8 11h4M8 15h4",
    users: "M16 19v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1M9.5 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M21 19v-1a4 4 0 0 0-3-3.9M15.5 3.1a3.5 3.5 0 0 1 0 6.8",
    layers: "M12 3 3 8l9 5 9-5zM3 13l9 5 9-5M3 17.5l9 5 9-5",
    cloud: "M7 18a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 17.9 8.1 4.5 4.5 0 0 1 17 18z",
    db: "M12 3c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
    download: "M12 4v11M7 10l5 5 5-5M5 20h14",
    swap: "M16 3l4 4-4 4M20 7H4M8 21l-4-4 4-4M4 17h16",
    upload: "M12 20V9M7 14l5-5 5 5M5 4h14",
    tag: "M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9zM7.5 7.5h.01",
    gift: "M4 11h16v10H4zM3 7h18v4H3zM12 7v14M12 7S10.5 3 8 3a2 2 0 0 0 0 4M12 7s1.5-4 4-4a2 2 0 0 1 0 4",
    card: "M3 6h18v12H3zM3 10h18M7 15h3",
    list: "M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01",
    mail: "M3 6h18v12H3zM3 7l9 6 9-6",
    arrow: "M9 6l6 6-6 6",
    logout: "M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l5-5-5-5M15 12H4",
    x: "M6 6l12 12M18 6 6 18",
    search: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16M21 21l-4.3-4.3",
    plus: "M12 5v14M5 12h14",
    money: "M12 3v18M17 7H9.5a3 3 0 0 0 0 6h5a3 3 0 0 1 0 6H6",
    check: "M5 12.5l4.5 4.5L19 7.5",
    alert: "M12 9v4M12 17h.01M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0",
    clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M12 7v5l3 2",
    copy: "M9 9h11v11H9zM5 15H4V4h11v1",
    edit: "M4 20h4L18.5 9.5a2.1 2.1 0 0 0-3-3L5 17zM13.5 6.5l3 3",
    spark: "M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M5.6 18.4l2.8-2.8M15.6 8.4l2.8-2.8",
    eye: "M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6",
    eyeOff: "M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24M1 1l22 22"
  };
  function icon(name, size) {
    var s = size || 18;
    return h("span.icon", { "aria-hidden": "true", html: '<svg width="' + s + '" height="' + s + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
      + 'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' + ICONS[name] + '"/></svg>' });
  }

  /** Wrap a password input with an accessible visibility toggle button (show / hide). */
  function withPasswordToggle(input) {
    if (!input || input._pwWrap) return (input && input._pwWrap) || input;
    var show = false;
    var toggle = h("button.pw-toggle", {
      type: "button",
      tabIndex: 0,
      "aria-label": "Show password",
      title: "Show password",
      onmousedown: function (e) { e.preventDefault(); },
      onclick: function (e) {
        e.preventDefault();
        var wasFocused = (document.activeElement === input);
        var pos = null;
        try { pos = [input.selectionStart, input.selectionEnd]; } catch (_) {}
        show = !show;
        input.type = show ? "text" : "password";
        toggle.setAttribute("aria-label", show ? "Hide password" : "Show password");
        toggle.setAttribute("title", show ? "Hide password" : "Show password");
        clear(toggle).appendChild(icon(show ? "eyeOff" : "eye", 16));
        if (wasFocused) {
          input.focus();
          if (pos && pos[0] != null && pos[1] != null) {
            try { input.setSelectionRange(pos[0], pos[1]); } catch (_) {}
          }
        }
      }
    }, icon("eye", 16));

    var wrap = h("div.pw-wrap", input, toggle);
    wrap.input = input;
    input._pwWrap = wrap;
    return wrap;
  }
  document.querySelectorAll("#nav [data-ic]").forEach(function (a) {
    a.insertBefore(icon(a.getAttribute("data-ic")), a.firstChild);
    if (!a.closest(".acct-menu")) a.setAttribute("data-tip", a.querySelector(".lbl").textContent);
  });

  // ---------- sidebar: full, icon rail, drawer on phones (as the owner dashboard) ----------
  var NAV_MINI_KEY = "va_pf_nav_mini";
  var nav = document.getElementById("nav"), navToggle = document.getElementById("nav-toggle");
  var backdrop = document.getElementById("nav-backdrop"), collapseBtn = document.getElementById("nav-collapse");
  var phone = window.matchMedia("(max-width: 760px)");
  function applyMini() {
    var pref = read(NAV_MINI_KEY);
    var mini = !phone.matches && (pref ? pref === "1" : window.innerWidth < 1100);
    document.body.classList.toggle("nav-mini", mini);
    collapseBtn.setAttribute("aria-label", mini ? "Expand menu" : "Collapse menu");
  }
  function setDrawer(open) {
    document.body.classList.toggle("nav-open", open);
    backdrop.hidden = !open;
    navToggle.setAttribute("aria-expanded", String(open));
    if (open) (nav.querySelector('[aria-current="page"]') || nav.querySelector("a")).focus({ preventScroll: true });
  }
  navToggle.addEventListener("click", function () { setDrawer(!document.body.classList.contains("nav-open")); });
  backdrop.addEventListener("click", function () { setDrawer(false); navToggle.focus(); });
  document.getElementById("nav-close").addEventListener("click", function () { setDrawer(false); navToggle.focus(); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && document.body.classList.contains("nav-open")) { setDrawer(false); navToggle.focus(); }
    var t = e.target, typing = t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName);
    if (e.key === "[" && !typing && !e.metaKey && !e.ctrlKey && !e.altKey && !phone.matches && token) {
      store(NAV_MINI_KEY, document.body.classList.contains("nav-mini") ? "0" : "1"); applyMini();
    }
  });
  nav.addEventListener("click", function (e) { if (e.target.closest("a") && phone.matches) setDrawer(false); });
  collapseBtn.addEventListener("click", function () { store(NAV_MINI_KEY, document.body.classList.contains("nav-mini") ? "0" : "1"); applyMini(); });
  function placeTip(e) {
    var el = e.target.closest && e.target.closest("[data-tip]");
    if (el) { var r = el.getBoundingClientRect(); el.style.setProperty("--y", (r.top + r.height / 2) + "px"); }
  }
  nav.addEventListener("mouseover", placeTip);
  nav.addEventListener("focusin", placeTip);
  phone.addEventListener("change", function () { setDrawer(false); applyMini(); });
  window.addEventListener("resize", function () { if (!read(NAV_MINI_KEY)) applyMini(); });
  applyMini();

  var acctBtn = document.getElementById("acct-btn"), acctMenu = document.getElementById("acct-menu");
  function setAcct(open) {
    acctMenu.hidden = !open; acctBtn.setAttribute("aria-expanded", String(open));
    if (open) acctMenu.querySelector("[role=menuitem]").focus();
  }
  acctBtn.addEventListener("click", function (e) { e.stopPropagation(); setAcct(acctMenu.hidden); });
  document.addEventListener("click", function (e) { if (!acctMenu.hidden && !acctMenu.contains(e.target)) setAcct(false); });
  acctMenu.addEventListener("keydown", function (e) { if (e.key === "Escape") { setAcct(false); acctBtn.focus(); } });
  document.getElementById("logout-btn").addEventListener("click", function () { api("POST", "/api/auth/logout").catch(function () {}); logout(); });

  // ---------- shared pieces ----------
  var STATUS = { pending: ["Not live yet", "warn"], trialing: ["Trial", "info"], active: ["Active", "ok"], past_due: ["Past due", "warn"], canceled: ["Cancelled", "bad"], none: ["No plan", "muted"] };
  function statusPill(st) { var s = STATUS[st] || [humanise(st), "muted"]; return h("span.status-pill." + s[1], s[0]); }
  var REF_STATUS = { signed_up: ["Signed up", "info"], converted: ["Converted", "violet"], rewarded: ["Rewarded", "ok"], void: ["Void", "muted"] };
  function refPill(st) { var s = REF_STATUS[st] || [humanise(st), "muted"]; return h("span.status-pill." + s[1], s[0]); }

  function header(title, sub, actions) {
    return h("div.spread", { style: "margin-bottom:14px" },
      h("div", h("h1", title), sub ? h("p.muted", sub) : null), actions ? h("div.row", actions) : null);
  }
  function searchBox(placeholder, oninput, value) {
    var inp = h("input", { type: "search", placeholder: placeholder, "aria-label": placeholder, value: value || "", oninput: function () { oninput(inp.value.trim()); } });
    return h("label.search", icon("search", 16), inp);
  }
  function filterTabs(items, current, onpick) {
    var bar = h("div.ftabs", { role: "tablist" }, items.map(function (it) {
      return h("button", { type: "button", role: "tab", "aria-selected": String(it[0] === current), onclick: function () { onpick(it[0]); } },
        it[1], it[2] != null ? h("span.fcount", String(it[2])) : null);
    }));
    // on phones the row scrolls sideways: keep the selected tab in view
    requestAnimationFrame(function () {
      var on = bar.querySelector('[aria-selected="true"]');
      if (on && bar.scrollWidth > bar.clientWidth) bar.scrollLeft += on.getBoundingClientRect().left - bar.getBoundingClientRect().left - (bar.clientWidth - on.offsetWidth) / 2;
    });
    return bar;
  }
  function emptyState(ic, title, text, action) {
    return h("div.empty-state", h("span.es-ic", icon(ic, 22)), h("b", title), h("p.muted.small", text), action || null);
  }
  function kpi(label, value, ic, foot) {
    return h("div.kpi", h("div.kpi-top", h("span.muted.small", label), h("span.kpi-ic", icon(ic, 15))), h("div.kpi-val", String(value)),
      h("div.kpi-foot", foot ? h("span.muted.small", foot) : null));
  }
  function table(heads, rows, onrow) {
    return h("div.table-wrap", h("table.dt", h("thead", h("tr", heads.map(function (x) { return h("th", x); }))),
      h("tbody", rows.map(function (r) {
        return h("tr", onrow ? { tabindex: "0", onclick: function () { onrow(r.item); }, onkeydown: function (e) { if (e.key === "Enter") onrow(r.item); } } : { style: "cursor:default" },
          r.cells.map(function (c) { return h("td", c); }));
      }))));
  }
  /** Slide-over panel from the right. -> {body, close}. */
  function drawer(title, sub, actions) {
    var prevFocus = document.activeElement;
    var closeBtn = h("button.icon-btn", { type: "button", "aria-label": "Close", onclick: close }, icon("x", 18));
    var body = h("div.dr-body");
    var panel = h("aside.drawer", { role: "dialog", "aria-modal": "true", "aria-label": typeof title === "string" ? title : "Details", tabindex: "-1" },
      h("div.dr-head", h("div.grow", typeof title === "string" ? h("h2", { style: "margin:0" }, title) : title, sub ? h("div.dr-sub.muted.small", sub) : null), actions || null, closeBtn), body);
    var wrap = h("div.dr-wrap", h("div.dr-backdrop", { onclick: close }), panel);
    function onKey(e) { if (e.key === "Escape" && !document.getElementById("dialog").open) close(); }
    var closed = false;
    function close() {
      if (closed) return; closed = true;
      document.removeEventListener("keydown", onKey);
      wrap.classList.remove("open");
      setTimeout(function () { wrap.remove(); }, 200);
      if (prevFocus && prevFocus.focus) prevFocus.focus({ preventScroll: true });
    }
    document.addEventListener("keydown", onKey);
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add("open"); panel.focus(); });
    cleanups.push(close);
    return { body: body, close: close, panel: panel };
  }
  /** Where the business is and works, as their website said. Read only: the owner never sees or confirms it,
   *  and the assistant doesn't use it (it takes each caller's address and the team decides). */
  function locationBox(rows) {
    if (!rows.length) return h("p.muted.small", "Nothing found on their website yet.");
    return [h("p.muted.small", "From their website. Only you see this: the owner isn't asked about it and the assistant doesn't use it."),
      h("dl.dgrid", { style: "margin-top:10px" }, rows.map(function (r) {
        var v = Array.isArray(r.value) ? r.value.join(", ") : r.value === "decline" ? "Say no" : r.value === "take_details" ? "Take their details" : String(r.value);
        return h("div", { style: Array.isArray(r.value) || String(v).length > 40 ? "grid-column:1/-1" : "" }, h("dt", r.label),
          h("dd", v, /^https?:\/\//.test(r.source_url || "") ? h("a.small.muted", { href: r.source_url, target: "_blank", rel: "noopener", style: "margin-left:8px" }, "source") : null));
      }))];
  }
  function section(title, kids) { return h("section.dr-section", h("h3", title), kids); }

  /** Modal dialog. buttons: [[label, "primary"|"danger"|"", fn(close)]]. */
  function dialog(title, content, buttons, headerRight, onClose) {
    var dlg = document.getElementById("dialog"), body = clear(document.getElementById("dialog-body"));
    function close() { if (dlg.open) dlg.close(); }
    if (dlg._onClose) { dlg.removeEventListener("close", dlg._onClose); dlg._onClose = null; }
    if (typeof onClose === "function") {
      dlg._onClose = function () { onClose(); };
      dlg.addEventListener("close", dlg._onClose, { once: true });
    }
    var titleEl = h("h2", { id: "dialog-title", style: "margin:0" }, title);
    body.appendChild(headerRight ? h("div.spread", { style: "margin-bottom:14px;gap:12px" }, titleEl, headerRight) : h("div", { style: "margin-bottom:14px" }, titleEl));
    body.appendChild(h("div.stack", content));
    body.appendChild(h("div.row.end", { style: "margin-top:16px" }, (buttons || [["OK", "primary", close]]).map(function (b) {
      return h("button.btn" + (b[1] ? "." + b[1] : ""), { type: "button", onclick: function (e) { b[2](close, e.currentTarget); } }, b[0]);
    })));
    dlg.showModal ? dlg.showModal() : dlg.setAttribute("open", "");
    return { close: close, body: body, dlg: dlg };
  }
  /** Yes/no question in the shared dialog (static/admin/ask.js). -> Promise<boolean> */
  function confirmBox(title, text, okLabel, danger, iconName) {
    var l = okLabel || "";
    return ask({ title: title, text: text, ok: okLabel || "Continue", tone: danger ? "danger" : "info",
      icon: iconName || (/send|start/i.test(l) ? "send" : /reset/i.test(l) ? "key" : /html/i.test(l) ? "swap" : /archive|switch off/i.test(l) ? "alert" : null) || undefined });
  }
  /** "Apply to new referrals only" vs "Also update pending referrals". -> Promise<scope|null> */
  function askScope(what) {
    return new Promise(function (resolve) {
      var choice = "new_only";
      var opts = h("div.scope-opts", [
        ["new_only", "Apply to new referrals only", "Businesses that sign up from now on get these terms. Existing referrals keep the terms they signed up with."],
        ["include_pending", "Also update pending referrals", "Referrals that haven't been rewarded yet (signed up or converted) switch to these terms too. Rewarded ones never change."]
      ].map(function (o) {
        return h("label.scope-opt", h("input", { type: "radio", name: "scope", value: o[0], checked: o[0] === choice, onchange: function () { choice = o[0]; } }),
          h("span", h("b", o[1]), h("span.muted.small", o[2])));
      }));
      dialog("Who should " + (what || "this change") + " apply to?", opts, [
        ["Cancel", "", function (c) { c(); resolve(null); }],
        ["Save", "primary", function (c) { c(); resolve(choice); }]]);
    });
  }
  /** How a new person gets into an account the admin creates. -> {el, value()} */
  function accessPicker(who) {
    var mode = "set", pw = input("text", "", { autocomplete: "off", spellcheck: false, placeholder: "At least 10 characters" });
    var gen = h("button.btn.sm", { type: "button", onclick: function () {
      var a = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789", out = "", r = new Uint32Array(14);
      crypto.getRandomValues(r); for (var i = 0; i < 14; i++) out += a[r[i] % a.length];
      pw.value = out.slice(0, 5) + "-" + out.slice(5, 10) + "-" + out.slice(10);
    } }, "Suggest one");
    var change = true, sw = switchEl("Ask them to choose their own password the first time they sign in", true, function (e) { change = e.target.checked; });
    var setBox = h("div.stack", h("div.field", h("label", null, "Password for " + who), h("div.row", pw, gen)), sw);
    var help = h("p.small.muted");
    var texts = { set: "You choose the password and hand it over with their email. No email is sent and no sign-in code is asked for.",
      temp: "A random one-time password is shown to you once. They choose their own when they first sign in. No email is sent.",
      email: "They get an email with a link to choose their own password (works for 7 days). No sign-in code is asked for." };
    function draw() { setBox.hidden = mode !== "set"; help.textContent = texts[mode]; }
    var seg = h("div.seg", { role: "group", "aria-label": "How they get in" }, [["set", "I'll set the password"], ["temp", "One-time password"], ["email", "Email them a link"]].map(function (o) {
      return h("button", { type: "button", "aria-pressed": String(o[0] === mode), "data-v": o[0], onclick: function () {
        mode = o[0]; seg.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.v === mode)); }); draw();
      } }, o[1]);
    }));
    draw();
    return { el: h("div.stack", h("div.field", h("label", null, "How they get in", h("span.help", "Only for a new account. Someone who already has one keeps their own password.")), seg), help, setBox),
      value: function () { return { access: mode, password: mode === "set" ? pw.value : null, require_change: change }; } };
  }
  /** After creating an account: show what to hand over. */
  function showAccess(info, password) {
    if (!info) return;
    if (info.existing) return toast(info.email + " already had an account: they sign in with their own password");
    if (info.access === "email") return toast("Done. " + info.email + " has been emailed a link to set their password");
    if (info.access === "set") {
      return dialog("Hand over these sign-in details", [h("p", "Send these to " + info.email + " securely (not in the same message as anything else sensitive)."),
        h("dl.dgrid", h("div", h("dt", "Sign in at"), h("dd.mono", location.origin + "/login")), h("div", h("dt", "Email"), h("dd.mono", info.email)),
          h("div", h("dt", "Password"), h("dd.mono", password))),
        h("p.small.muted", info.require_change ? "They'll be asked to choose their own password when they first sign in." : "They can keep this password. They can change it any time in Security."),
        h("div.row", copyBtn(function () { return "Sign in at: " + location.origin + "/login\nEmail: " + info.email + "\nPassword: " + password; }, "Copy all"))]);
    }
    showTempPassword(info.email, info.temp_password);
  }
  function showTempPassword(email, temp) {
    if (!temp) return toast(email + " already has an account; they'll see it when they log in");
    dialog("Share this one-time password", [h("p", "Send these to " + email + ". They'll choose their own password when they log in at /admin/."),
      h("div.token.mono", temp), h("div.row", copyBtn(function () { return "Email: " + email + "\nOne-time password: " + temp; }, "Copy both"))]);
  }

  // ---------- routing ----------
  var routes = { overview: viewOverview, orgs: viewOrgs, users: viewUsers, plans: viewPlans, coupons: viewCoupons,
    referrals: viewReferrals, billing: viewBilling, audit: viewAudit, system: viewSystem, questions: viewQuestions, identity: viewIdentity, facts: function (parts) { viewIdentity(parts, "facts"); }, email: viewEmail, careers: viewCareers, "voice-engine": viewVoiceEngine, phone: viewPhoneCalls, storage: viewStorage, backups: function (parts) { viewStorage(parts, "backups"); },  "voice-calls": viewVoiceCalls, categories: viewCategories, "lead-cleanup": function (parts) { viewIdentity(parts, "lead-cleanup"); } };

  function route() {
    cleanups.splice(0).forEach(function (f) { try { f(); } catch (e) { /* ignore */ } });
    var parts = location.hash.replace(/^#\/?/, "").split("/");
    var name = parts[0] || "overview";
    if (name === "recording") name = "phone";      // call recording is on the Phone calls page; old links still land there
    // business facts and lead clean-up are tabs of Assistant, backups a tab of Storage
    var navName = name === "facts" || name === "lead-cleanup" ? "identity" : name === "backups" ? "storage" : name;
    var signedIn = !!(token && me);
    document.getElementById("top").hidden = !signedIn;
    document.getElementById("nav").hidden = !signedIn;
    document.body.classList.toggle("pf-out", !signedIn);
    clear(main);
    if (!signedIn) return token ? (twoFactor ? viewTwoFactor() : null) : viewLogin();
    if (me.must_change_password) return viewChangePassword();
    document.querySelectorAll("#nav .side-scroll a").forEach(function (a) {
      if (a.getAttribute("href") === "#/" + navName) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    (routes[name] || viewOverview)(parts.slice(1));
    main.focus({ preventScroll: true });
  }
  window.addEventListener("hashchange", route);

  function setMe(u) {
    me = u;
    document.getElementById("acct-name").textContent = u.name || u.email;
    document.getElementById("acct-menu-name").textContent = u.name || "Platform admin";
    document.getElementById("acct-menu-email").textContent = u.email;
    document.getElementById("acct-av").textContent = (u.name || u.email).charAt(0).toUpperCase();
  }
  function boot() {
    if (!token) return route();
    api("GET", "/api/platform/me").then(function (u) {
      setMe(u);
      // the Voice engine screen only configures voice cloning, which is switched off for now
      var ve = document.querySelector('#nav a[href="#/voice-engine"]'); if (ve) ve.hidden = !u.voice_clone_enabled;
      route(); loadProvider();
    })
      .catch(function (e) {
        if (e.status === 403 && /^two_factor_(required|setup)$/.test(e.message)) {
          twoFactor = e.message === "two_factor_setup" ? "setup" : "required"; me = null; return route();
        }
        if (e.status === 403) { toast("This account isn't a platform admin", true); }
        logout();
      });
  }
  function logout() {
    if (typeof stopAdminInbox === "function") stopAdminInbox();
    if (token) api("POST", "/api/auth/logout").catch(function () {});
    token = null; me = null; twoFactor = null; store(TOKEN_KEY, null); route();
  }
  function loadProvider() {
    if (typeof startAdminInbox === "function") startAdminInbox();
    loadAppsCount();
    api("GET", "/api/platform/checklist").then(function (c) {
      var el = document.getElementById("sys-count"); if (el) el.textContent = c.problems ? String(c.problems) : "";
    }).catch(function () {});
    api("GET", "/api/platform/billing/provider").then(function (s) {
      var pill = document.getElementById("provider-pill");
      var on = s.providers[s.active] || {};
      pill.textContent = s.active === "manual" ? "Payments: test mode" : "Payments: " + humanise(s.active) + (on.configured ? "" : " (not set up)");
      pill.className = "kb " + (s.active !== "manual" && on.configured ? "live" : "draft");
    }).catch(function () {});
  }

  // ---------- two-step login (app/twofa.py): every platform admin session needs a code from an authenticator app ----------
  function viewTwoFactor() {
    var msg = h("div.alert.bad", { role: "alert", hidden: true });
    function show(err) { msg.textContent = err.message || String(err); msg.hidden = false; }
    function done() { twoFactor = null; toast("Verified"); boot(); }
    function codeInput(id, label) {
      return input("text", "", { id: id, inputmode: "numeric", autocomplete: "one-time-code", pattern: "[0-9 ]*", maxlength: 8, required: true, "aria-label": label, placeholder: "123456" });
    }
    var out = h("a.link-btn", { href: "#", onclick: function (e) { e.preventDefault(); logout(); } }, "Log out");
    var form;
    if (twoFactor === "required") {
      var code = codeInput("tf-code", "Code");
      var btn = h("button.btn.primary.block", { type: "submit" }, "Verify", icon("arrow", 16));
      form = h("form.stack.pf-login", { onsubmit: function (e) {
        e.preventDefault(); msg.hidden = true;
        busyBtn(btn, api("POST", "/api/auth/2fa/verify", { code: code.value }).then(done).catch(show));
      } },
        h("div.pf-login-head", logoMark(), h("b", "Reyoz")), h("p.pf-kicker", "Two-step login"),
        h("h1", "Enter your code."), h("p.pf-sub", "Open your authenticator app and type the 6-digit code for Reyoz."),
        msg, field("Code from the app", code), btn, h("p.pf-foot", "Lost your phone? See the runbook (deploy/aws/README.md). ", out));
      setTimeout(function () { code.focus(); }, 30);
    } else {
      var start = h("button.btn.primary.block", { type: "button" }, "Email me a setup code", icon("arrow", 16));
      var step2 = h("div.stack", { hidden: true });
      form = h("form.stack.pf-login", { onsubmit: function (e) { e.preventDefault(); } },
        h("div.pf-login-head", logoMark(), h("b", "Reyoz")), h("p.pf-kicker", "Two-step login"),
        h("h1", "Protect the platform."),
        h("p.pf-sub", "The platform admin needs a code from an authenticator app (Google Authenticator, 1Password, Authy, Microsoft Authenticator) as well as your password. Setting it up takes a minute; we'll email you a code first, to check it's really you."),
        msg, start, step2, h("p.pf-foot", out));
      start.addEventListener("click", function () {
        msg.hidden = true;
        busyBtn(start, api("POST", "/api/auth/2fa/setup").then(function (r) {
          start.hidden = true;
          var key = r.secret.replace(/(.{4})/g, "$1 ").trim();
          var mail = codeInput("tf-mail", "Code from the email"), app = codeInput("tf-app", "Code from the app");
          var finish = h("button.btn.primary.block", { type: "button" }, "Turn on two-step login", icon("check", 16));
          finish.addEventListener("click", function () {
            msg.hidden = true;
            busyBtn(finish, api("POST", "/api/auth/2fa/setup/finish", { email_code: mail.value, code: app.value }).then(done).catch(show));
          });
          var qr = window.ReyozQR ? window.ReyozQR.svg(r.uri, 200) : null;   // drawn here (static/platform/qr.js): the key stays in the page
          if (qr) qr.setAttribute("aria-label", "QR code for your authenticator app");
          var first = qr
            ? h("li", "Open your authenticator app (Google Authenticator, 1Password, Authy, Microsoft Authenticator), tap + and scan this code:",
                h("div.pf-qr", qr),
                h("span.muted", "Can't scan it? Choose “Enter a setup key”, name it Reyoz and type this key:"), h("div.pf-key.mono", key),
                h("a.small", { href: r.uri }, "On a phone? Open it in the app instead"))
            : h("li", "In your authenticator app, add an account (“Enter a setup key”), name it Reyoz and type this key:", h("div.pf-key.mono", key),
                h("a.small", { href: r.uri }, "Or open it in the app on this device"));
          clear(step2).append(
            h("ol.small.pf-steps",
              first,
              h("li", "We've emailed a 6-digit code to " + r.email + ". Asked more than once? The newest email counts; the key stays the same."),
              h("li", "Type both codes below.")),
            field("Code from the email", mail), field("Code from the app", app), finish);
          step2.hidden = false; setTimeout(function () { mail.focus(); }, 30);
        }).catch(show));
      });
    }
    main.appendChild(h("div.pf-login-wrap", h("div.pf-glow", { "aria-hidden": "true" }), form));
  }
  function busyBtn(btn, p) { btn.disabled = true; return p.then(function (v) { btn.disabled = false; return v; }, function (e) { btn.disabled = false; throw e; }); }

  // ---------- login ----------
  function viewLogin() {
    var email = input("email", "", { autocomplete: "username", required: true, id: "l-email" });
    var pw = input("password", "", { autocomplete: "current-password", required: true, id: "l-pw" });
    var msg = h("div.alert.bad", { role: "alert", hidden: true });
    var btn = h("button.btn.primary.block", { type: "submit" }, "Log in", icon("arrow", 16));
    var form = h("form.stack.pf-login", { onsubmit: function (e) {
      e.preventDefault(); msg.hidden = true;
      btn.disabled = true;
      api("POST", "/api/auth/login", { email: email.value, password: pw.value }).then(function (r) {
        if (!r.user.platform_admin) {
          token = r.token; api("POST", "/api/auth/logout").catch(function () {}); token = null;
          throw new Error("This account isn't a platform admin. Business owners log in at /login.");
        }
        token = r.token; store(TOKEN_KEY, token);
        if (!location.hash || location.hash === "#/") history.replaceState(null, "", "#/overview");
        boot();
      }).catch(function (err) { msg.textContent = err.message; msg.hidden = false; }).then(function () { btn.disabled = false; });
    } },
      h("div.pf-login-head", logoMark(), h("b", "Reyoz")),
      h("p.pf-kicker", "Platform admin"),
      h("h1", "Welcome back."),
      h("p.pf-sub", "Sign in to run the platform: businesses, plans, billing and the assistant's identity."),
      msg, field("Email", email), field("Password", withPasswordToggle(pw)), btn,
      h("p.pf-foot", "Looking for your business account? ", h("a", { href: "/login" }, "Log in to your dashboard")));
    main.appendChild(h("div.pf-login-wrap", h("div.pf-glow", { "aria-hidden": "true" }), form));
    email.focus();
  }
  function viewChangePassword() {
    var pw = input("password", "", { autocomplete: "new-password", id: "c-pw", minlength: 10 });
    var pw2 = input("password", "", { autocomplete: "new-password", id: "c-pw2" });
    var btn = h("button.btn.primary", { type: "submit" }, "Save password");
    document.getElementById("top").hidden = true; document.getElementById("nav").hidden = true;
    document.body.classList.add("pf-out");
    main.appendChild(h("div.pf-login-wrap", h("form.card.stack.pf-login", { onsubmit: function (e) {
      e.preventDefault();
      if (pw.value !== pw2.value) return toast("The two passwords don't match", true);
      busy(btn, api("POST", "/api/auth/password", { current: "", new: pw.value }).then(function () {
        me.must_change_password = false; toast("Password saved"); route();
      }));
    } }, h("h1", me.password_reason === "leaked" ? "Time for a new password" : "Choose your password"),
      h("p.muted", me.password_reason === "leaked"
        ? "Your password has appeared in a data breach on another website. Choose a new one to continue (at least 10 characters, not one that has leaked online)."
        : "You logged in with a one-time password. Choose your own to continue (at least 10 characters)."),
      field("New password", withPasswordToggle(pw)), field("New password again", withPasswordToggle(pw2)), h("div.row.end", btn))));
    pw.focus();
  }

  // ---------- overview ----------
  var ATTN = {   // kind -> [group label, icon]
    past_due: ["Payment failed", "alert"], trial_ending: ["Trial ending", "clock"], no_card: ["Hasn't paid yet", "card"],
    crawl_failed: ["Website couldn't be read", "alert"], not_published: ["Stuck in setup", "clock"],
    not_installed: ["Not on their website yet", "spark"], gone_quiet: ["Gone quiet", "alert"],
    unanswered: ["Questions waiting", "list"], near_limit: ["Near their plan limit", "money"], unverified: ["Email not confirmed", "users"]
  };

  function viewOverview() {
    var box = h("div", skPage());
    var hr = new Date().getHours(), hello = hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening";
    var who = me && (me.name || (me.email || "").split("@")[0]);
    main.appendChild(h("div.ovp", h("div.ov-hero",
      h("div", h("h1", hello + (who ? ", " + who.charAt(0).toUpperCase() + who.slice(1) : "")),
        h("p.muted", new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" }) + " · the last 30 days across every business"))), box));
    Promise.all([api("GET", "/api/platform/overview"), api("GET", "/api/platform/insights")]).then(function (res) {
      var d = res[0], x = res[1], r = x.revenue, cmp = x.compare;
      clear(box);
      var cur = function (m) { var k = Object.keys(m || {}); return k.length ? k.map(function (cc) { return money(m[cc], cc); }).join(" + ") : money(0); };
      if (x.system.problems) {
        var must = x.system.blocking.length, rec = x.system.problems - must;
        box.appendChild(h("a.sys-alert" + (must ? ".bad" : ""), { href: "#/system" }, icon("alert", 16),
          h("span", must ? h("b", must + " must be fixed") : null, must && rec ? " and " : "", rec ? rec + " recommended" : "",
            " before real customers use this server."),
          h("span.sys-go", "Open checklist →")));
      }
      var convSeries = x.activity.map(function (a) { return a.conversations; }), leadSeries = x.activity.map(function (a) { return a.leads; });
      box.appendChild(h("div.ov-kpis", [
        stat("Monthly revenue", cur(r.mrr_cents), null, cur(r.arr_cents) + " a year", "money", "t1"),
        stat("Paying", String(r.paying), cmp.new_paying ? h("span.dchip.up", "+" + cmp.new_paying + " this month") : null,
          r.paying ? cur(r.arpa_cents) + " each" : "nobody yet", "check", "t2"),
        stat("On trial", String(d.counts.trialing || 0), null, "free trials running", "clock", "t3"),
        stat("Sign-ups", String(cmp.signups[0]), delta(cmp.signups[0], cmp.signups[1]), "vs last month", "org", "t4",
          x.signups_weekly.map(function (w) { return w.signups; })),
        stat("Conversations", cmp.conversations[0].toLocaleString(), delta(cmp.conversations[0], cmp.conversations[1]), "vs last month", "spark", "t5", convSeries),
        stat("Leads", cmp.leads[0].toLocaleString(), delta(cmp.leads[0], cmp.leads[1]), "vs last month", "users", "t6", leadSeries)
      ]));
      var charts = h("div.ov-charts",
        h("section.card.chart-card", h("div.spread", h("div", h("h2.ch", "Conversations"), h("p.muted.small.ch-sub", "Per day, all businesses")),
          h("div.ch-big", h("b", cmp.conversations[0].toLocaleString()), delta(cmp.conversations[0], cmp.conversations[1]))), dayArea(x.activity)),
        h("section.card.chart-card", h("div.spread", h("div", h("h2.ch", "Sign-ups"), h("p.muted.small.ch-sub", "Per week, last 8 weeks")),
          h("div.ch-big", h("b", String(cmp.signups[0])), delta(cmp.signups[0], cmp.signups[1]))), weekArea(x.signups_weekly)));
      box.appendChild(h("div.ov-main", h("div.ov-left", customersCard(x.customers), charts), h("div.ov-side", todoCard(x), funnelCard(x.funnel))));
    }).catch(fail);
  }

  /** To do: one line per kind of problem; open it to see who. */
  function todoCard(x) {
    var card = h("section.card.todo", h("div.spread", h("h2.ch", "To do"), x.attention_total ? h("span.small.muted", x.attention_total + " in all") : null));
    if (!x.attention.length) { card.appendChild(h("p.attn-ok", icon("check", 16), "Nothing needs you right now.")); return card; }
    var groups = {};
    x.attention.forEach(function (a) { (groups[a.kind] = groups[a.kind] || []).push(a); });
    Object.keys(groups).forEach(function (kind) {
      var items = groups[kind], meta = ATTN[kind] || [humanise(kind), "alert"], sev = items[0].severity;
      card.appendChild(h("details.todo-g." + sev, { open: sev === "critical" },
        h("summary", h("span.tdot"), h("span.grow", meta[0]), h("b", String(items.length))),
        h("ul", items.map(function (a) {
          return h("li", h("a", { href: "#/orgs/" + a.org_id }, a.org), h("div.small.muted.clamp2", a.text),
            h("div.todo-acts",
              h("button.link-btn", { type: "button", onclick: function (e) { viewAs(e.currentTarget, a.org_id, null); } }, "View as"),
              a.owner ? h("a.link-btn", { href: "mailto:" + a.owner + "?subject=" + encodeURIComponent("Your Reyoz assistant") }, "Email owner") : null));
        }))));
    });
    return card;
  }

  /** System checklist: what's left before this server is ready for real customers. */
  function viewSystem() {
    var box = h("div", skForm(3));
    main.appendChild(h("div", header("System checklist", "Everything the server needs before real businesses use it. Fix these in .env and restart."), box));
    api("GET", "/api/platform/checklist").then(function (c) {
      clear(box);
      var done = c.checks.length - c.problems;
      box.appendChild(h("section.card.sys-sum", h("div.spread",
        h("div", h("h2.ch", c.problems ? done + " of " + c.checks.length + " done" : "All set"),
          h("p.muted.small", { style: "margin:2px 0 0" }, c.blocking ? c.blocking + " must be fixed; the rest are recommended." : c.problems ? "Only recommendations left." : "Nothing left to do.")),
        h("div.sys-bar", h("i", { style: "width:" + Math.round(done / c.checks.length * 100) + "%" })))));
      var groups = [];
      c.checks.forEach(function (k) { var g = groups.filter(function (x) { return x[0] === k.group; })[0]; if (!g) groups.push(g = [k.group, []]); g[1].push(k); });
      groups.forEach(function (g) {
        box.appendChild(h("section.card.sys-group", h("h2.ch", g[0]), h("ul.sys-list", g[1].map(function (k) {
          return h("li." + k.status,
            h("span.sys-ic", { "aria-label": k.status === "ok" ? "Done" : k.status === "bad" ? "Must fix" : "Recommended" }, icon(k.status === "ok" ? "check" : "alert", 14)),
            h("div.grow", h("b", k.title), h("div.small.muted", k.detail), k.fix ? h("div.small.sys-fix", "How to fix: ", k.fix) : null),
            k.status === "ok" ? null : h("span.small.sys-tag", k.status === "bad" ? "Must fix" : "Recommended"));
        }))));
      });
    }).catch(fail);
  }

  function stat(label, value, chip, foot, ic, tone, series) {
    return h("div.stat." + tone,
      h("div.stat-top", h("span.stat-ic", icon(ic, 16)), h("span.stat-lbl", label)),
      h("div.stat-val", value),
      h("div.stat-foot", chip, h("span.muted.small", foot)),
      series && series.some(function (v) { return v; }) ? h("div.stat-spark", { html: miniArea(series) }) : null);
  }
  var gradN = 0;
  /** Smooth path through points (monotone-ish cubic) for area charts. */
  function smooth(pts) {
    if (pts.length < 2) return "M" + pts[0][0] + "," + pts[0][1];
    var d = "M" + pts[0][0] + "," + pts[0][1];
    for (var i = 0; i < pts.length - 1; i++) {
      var p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)];
      var c1x = p1[0] + (p2[0] - p0[0]) / 6, c1y = p1[1] + (p2[1] - p0[1]) / 6, c2x = p2[0] - (p3[0] - p1[0]) / 6, c2y = p2[1] - (p3[1] - p1[1]) / 6;
      var lo = Math.min(p1[1], p2[1]), hi = Math.max(p1[1], p2[1]);   // no overshoot between two points
      c1y = Math.min(hi, Math.max(lo, c1y)); c2y = Math.min(hi, Math.max(lo, c2y));
      d += "C" + c1x.toFixed(1) + "," + c1y.toFixed(1) + " " + c2x.toFixed(1) + "," + c2y.toFixed(1) + " " + p2[0].toFixed(1) + "," + p2[1].toFixed(1);
    }
    return d;
  }
  function miniArea(vals) {
    var W = 120, H = 34, max = Math.max(1, Math.max.apply(null, vals)), id = "mg" + (++gradN);
    var pts = vals.map(function (v, i) { return [i / (vals.length - 1) * W, H - 2 - v / max * (H - 6)]; });
    var line = smooth(pts);
    return '<svg viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1">'
      + '<stop offset="0" stop-color="currentColor" stop-opacity=".28"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>'
      + '<path d="' + line + 'L' + W + ',' + H + 'L0,' + H + 'Z" fill="url(#' + id + ')"/><path d="' + line + '" fill="none" stroke="currentColor" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg>';
  }
  /** Area chart with a hover crosshair, dot and tooltip. series: [{value, label, tip, aria}] */
  function area(series, opts) {
    opts = opts || {};
    var W = opts.w || 600, H = opts.h || 200, padL = 30, padB = 22, padT = 10, id = "ag" + (++gradN);
    var max = Math.max(1, Math.max.apply(null, series.map(function (s) { return s.value; })));
    var step = max <= 4 ? 1 : Math.ceil(max / 4), top = step * Math.ceil(max / step), n = series.length;
    var X = function (i) { return padL + (n === 1 ? (W - padL) / 2 : i / (n - 1) * (W - padL - 6)); };
    var Y = function (v) { return padT + (H - padT - padB) * (1 - v / top); };
    var pts = series.map(function (s, i) { return [X(i), Y(s.value)]; }), line = smooth(pts);
    var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" class="chart-svg area" aria-hidden="true"><defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1">'
      + '<stop offset="0" stop-color="var(--viz)" stop-opacity=".30"/><stop offset="1" stop-color="var(--viz)" stop-opacity="0"/></linearGradient></defs>';
    for (var g = 0; g <= top; g += step) svg += '<line x1="' + padL + '" x2="' + W + '" y1="' + Y(g) + '" y2="' + Y(g) + '" class="grid"/>'
      + '<text x="' + (padL - 8) + '" y="' + (Y(g) + 4) + '" class="axis" text-anchor="end">' + g + '</text>';
    series.forEach(function (s, i) { if (s.label) svg += '<text x="' + X(i) + '" y="' + (H - 5) + '" class="axis" text-anchor="middle">' + s.label + '</text>'; });
    svg += '<path d="' + line + 'L' + X(n - 1) + ',' + (H - padB) + 'L' + X(0) + ',' + (H - padB) + 'Z" fill="url(#' + id + ')"/>'
      + '<path d="' + line + '" class="aline"/><line class="xhair" x1="0" x2="0" y1="' + padT + '" y2="' + (H - padB) + '" visibility="hidden"/>'
      + '<circle class="adot" r="4.5" cx="0" cy="0" visibility="hidden"/></svg>';
    var tip = h("div.tip", { hidden: true }), hit = h("div.chart-hit"), wrap = h("div.chart", { html: svg }, hit, tip);
    series.forEach(function (s, i) {
      var left = i === 0 ? 0 : (X(i) + X(i - 1)) / 2, right = i === n - 1 ? W : (X(i) + X(i + 1)) / 2;
      hit.appendChild(h("span", { style: "left:" + (left / W * 100) + "%;width:" + ((right - left) / W * 100) + "%", tabindex: "0", "aria-label": s.aria,
        onmouseenter: show, onfocus: show, onmouseleave: hide, onblur: hide }));
      function show() {
        var el = wrap.querySelector("svg"), xh = el.querySelector(".xhair"), dot = el.querySelector(".adot");
        xh.setAttribute("x1", X(i)); xh.setAttribute("x2", X(i)); xh.setAttribute("visibility", "visible");
        dot.setAttribute("cx", X(i)); dot.setAttribute("cy", Y(s.value)); dot.setAttribute("visibility", "visible");
        clear(tip).appendChild(s.tip); tip.hidden = false; tip.style.left = Math.min(85, Math.max(15, X(i) / W * 100)) + "%";
      }
      function hide() {
        var el = wrap.querySelector("svg"); el.querySelector(".xhair").setAttribute("visibility", "hidden");
        el.querySelector(".adot").setAttribute("visibility", "hidden"); tip.hidden = true;
      }
    });
    return wrap;
  }
  function dayArea(days) {
    return area(days.map(function (d, i) {
      var dt = new Date(d.day + "T00:00:00"), lbl = dt.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
      return { value: d.conversations, label: (i % 10 === 0 && i < days.length - 6) || i === days.length - 1 ? dt.toLocaleDateString(undefined, { day: "numeric", month: "short" }) : "",
        aria: lbl + ": " + d.conversations + " conversations, " + d.leads + " leads",
        tip: h("div", h("b", lbl), h("div", d.conversations + " conversation" + (d.conversations === 1 ? "" : "s")),
          h("div.muted", d.leads + " lead" + (d.leads === 1 ? "" : "s") + " · " + d.calls + " call" + (d.calls === 1 ? "" : "s"))) };
    }), { w: 380, h: 190 });
  }
  function weekArea(weeks) {
    return area(weeks.map(function (w) {
      var dt = new Date(w.week + "T00:00:00"), lbl = dt.toLocaleDateString(undefined, { day: "numeric", month: "short" });
      return { value: w.signups, label: lbl, aria: "Week of " + lbl + ": " + w.signups + " sign-ups",
        tip: h("div", h("b", "Week of " + lbl), h("div", w.signups + " sign-up" + (w.signups === 1 ? "" : "s"))) };
    }).map(function (x, i, all) { if (i % 2 && i !== all.length - 1) x.label = ""; return x; }), { w: 380, h: 190 });
  }
  function delta(now, prev) {
    if (!prev) return now ? h("span.dchip.up", "new") : h("span.dchip", "–");
    var p = Math.round((now - prev) / prev * 100);
    return h("span.dchip." + (p > 0 ? "up" : p < 0 ? "down" : ""), (p > 0 ? "▲ " : p < 0 ? "▼ " : "") + Math.abs(p) + "%");
  }
  function deltaMoney(now, prev) {
    var sum = function (m) { return Object.keys(m || {}).reduce(function (a, k) { return a + m[k]; }, 0); };
    return delta(sum(now), sum(prev));
  }

  /** Every business with a verdict, setup progress, a 14-day sparkline and its numbers; worst first. */
  function customersCard(list) {
    var filter = "help", body = h("div");
    var groups = { help: function (c) { return c.health.rank <= 4; }, healthy: function (c) { return c.health.tone === "ok"; },
      fresh: function (c) { return c.health.label === "New"; }, all: function () { return true; } };
    var count = function (k) { return list.filter(groups[k]).length; };
    var tabs = h("div");
    function draw() {
      clear(tabs).appendChild(filterTabs([["help", "Need help", count("help")], ["healthy", "Healthy", count("healthy")],
        ["fresh", "New", count("fresh")], ["all", "All", list.length]], filter, function (k) { filter = k; draw(); }));
      var rows = list.filter(groups[filter]);
      clear(body);
      if (!rows.length) return body.appendChild(emptyState("check", filter === "help" ? "Nobody needs help right now" : "Nothing here", ""));
      body.appendChild(table(["Business", "Health", "Setup", "Last 14 days", "Conv.", "Leads"], rows.map(function (c) {
        var steps = [["email", "Email confirmed"], ["website", "Website read"], ["published", "Published"], ["used", "Used by a customer"], ["paying", "Paying"]];
        var done = steps.filter(function (s) { return c.steps[s[0]]; }).length;
        return { item: c, cells: [
          h("div.cust", h("span.cav.h" + (hashN(c.org) % 6), (c.org || "?").charAt(0).toUpperCase()),
            h("div", h("b", c.org), h("div.small.muted", (c.plan ? c.plan + " · " : "") + humanise(c.status === "none" ? "no plan" : c.status)))),
          h("div.hcell", h("span.hpill." + c.health.tone, h("i"), c.health.label), h("div.small.muted.hreason", c.health.reason)),
          h("div.steps", { title: steps.map(function (s) { return (c.steps[s[0]] ? "✓ " : "✗ ") + s[1]; }).join("\n"),
            "aria-label": done + " of 5 setup steps done" }, steps.map(function (s) { return h("i" + (c.steps[s[0]] ? ".on" : "")); }),
            null),
          spark(c.spark),
          h("div", h("b", String(c.conversations)), c.conversations_prev ? h("div.small", delta(c.conversations, c.conversations_prev)) : null),
          String(c.leads)] };
      }), function (c) { location.hash = "#/orgs/" + c.org_id; }));
    }
    draw();
    return h("section.card.table-card.health-card", h("div.card-head.pf-pad", h("h2.ch", "Customer health"), tabs), body);
  }

  function hashN(s) { var n = 0; for (var i = 0; i < (s || "").length; i++) n = (n * 31 + s.charCodeAt(i)) >>> 0; return n; }
  function spark(vals) {
    var max = Math.max(1, Math.max.apply(null, vals)), W = 84, H = 24, bw = W / vals.length;
    var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" class="spark" aria-hidden="true">';
    vals.forEach(function (v, i) {
      var hh = v ? Math.max(2, v / max * (H - 2)) : 1;
      svg += '<rect x="' + (i * bw + 0.5) + '" y="' + (H - hh) + '" width="' + (bw - 1.5) + '" height="' + hh + '" rx="1" class="' + (v ? "on" : "off") + '"/>';
    });
    var total = vals.reduce(function (a, b) { return a + b; }, 0);
    return h("span", { title: total + " conversations in the last 14 days", html: svg + "</svg>" });
  }

  function funnelCard(f) {
    var steps = [["signed_up", "Signed up"], ["email_confirmed", "Confirmed email"], ["website_read", "Website read"],
      ["published", "Published"], ["live_on_site", "Used by a customer"], ["paying", "Paying"]];
    var top = f.signed_up || 0, worst = -1, worstLost = 0;
    steps.forEach(function (s, i) { if (i) { var lost = (f[steps[i - 1][0]] || 0) - (f[s[0]] || 0); if (lost > worstLost) { worstLost = lost; worst = i; } } });
    return h("section.card", h("h2", { style: "margin:0" }, "Sign-up funnel"),
      h("p.muted.small", { style: "margin:2px 0 14px" }, "Businesses that signed up in the last 30 days, and how far they got."),
      top ? h("ol.funnel", steps.map(function (s, i) {
        var n = f[s[0]] || 0, pct = Math.round(n / top * 100), prev = i ? f[steps[i - 1][0]] || 0 : n;
        var step = i && prev ? Math.round(n / prev * 100) : null;
        return h("li" + (i === worst ? ".worst" : ""),
          h("div.spread", h("span", s[1]), h("span", h("b", String(n)), h("span.small.muted", " · " + pct + "%"))),
          h("div.fbar", h("i", { style: "width:" + Math.max(pct, n ? 2 : 0) + "%" })),
          i ? h("div.small.fdrop", i === worst ? [icon("alert", 12), " Biggest drop: " + (prev - n) + " of " + prev + " stopped here"]
            : step !== null && prev > n ? (prev - n) + " stopped here (" + step + "% went on)" : prev ? "Everyone went on" : "") : null);
      })) : emptyState("org", "No sign-ups in 30 days", "The funnel fills in as businesses sign up."));
  }

  /** Small single-series bar chart with a hover/focus tooltip. series: [{label, value, tip}] */
  function bars(series, opts) {
    opts = opts || {};
    var W = opts.w || 600, H = opts.h || 170, padL = 26, padB = 20, padT = 8;
    var max = Math.max(1, Math.max.apply(null, series.map(function (s) { return s.value; })));
    var step = max <= 4 ? 1 : Math.ceil(max / 4), top = step * Math.ceil(max / step);
    var n = series.length, slot = (W - padL) / n, bw = Math.max(4, Math.min(opts.maxBar || 22, slot - 3));
    var y = function (v) { return padT + (H - padT - padB) * (1 - v / top); };
    var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" class="chart-svg" aria-hidden="true">';
    for (var g = 0; g <= top; g += step) svg += '<line x1="' + padL + '" x2="' + W + '" y1="' + y(g) + '" y2="' + y(g) + '" class="grid"/>'
      + '<text x="' + (padL - 6) + '" y="' + (y(g) + 4) + '" class="axis" text-anchor="end">' + g + '</text>';
    series.forEach(function (s, i) {
      var x0 = padL + i * slot + (slot - bw) / 2, yy = y(s.value), hgt = H - padB - yy;
      if (s.value > 0) {
        var rr = Math.min(4, bw / 2, hgt);
        svg += '<path class="bar" d="M' + x0 + ',' + (H - padB) + 'V' + (yy + rr) + 'Q' + x0 + ',' + yy + ' ' + (x0 + rr) + ',' + yy
          + 'H' + (x0 + bw - rr) + 'Q' + (x0 + bw) + ',' + yy + ' ' + (x0 + bw) + ',' + (yy + rr) + 'V' + (H - padB) + 'Z"/>';
      }
      if (s.label) svg += '<text x="' + (x0 + bw / 2) + '" y="' + (H - 5) + '" class="axis" text-anchor="middle">' + s.label + '</text>';
    });
    svg += '<line x1="' + padL + '" x2="' + W + '" y1="' + (H - padB) + '" y2="' + (H - padB) + '" class="base"/></svg>';
    var tip = h("div.tip", { hidden: true }), hit = h("div.chart-hit"), wrap = h("div.chart", { html: svg }, hit, tip);
    series.forEach(function (s, i) {
      hit.appendChild(h("span", { style: "left:" + ((padL + i * slot) / W * 100) + "%;width:" + (slot / W * 100) + "%", tabindex: "0",
        "aria-label": s.aria, onmouseenter: show, onfocus: show, onmouseleave: hide, onblur: hide }));
      function show(e) {
        clear(tip).appendChild(s.tip); tip.hidden = false;
        tip.style.left = Math.min(85, Math.max(15, (padL + (i + 0.5) * slot) / W * 100)) + "%";
        e.currentTarget.classList.add("on");
      }
      function hide(e) { tip.hidden = true; e.currentTarget.classList.remove("on"); }
    });
    return wrap;
  }
  function dayBars(days) {
    return bars(days.map(function (d, i) {
      var dt = new Date(d.day + "T00:00:00"), lbl = dt.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
      return { value: d.conversations, label: (i % 7 === 0 && i < days.length - 4) || i === days.length - 1 ? dt.getDate() + "/" + (dt.getMonth() + 1) : "",
        aria: lbl + ": " + d.conversations + " conversations, " + d.leads + " leads, " + d.calls + " calls",
        tip: h("div", h("b", lbl), h("div", d.conversations + " conversation" + (d.conversations === 1 ? "" : "s")),
          h("div.muted", d.leads + " lead" + (d.leads === 1 ? "" : "s") + " · " + d.calls + " call" + (d.calls === 1 ? "" : "s"))) };
    }), { w: 560, h: 190, maxBar: 12 });
  }
  function weekBars(weeks) {
    return bars(weeks.map(function (w) {
      var dt = new Date(w.week + "T00:00:00"), lbl = dt.toLocaleDateString(undefined, { day: "numeric", month: "short" });
      return { value: w.signups, label: lbl, aria: "Week of " + lbl + ": " + w.signups + " sign-ups",
        tip: h("div", h("b", "Week of " + lbl), h("div", w.signups + " sign-up" + (w.signups === 1 ? "" : "s"))) };
    }), { w: 560, h: 190, maxBar: 34 });
  }

  // ---------- organisations ----------
  var plansCache = null;
  function loadPlans() {
    return plansCache ? Promise.resolve(plansCache) : api("GET", "/api/platform/plans").then(function (d) { plansCache = d; return d; });
  }
  function viewOrgs(args) {
    var q = "", status = "", plan = "", rows = [], total = 0;
    var tabsBox = h("div", skTabs(6)), tableBox = h("div", skTable(6)), timer;
    var planSel = h("select", { "aria-label": "Plan", onchange: function () { plan = planSel.value; load(); } }, h("option", { value: "" }, "Any plan"));
    var newBtn = h("button.btn.primary", { type: "button", onclick: newOrg }, icon("plus", 15), "New organisation");
    main.appendChild(h("div", header("Organisations", "Every business on the platform, with its plan, billing and people.", [newBtn]),
      h("div.card.table-card", h("div.toolbar", tabsBox, h("div.tb-row",
        searchBox("Search name, website, owner email or referral code", function (v) { q = v; clearTimeout(timer); timer = setTimeout(load, 250); }),
        h("div.tb-select", planSel))), tableBox)));
    loadPlans().then(function (d) { d.plans.forEach(function (p) { planSel.appendChild(h("option", { value: p.id }, p.name + (p.custom ? " (custom)" : ""))); }); }).catch(fail);
    function load() {
      api("GET", "/api/platform/orgs?limit=500&q=" + encodeURIComponent(q) + "&plan=" + encodeURIComponent(plan) + "&status=" + status)
        .then(function (d) { rows = d.orgs; total = d.total; draw(); }).catch(fail);
    }
    function draw() {
      clear(tabsBox).appendChild(filterTabs([["", "All"], ["pending", "Not live yet"], ["trialing", "Trial"], ["active", "Active"], ["past_due", "Past due"], ["canceled", "Cancelled"], ["none", "No plan"]],
        status, function (s) { status = s; load(); }));
      clear(tableBox);
      if (!rows.length) return tableBox.appendChild(emptyState("search", "No organisations match", "Try another search or filter."));
      tableBox.appendChild(table(["Organisation", "Plan", "Status", "Owner", "People", "Created"], rows.map(function (o) {
        return { item: o, cells: [
          h("div.cell-person", h("span.av", { "aria-hidden": "true" }, (o.name || "?").charAt(0).toUpperCase()),
            h("div", h("b", o.name || "Unnamed", o.deletion ? h("span.status-pill.bad.pf-ml", "Deleting " + when(o.deletion.purge_at).split(",")[0])
              : o.suspended ? h("span.status-pill.bad.pf-ml", "Suspended") : null),
              h("span.small.muted", (o.website || "No website").replace(/^https?:\/\//, "")))),
          o.plan ? h("span", o.plan.name, o.interval ? h("span.small.muted", " · " + (o.interval === "year" ? "yearly" : "monthly")) : null) : "—",
          statusPill(o.status), h("span.small", o.owners.join(", ") || "—"), String(o.members),
          h("span.nowrap", { title: when(o.created_at) }, day(o.created_at))] };
      }), function (o) { openOrg(o.id, load); }));
      if (total > rows.length) tableBox.appendChild(h("p.muted.small.pf-pad", "Showing " + rows.length + " of " + total + ". Search to narrow it down."));
    }
    load();
    if (args && args[0]) openOrg(args[0], load);
  }

  function newOrg() {
    var name = input("text", "", { id: uid() }), site = input("url", "", { placeholder: "www.example.co.uk" });
    var email = input("email", ""), owner = input("text", "");
    var region = select([["uk", "United Kingdom"], ["us", "United States"]], "uk");
    var planSel = select([["", "None yet: they set up, then pay to go live (default)"]], "");
    loadPlans().then(function (d) { d.plans.filter(function (p) { return p.active && !p.custom && !p.contact_sales; }).forEach(function (p) { planSel.appendChild(h("option", { value: p.id }, p.name + " (active, no payment)")); }); });
    var access = accessPicker("the owner");
    dialog("New organisation", [field("Business name", name), field("Website", site, "Optional. Leave it blank and we won't read anything yet."),
      field("Region", region), field("Owner's email", email), field("Owner's name", owner), access.el, field("Plan", planSel)],
    [["Cancel", "", function (c) { c(); }], ["Create", "primary", function (c, btn) {
      var a = access.value();
      busy(btn, api("POST", "/api/platform/orgs", Object.assign({ name: name.value, website: site.value || null, region: region.value, owner_email: email.value,
        owner_name: owner.value, plan_id: planSel.value || null }, a)).then(function (r) {
        c(); toast("Created " + r.org.name);
        showAccess(r.owner, a.password);
        location.hash = "#/orgs/" + r.org.id;
      }));
    }]]);
    name.focus();
  }

  function openOrg(id, reload) {
    var d = drawer("Organisation", null);
    d.body.appendChild(skForm(2));
    function refresh(data) { if (data && data.org) render(data); else api("GET", "/api/platform/orgs/" + id).then(render).catch(fail); if (reload) reload(); }
    function act(btn, method, path, body, done) {
      return busy(btn, api(method, path, body).then(function (r) { if (done) done(r); refresh(r.org ? r : null); return r; }));
    }
    api("GET", "/api/platform/orgs/" + id).then(render).catch(function (e) { fail(e); d.close(); });

    function render(x) {
      var o = x.org, b = x.billing, body = clear(d.body);
      var titleEl = d.panel.querySelector(".dr-head h2"); if (titleEl) titleEl.textContent = o.name || "Unnamed";
      var cur = b.effective_plan.currency;
      // summary
      if (o.deletion) body.appendChild(h("div.notice.bad-notice", icon("alert", 16), h("span.grow", "Scheduled for deletion: it's switched off and will be erased on " + when(o.deletion.purge_at) + (o.deletion.by ? " (by " + o.deletion.by + ")" : "") + "."),
        h("button.btn.sm", { type: "button", onclick: function (e) { act(e.currentTarget, "POST", "/api/platform/orgs/" + id + "/restore", undefined, function () { toast("Restored: " + (o.name || "the business") + " is back"); }); } }, "Restore"),
        h("button.btn.sm.danger", { type: "button", onclick: function () { deleteDialog(o, true); } }, "Erase now…")));
      body.appendChild(section("Summary", [
        h("div.row.viewas-row", h("button.btn.primary.sm", { type: "button", onclick: function (e) { viewAs(e.currentTarget, o.id, null); } },
          icon("users", 14), "View as owner"), h("span.small.muted", "Opens their dashboard in a new tab, as they see it. Recorded in the audit log.")),
        h("div.row", statusPill(b.effective_status), o.suspended ? h("span.status-pill.bad", "Suspended") : null,
          h("span.muted.small", (o.website || "No website").replace(/^https?:\/\//, "")), h("span.muted.small", "· " + (o.region || "uk").toUpperCase())),
        h("dl.dgrid", { style: "margin-top:12px" },
          h("div", h("dt", "Plan"), h("dd", b.effective_plan.name + (b.interval ? " · " + (b.interval === "year" ? "yearly" : "monthly") : ""))),
          h("div", h("dt", "Price"), h("dd", b.effective_plan.contact_sales ? "Custom" : money(b.effective_plan.price.month, cur) + " / month")),
          h("div", h("dt", b.effective_status === "trialing" ? "Trial ends" : "Period ends"), h("dd", day(b.effective_status === "trialing" ? b.trial_ends_at : b.current_period_end) + (b.cancel_at_period_end ? " (cancels)" : ""))),
          h("div", h("dt", "Payments"), h("dd", humanise(b.provider || "none") + (b.customer_id ? " · " + b.customer_id : ""))),
          h("div", h("dt", "Assistant"), h("dd", o.kb_version ? "Published · version " + o.kb_version : "Not published yet")),
          h("div", h("dt", "Discount"), h("dd", b.discount ? b.discount.description.replace(/^Referral: /, "Referral: ") + (b.discount.code !== "REFERRAL" ? " (" + b.discount.code + ")" : "") : "None")),
          h("div", h("dt", "Organisation id"), h("dd.mono.small", o.id))),
        h("div.stat-grid", { style: "margin-top:12px" },
          h("div", h("span.muted.small", "Messages"), h("b", x.usage.messages + lim(b.limits.messages_per_month))),
          h("div", h("span.muted.small", "Call minutes"), h("b", x.usage.call_minutes + lim(b.limits.call_minutes_per_month))),
          h("div", h("span.muted.small", "Seats"), h("b", x.usage.seats + lim(b.limits.seats))),
          h("div", h("span.muted.small", "Credit"), h("b", money(x.credits.balance_cents, x.credits.currency)))),
        h("p.muted.small", { style: "margin-top:6px" }, "Usage since " + day(x.usage.since) + "."),
        h("div.row", { style: "margin-top:10px" },
          h("a.btn.sm", { href: "#/coupons" }, "Issue a coupon"),
          h("button.btn.sm" + (o.suspended ? "" : ".danger"), { type: "button", onclick: function (e) {
            var btn = e.currentTarget;
            if (o.suspended) return act(btn, "POST", "/api/platform/orgs/" + id + "/suspend", { suspended: false });
            var reason = input("text", "", { placeholder: "e.g. unpaid invoices" });
            dialog("Suspend " + (o.name || "this organisation") + "?", [h("p", "Nobody in it can use the dashboard until you unsuspend it. The website widget keeps working."), field("Reason (only you see it)", reason)],
              [["Cancel", "", function (c) { c(); }], ["Suspend", "danger", function (c) { c(); act(btn, "POST", "/api/platform/orgs/" + id + "/suspend", { suspended: true, reason: reason.value }); }]]);
          } }, o.suspended ? "Unsuspend" : "Suspend"))]));
      if (o.suspended && o.suspended_reason) body.lastChild.appendChild(h("p.small.bad-text", "Suspended: " + o.suspended_reason));

      var regionSel = select([["uk", "United Kingdom"], ["us", "United States"]], o.region || "uk");
      body.appendChild(section("Region", [h("div.row", regionSel, h("button.btn.sm.primary", { type: "button", onclick: function (e) {
        act(e.currentTarget, "PUT", "/api/platform/orgs/" + id + "/region", { region: regionSel.value }, function () { toast("Region saved"); });
      } }, "Save region"))]));
      body.appendChild(section("Where they work", locationBox(x.location || [])));
      body.appendChild(section("Plan", planEditor(x, act)));
      body.appendChild(section("Features and limits for this organisation", overridesEditor(x, act)));
      body.appendChild(section("Chat widget", widgetEditor(x, act)));
      body.appendChild(section("Demo recording access", demoOriginEditor(x, act)));
      body.appendChild(section("People", membersEditor(x, act)));
      body.appendChild(section("Credit", creditEditor(x, act)));
      body.appendChild(section("Referrals", referralBox(x, refresh)));
      body.appendChild(section("Billing history", x.events.length ? h("ul.pf-events", x.events.map(function (e) {
        return h("li", h("b", humanise(e.type.replace(/\./g, " "))), h("span.muted.small", " · " + (e.provider || "—") + " · " + when(e.at)));
      })) : h("p.muted.small", "Nothing yet.")));
      if (!o.deletion) body.appendChild(section("Delete this business", deleteBox(o)));
    }
    function deleteBox(o) {
      return h("div.stack", h("p.small.muted", "Removes the business, its conversations, leads, calls, answers and files, and the accounts of people who belong only to it."),
        h("div", h("button.btn.danger", { type: "button", onclick: function () { deleteDialog(o, false); } }, "Delete business…")));
    }
    /** Delete a business: erase it now (a hard delete) or switch it off and erase it after the grace period. Confirmed
     *  with its name and the admin's password (or the deletion key, when one is set). eraseScheduled: it's already
     *  scheduled, so only "erase now" is offered. */
    function deleteDialog(o, eraseScheduled) {
      api("GET", "/api/platform/deletion").then(function (s) {
        if (s.locked_until) return toast("Deleting is locked until " + when(s.locked_until) + " after too many wrong attempts", true);
        var hard = true, nm = input("text", "", { autocomplete: "off", spellcheck: false, placeholder: o.name });
        var key = s.confirm_with === "key" ? input("password", "", { autocomplete: "off", placeholder: "rdk_…" })
          : input("password", "", { autocomplete: "current-password", placeholder: "Your password" });
        var choice = eraseScheduled || !s.grace_days ? h("p", h("b", "It's erased at once and can't be undone."))
          : h("div.pf-switch", { role: "radiogroup", "aria-label": "How to delete" }, [
            ["now", "Erase it permanently now", "Everything is deleted at once. This can't be undone."],
            ["later", "Switch it off, erase in " + s.grace_days + " day" + (s.grace_days === 1 ? "" : "s"), "It stops working now; Restore brings it back until then."]
          ].map(function (c) {
            var lab = h("label.pf-opt" + (c[0] === "now" ? ".on" : ""), h("input", { type: "radio", name: "pf-del", checked: c[0] === "now", onchange: function () {
              hard = c[0] === "now"; lab.parentNode.querySelectorAll(".pf-opt").forEach(function (x) { x.classList.remove("on"); }); lab.classList.add("on");
            } }), h("span", h("b", c[1]), h("small.muted", c[2])));
            return lab;
          }));
        dialog((eraseScheduled ? "Erase " : "Delete ") + (o.name || "this business") + "?", [choice,
          field("Type the business name to confirm", nm),
          s.confirm_with === "key" ? field("Deletion key", key, "From your password manager. Wrong keys are recorded and emailed to every platform admin.")
            : field("Your password", key, "The one you log in with. Wrong passwords are recorded and emailed to every platform admin.")],
          [["Cancel", "", function (c) { c(); }], [eraseScheduled ? "Erase now" : "Delete", "danger", function (c, btn) {
            var body = { confirm_name: nm.value, key: key.value, now: eraseScheduled || hard };
            busy(btn, api("POST", "/api/platform/orgs/" + o.id + (eraseScheduled ? "/erase" : "/delete"), body).then(function (r) {
              c(); toast(r.erased ? (o.name || "The business") + " was erased" : "Switched off; erased on " + when(r.purge_at));
              if (r.erased) { d.close(); if (reload) reload(); } else refresh();
            }));
          }]]);
        setTimeout(function () { nm.focus(); }, 50);
      }).catch(fail);
    }
    function lim(v) { return v == null ? " / ∞" : " / " + v; }
  }

  function planEditor(x, act) {
    var b = x.billing, id = x.org.id, box = h("div.stack");
    var planSel = h("select", { "aria-label": "Plan" }), st = select(Object.keys(STATUS).map(function (k) { return [k, STATUS[k][0]]; }), b.status || "active");
    var iv = select([["month", "Monthly"], ["year", "Yearly"]], b.interval || "month");
    var end = input("date", (b.current_period_end || "").slice(0, 10)), trialDays = input("number", "14", { min: 1, max: 365 });
    loadPlans().then(function (d) {
      d.plans.filter(function (p) { return p.active && (!p.custom || p.tenant_id === id); }).forEach(function (p) {
        planSel.appendChild(h("option", { value: p.id }, p.name + (p.custom ? " (custom)" : "")));
      });
      planSel.value = b.plan_id || "pro";
    });
    var trialWrap = field("Trial length (days)", trialDays), endWrap = field("Period ends", end, "Empty = a month or a year from now");
    function vis() { trialWrap.hidden = st.value !== "trialing"; endWrap.hidden = st.value !== "active"; }
    st.addEventListener("change", vis); vis();
    var save = h("button.btn.primary.sm", { type: "button", onclick: function (e) {
      act(e.currentTarget, "PUT", "/api/platform/orgs/" + id + "/plan", { plan_id: planSel.value, status: st.value, interval: iv.value,
        current_period_end: end.value || null, trial_days: st.value === "trialing" ? parseInt(trialDays.value, 10) || 14 : null },
      function () { plansCache = null; toast("Plan saved"); });
    } }, "Save plan");
    box.appendChild(h("div.pf-grid3", field("Plan", planSel), field("Status", st), field("Billing", iv)));
    box.appendChild(h("div.pf-grid3", trialWrap, endWrap));
    if (b.subscription_id) box.appendChild(h("p.small.warn-text", "This organisation pays through " + humanise(b.provider) + ". Changing the plan here doesn't change their subscription there."));
    box.appendChild(h("div.row", save, h("button.btn.sm", { type: "button", onclick: function () { customPlan(x, act); } }, icon("plus", 14), "Custom plan for them")));
    return box;
  }

  function planFields(p) {
    p = p || { price: { month: 0, year: 0 }, currency: "usd", features: [], limits: {} };
    var uk = (p.prices || {}).gbp || {};
    var f = {
      name: input("text", p.name || ""), tagline: input("text", p.tagline || ""),
      month: input("text", fromCents(p.price.month), { inputmode: "decimal" }), year: input("text", fromCents(p.price.year), { inputmode: "decimal" }),
      currency: select([["usd", "USD ($)"], ["gbp", "GBP (£)"]], p.currency || "usd"),
      ukMonth: input("text", uk.month ? fromCents(uk.month) : "", { inputmode: "decimal", placeholder: "Same as above" }),
      ukYear: input("text", uk.year ? fromCents(uk.year) : "", { inputmode: "decimal", placeholder: "Same as above" }),
      feats: {}, limits: {}
    };
    var labels = (plansCache && plansCache.feature_labels) || {}, limLabels = (plansCache && plansCache.limit_labels) || {};
    var checks = h("div.checks", Object.keys(labels).map(function (k) {
      f.feats[k] = h("input", { type: "checkbox", checked: (p.features || []).indexOf(k) !== -1 });
      return h("label", f.feats[k], labels[k]);
    }));
    var lims = h("div.pf-grid2", Object.keys(limLabels).map(function (k) {
      var v = (p.limits || {})[k];
      f.limits[k] = input("number", v == null ? "" : v, { min: 0, placeholder: (k === "chat_memory_hours" || k === "google_calendars") ? "1" : "Unlimited" });
      return field(limLabels[k], f.limits[k]);
    }));
    var ukRow = h("div.pf-grid3", field("UK monthly price (£)", f.ukMonth, "For businesses in the UK"), field("UK yearly price (£)", f.ukYear), h("div"));
    var ukVis = function () { ukRow.hidden = f.currency.value === "gbp"; };
    f.currency.addEventListener("change", ukVis); ukVis();
    f.el = [field("Name", f.name), field("Tagline", f.tagline), h("div.pf-grid3", field("Monthly price", f.month), field("Yearly price", f.year), field("Currency", f.currency)),
      ukRow,
      h("div.field", h("label", "Features"), checks), h("div.field", h("label", "Limits", h("span.help", "Leave empty for unlimited")), lims)];
    f.value = function () {
      var limits = {};
      Object.keys(f.limits).forEach(function (k) { limits[k] = f.limits[k].value === "" ? null : parseInt(f.limits[k].value, 10); });
      var ukPrice = f.currency.value === "usd" && (f.ukMonth.value || f.ukYear.value)
        ? { gbp: { month: toCents(f.ukMonth.value || 0), year: toCents(f.ukYear.value || 0) } } : {};
      return { name: f.name.value, tagline: f.tagline.value, price: { month: toCents(f.month.value), year: toCents(f.year.value) }, currency: f.currency.value,
        prices: ukPrice,
        features: Object.keys(f.feats).filter(function (k) { return f.feats[k].checked; }), limits: limits };
    };
    return f;
  }
  function customPlan(x, act) {
    loadPlans().then(function () {
      var f = planFields({ name: (x.org.name || "Custom") + " Enterprise", price: { month: 0, year: 0 }, currency: "usd",
        features: Object.keys(plansCache.feature_labels), limits: {} });
      dialog("Custom plan for " + (x.org.name || "this organisation"), [h("p.muted.small", "Only this organisation can see and use it. It becomes their plan straight away (active, invoiced by you).")].concat(f.el),
        [["Cancel", "", function (c) { c(); }], ["Create and apply", "primary", function (c, btn) {
          act(btn, "PUT", "/api/platform/orgs/" + x.org.id + "/plan", { custom: f.value(), status: "active", interval: "month" },
            function () { c(); plansCache = null; toast("Custom plan created"); });
        }]]);
    });
  }

  function overridesEditor(x, act) {
    var o = x.billing.overrides || {}, labels = (plansCache && plansCache.feature_labels) || {};
    var box = h("div.stack");
    loadPlans().then(function (d) {
      labels = d.feature_labels;
      var opts = Object.keys(labels).map(function (k) { return [k, labels[k]]; });
      var add = multiSelect(opts, o.features_add, "None"), rem = multiSelect(opts, o.features_remove, "None");
      var limInputs = {};
      var lims = h("div.pf-grid2", Object.keys(d.limit_labels).map(function (k) {
        var v = (o.limits || {}), has = Object.prototype.hasOwnProperty.call(v, k);
        limInputs[k] = input("text", has ? (v[k] == null ? "unlimited" : v[k]) : "", { placeholder: "Plan's (" + (x.billing.limits[k] == null ? ((k === "chat_memory_hours" || k === "google_calendars") ? "1" : "unlimited") : x.billing.limits[k]) + ")" });
        return field(d.limit_labels[k], limInputs[k]);
      }));
      box.appendChild(h("p.muted.small", "On top of their plan. Now they have: " + (x.billing.features.map(function (k) { return labels[k] || k; }).join(", ") || "nothing") + "."));
      box.appendChild(h("div.pf-grid2", field("Also give them", add), field("Take away", rem)));
      box.appendChild(h("div.field", h("label", "Limits", h("span.help", "Empty = the plan's limit. A number, or \"unlimited\".")), lims));
      box.appendChild(h("div.row", h("button.btn.sm.primary", { type: "button", onclick: function (e) {
        var limits = {};
        Object.keys(limInputs).forEach(function (k) {
          var v = limInputs[k].value.trim().toLowerCase();
          if (v === "") return;
          limits[k] = v === "unlimited" || v === "∞" ? null : parseInt(v, 10);
        });
        act(e.currentTarget, "PUT", "/api/platform/orgs/" + x.org.id + "/overrides", { features_add: add.values(), features_remove: rem.values(), limits: limits },
          function () { toast("Saved"); });
      } }, "Save features and limits")));
    });
    return box;
  }

  /** Upsells on the business's chat widget: the line under the chat (only you can change it, not the business)
   *  and how long a chat survives a page reload (from the plan, or given here under Features and limits). */
  function widgetEditor(x, act) {
    var f = x.widget_footer || { mode: "default" };
    var mode = select([["default", "Powered by Reyoz (default)"], ["custom", "Their own text"], ["hidden", "Nothing (hidden)"]], f.mode || "default");
    var text = input("text", f.text || "", { maxlength: 80, placeholder: "e.g. Tileford Roofing · Est. 1998" });
    var url = input("url", f.url || "", { placeholder: "https://… (optional)" });
    var custom = h("div.pf-grid2", field("Text under the chat", text, "Up to 80 characters."), field("Link", url, "Optional. Opens in a new tab."));
    var preview = h("p.small.muted");
    function draw() {
      custom.hidden = mode.value !== "custom";
      preview.textContent = "Shows: " + (mode.value === "hidden" ? "nothing under the chat"
        : mode.value === "custom" ? "\u201c" + (text.value.trim() || "…") + "\u201d" + (url.value.trim() ? " (linked)" : "")
        : "\u201cPowered by Reyoz\u201d, linking to reyoz.com");
    }
    mode.onchange = text.oninput = url.oninput = draw; draw();
    var hrs = x.chat_memory_hours || 0;
    var cats = x.categories || [];
    var cat = select(cats.map(function (c) { return [c.key, c.name]; }), x.category);
    var catQs = h("p.small.muted");
    function drawCat() {
      var c = cats.filter(function (k) { return k.key === cat.value; })[0];
      catQs.textContent = c ? "The widget suggests: " + c.questions.join(" \u00b7 ") : "";
    }
    cat.onchange = drawCat; drawCat();
    var aName = input("text", x.assistant_name || "", { maxlength: 40, placeholder: "e.g. Ava" });
    return h("div.stack",
      h("p.muted.small", "Only you can change these. The business sees the result on its website but can't edit it."),
      field("Assistant name", aName, "Shown in the chat header and used when customers ask its name. Up to 40 characters (leave blank for none)."),
      h("div.row", h("button.btn.sm.primary", { type: "button", onclick: function (e) {
        act(e.currentTarget, "PUT", "/api/platform/orgs/" + x.org.id + "/assistant-name", { assistant_name: aName.value },
          function () { toast("Assistant name saved."); });
      } }, "Save assistant name")),
      field("Business category", cat), catQs,
      h("div.row", h("button.btn.sm.primary", { type: "button", onclick: function (e) {
        act(e.currentTarget, "PUT", "/api/platform/orgs/" + x.org.id + "/category", { category: cat.value },
          function () { toast("Category saved. Their website shows its questions on the next page load."); });
      } }, "Save category"), h("a.small", { href: "#/categories", style: "align-self:center" }, "Edit categories")),
      field("Line under the chat", mode), custom, preview,
      h("div.row", h("button.btn.sm.primary", { type: "button", onclick: function (e) {
        act(e.currentTarget, "PUT", "/api/platform/orgs/" + x.org.id + "/widget-footer", { mode: mode.value, text: text.value, url: url.value },
          function () { toast("Widget footer saved. Their website shows it on the next page load."); });
      } }, "Save widget footer")),
      h("div.field", h("label", "Chat after a page reload"),
        h("p.small", hrs ? h("span", h("b", hrs + " hour" + (hrs === 1 ? "" : "s")),
            ": a visitor who reloads or comes back within that time sees their chat and can start a new one.")
          : "Off: a reload starts a new chat. "),
        h("p.muted.small", "Comes from their plan's \u201cChat kept after a page reload\u201d feature and \u201cChat memory, hours\u201d limit. "
          + "To sell it to just this business, add the feature (and hours) under Features and limits above.")));
  }

  /** Temporary exact-origin access for a platform-admin-recorded demo; it expires automatically. */
  function demoOriginEditor(x, act) {
    var current = x.demo_origin;
    var origin = input("url", current ? current.origin : (x.org.website || ""), { placeholder: "https://theirwebsite.com" });
    var minutes = input("number", "60", { min: 5, max: 1440, inputmode: "numeric" });
    var status = current ? h("p.small", "Active for ", h("b", current.origin), " until ", when(current.expires_at), ".")
      : h("p.small.muted", "No temporary demo origin is active.");
    return h("div.stack",
      h("p.muted.small", "Temporarily permits this business's widget on one exact origin for a recorded demo. It does not disable origin checks globally and expires automatically."),
      h("div.pf-grid2", field("Website origin", origin, "Use only the scheme and host, for example https://theirwebsite.com"), field("Expires after (minutes)", minutes, "5\u20131440 minutes.")),
      h("div.row", h("button.btn.sm.primary", { type: "button", onclick: function (e) {
        act(e.currentTarget, "PUT", "/api/platform/orgs/" + x.org.id + "/demo-origin", { origin: origin.value, expires_minutes: parseInt(minutes.value, 10) || 60 },
          function () { toast("Demo origin enabled temporarily."); });
      } }, "Enable demo origin"), current ? h("button.btn.sm.danger", { type: "button", onclick: function (e) {
        act(e.currentTarget, "DELETE", "/api/platform/orgs/" + x.org.id + "/demo-origin", undefined, function () { toast("Demo origin removed."); });
      } }, "Remove") : null), status);
  }

  /** Open a business's dashboard in a new tab as one of its people (default: the owner). */
  function viewAs(btn, tenantId, userId) {
    var w = window.open("", "_blank");   // opened now, while it still counts as a click, so it isn't blocked
    busy(btn, api("POST", "/api/platform/impersonate", { tenant_id: tenantId, user_id: userId }).then(function (r) {
      var url = "/dashboard#imp=" + r.token;
      if (w) { w.opener = null; w.location = url; } else location.href = url;
      toast("Viewing " + (r.org || "the business") + (r.as ? " as " + r.as : "") + " for up to " + r.hours + " hours");
    }).catch(function (e) { if (w) w.close(); throw e; }));
  }

  function membersEditor(x, act) {
    var id = x.org.id;
    var list = h("ul.pf-members", x.members.map(function (m) {
      var role = select([["owner", "Owner"], ["manager", "Manager"], ["rep", "Rep"]], m.role, { "aria-label": "Role for " + m.email, onchange: function () {
        act(role, "PATCH", "/api/platform/orgs/" + id + "/members/" + m.member_id, { role: role.value }, function () { toast("Role changed"); });
      } });
      return h("li", h("div.grow", h("b", m.name || m.email), h("div.small.muted", m.email + (m.pending ? " · hasn't logged in yet" : "") + (m.disabled ? " · disabled" : ""))),
        h("div.pf-role", role),
        h("button.btn.sm", { type: "button", title: "Open their dashboard as " + m.email, onclick: function (e) { viewAs(e.currentTarget, id, m.user_id); } }, "View as"),
        h("button.icon-btn", { type: "button", "aria-label": "Remove " + m.email, title: "Remove", onclick: function (e) {
          var btn = e.currentTarget;
          confirmBox("Remove " + m.email + "?", "They lose access to this organisation. Their account stays.", "Remove", true).then(function (ok) {
            if (ok) act(btn, "DELETE", "/api/platform/orgs/" + id + "/members/" + m.member_id, undefined, function () { toast("Removed"); });
          });
        } }, icon("x", 16)));
    }));
    var add = h("button.btn.sm", { type: "button", onclick: function () {
      var email = input("email", "", { placeholder: "name@business.co.uk" }), nm = input("text", "");
      var role = select([["rep", "Rep"], ["manager", "Manager"], ["owner", "Owner"]], "rep");
      var access = accessPicker("them");
      dialog("Add a person", [field("Email", email), field("Name", nm, "Optional"), field("Role", role), access.el],
        [["Cancel", "", function (c) { c(); }], ["Add", "primary", function (c, btn) {
          var a = access.value();
          act(btn, "POST", "/api/platform/orgs/" + id + "/members", Object.assign({ email: email.value, name: nm.value, role: role.value }, a), function (r) {
            c(); showAccess(r, a.password);
          });
        }]]);
      setTimeout(function () { email.focus(); }, 50);
    } }, icon("plus", 14), "Add a person");
    var seats = x.org.team && x.org.team.seat_limit;
    return [list, h("p.muted.small", x.members.length + " of " + (seats == null ? "unlimited" : seats) + " seats used."), add];
  }

  function creditEditor(x, act) {
    var amount = input("text", "", { placeholder: "10.00", inputmode: "decimal", "aria-label": "Amount" });
    var reason = input("text", "", { placeholder: "Reason, e.g. goodwill for downtime", "aria-label": "Reason" });
    var entries = x.credits.entries.slice(0, 8);
    return [h("p", h("b", money(x.credits.balance_cents, x.credits.currency)), h("span.muted.small", " to spend on their next invoices")),
      entries.length ? h("ul.pf-events", entries.map(function (e) {
        return h("li", h("b", (e.amount_cents < 0 ? "−" : "+") + money(Math.abs(e.amount_cents), x.credits.currency)), h("span.muted.small", " · " + e.reason + " · " + day(e.at)));
      })) : null,
      h("form.pf-add", { onsubmit: function (e) {
        e.preventDefault();
        var cents = toCents(amount.value) * (/^\s*-/.test(amount.value) ? -1 : 1);
        if (!cents) return toast("Enter an amount", true);
        act(e.target.querySelector("button"), "POST", "/api/platform/orgs/" + x.org.id + "/credits", { amount_cents: cents, reason: reason.value || "Credit from the team" },
          function () { toast("Credit added"); });
      } }, amount, reason, h("button.btn.sm", { type: "submit" }, "Add credit")),
      h("p.muted.small", "A negative amount takes credit away.")];
  }

  function referralBox(x, refresh) {
    var r = x.referral, id = x.org.id;
    var out = [h("div.row", h("span.muted.small", "Their code"), h("b.mono", r.code), copyBtn(function () { return r.code; })),
      r.referred_by ? h("p.small", "Referred by ", h("a", { href: "#/orgs/" + r.referred_by.referrer_tenant_id }, r.referred_by.referrer_name || "another business"), " · ", refPill(r.referred_by.status))
        : h("p.small.muted", "Not referred by anyone."),
      h("p.small", r.referred.length + " referral" + (r.referred.length === 1 ? "" : "s") + " made" + (r.referred.length ? ": " + r.referred.slice(0, 5).map(function (z) { return z.referee_name || "a business"; }).join(", ") : "") + "."),
      h("p.small", "Terms: ", h("b", r.override ? "custom for this organisation" : "the standard program"), " (version " + r.effective_terms.version + ")")];
    out.push(h("div.row", h("button.btn.sm", { type: "button", onclick: function () { overrideDialog(id, x.org.name, r.override || r.effective_terms, refresh); } },
      r.override ? "Edit their terms" : "Give them custom terms"),
    r.override ? h("button.btn.sm.danger", { type: "button", onclick: function (e) {
      var btn = e.currentTarget;
      askScope("going back to the standard program").then(function (scope) {
        if (!scope) return;
        busy(btn, api("DELETE", "/api/platform/orgs/" + id + "/referral-terms?apply_to=" + scope).then(function (res) {
          toast("Back on the standard program" + (res.updated_referrals ? " · " + res.updated_referrals + " pending updated" : "")); refresh();
        }));
      });
    } }, "Use the standard program") : null));
    return out;
  }
  function overrideDialog(id, name, terms, done) {
    var ed = termsEditor(terms);
    dialog("Referral terms for " + (name || "this organisation"), [h("p.muted.small", "For referrals this organisation makes, e.g. better rewards for a big referrer, or only rewarding one side.")].concat(ed.el),
      [["Cancel", "", function (c) { c(); }], ["Save", "primary", function (c, btn) {
        var val = ed.value(); c();
        askScope("these terms").then(function (scope) {
          if (!scope) return;
          api("PUT", "/api/platform/orgs/" + id + "/referral-terms", { terms: val, apply_to: scope }).then(function (res) {
            toast("Saved" + (res.updated_referrals ? " · " + res.updated_referrals + " pending updated" : "")); if (done) done();
          }).catch(fail);
        });
      }]]);
  }

  // ---------- referral terms editor ----------
  var REFEREE_KINDS = [["percent", "Percent off"], ["amount", "Amount off"], ["free_months", "Free months"]];
  var REFERRER_KINDS = [["credit_amount", "Credit"], ["free_months", "Free months (as credit)"], ["percent_next_invoice", "Percent off next invoice (as credit)"]];
  function valueInput(kind, value) {
    var money_ = kind === "amount" || kind === "credit_amount";
    return input("text", money_ ? fromCents(value) : (value == null ? "" : value), { inputmode: "decimal", placeholder: money_ ? "£ / $" : kind.indexOf("percent") !== -1 ? "%" : "months" });
  }
  function readValue(kind, el) { return kind === "amount" || kind === "credit_amount" ? toCents(el.value) : parseFloat(el.value) || 0; }
  function sideEditor(title, side, kinds, withMonths) {
    side = side || { enabled: true, kind: kinds[0][0], value: 0, months: 1 };
    var on = h("input", { type: "checkbox", role: "switch", checked: side.enabled !== false });
    var kind = select(kinds, side.kind || kinds[0][0], { "aria-label": title + ": kind" });
    var valWrap = h("div"), val = valueInput(kind.value, side.value);
    var months = input("number", side.months || 1, { min: 1, max: 36 });
    var monthsField = withMonths ? field("For how many months", months) : null;
    function paint() {
      clear(valWrap).appendChild(field(kind.value === "free_months" ? "Months" : kind.value === "amount" || kind.value === "credit_amount" ? "Amount" : "Percent", val));
      if (monthsField) monthsField.hidden = kind.value === "free_months";
    }
    kind.addEventListener("change", function () { val = valueInput(kind.value, 0); paint(); });
    paint();
    var el = h("div.pf-side", h("div.spread", h("b", title), h("label.switch", on, "On")), h("div.pf-grid3", field("Gives", kind), valWrap, monthsField));
    return { el: el, value: function () {
      var v = { enabled: on.checked, kind: kind.value, value: readValue(kind.value, val) };
      if (withMonths) v.months = parseInt(months.value, 10) || 1;
      return v;
    } };
  }
  function termsEditor(t) {
    t = t || {};
    var enabled = h("input", { type: "checkbox", role: "switch", checked: t.enabled !== false });
    var ee = sideEditor("The business that signs up (referee)", t.referee, REFEREE_KINDS, true);
    var er = sideEditor("The business that referred them (referrer)", t.referrer, REFERRER_KINDS, false);
    var tiers = [], tierBox = h("div.stack");
    function addTier(tier) {
      tier = tier || { after_conversions: 5, referrer: { enabled: true, kind: "credit_amount", value: 0 } };
      var n = input("number", tier.after_conversions, { min: 1 });
      var side = sideEditor("Reward", tier.referrer, REFERRER_KINDS, false);
      var row = { n: n, side: side };
      var el = h("div.pf-tier", h("div.row", h("span", "After"), h("div.pf-num", n), h("span", "paying referrals, each new one earns:"),
        h("button.icon-btn", { type: "button", "aria-label": "Remove tier", onclick: function () { tiers.splice(tiers.indexOf(row), 1); el.remove(); } }, icon("x", 16))), side.el);
      tiers.push(row); tierBox.appendChild(el);
    }
    (t.tiers || []).forEach(addTier);
    return {
      el: [h("label.switch", enabled, "Referral program is on"), ee.el, er.el,
        h("div.field", h("label", "Tiers", h("span.help", "Bigger rewards for businesses that refer a lot. They apply from the next conversion after the number.")), tierBox,
          h("button.btn.sm", { type: "button", style: "margin-top:8px", onclick: function () { addTier(); } }, icon("plus", 14), "Add a tier"))],
      value: function () {
        return { enabled: enabled.checked, referee: ee.value(), referrer: er.value(),
          tiers: tiers.map(function (r) { return { after_conversions: parseInt(r.n.value, 10) || 1, referrer: r.side.value() }; }) };
      }
    };
  }

  // ---------- users ----------
  function viewUsers() {
    var q = "", rows = [], tableBox = h("div", skTable(4)), timer;
    main.appendChild(h("div", header("Users", "Everyone with a login, the organisations they're in, and their roles."),
      h("div.card.table-card", h("div.toolbar", h("div.tb-row", searchBox("Search email or name", function (v) { q = v; clearTimeout(timer); timer = setTimeout(load, 250); }))), tableBox)));
    function load() { api("GET", "/api/platform/users?q=" + encodeURIComponent(q)).then(function (d) { rows = d.users; draw(); }).catch(fail); }
    function draw() {
      clear(tableBox);
      if (!rows.length) return tableBox.appendChild(emptyState("users", "No users match", "Try another search."));
      tableBox.appendChild(table(["User", "Organisations", "Status", "Last login"], rows.map(function (u) {
        return { item: u, cells: [h("div", h("b", u.name || u.email), h("div.small.muted", u.email)),
          h("span.small", u.orgs.map(function (o) { return o.name + " (" + o.role + ")"; }).join(", ") || "—"),
          h("span.row", u.disabled ? h("span.status-pill.bad", "Disabled") : h("span.status-pill.ok", "Active"), u.platform_admin ? h("span.status-pill.violet", "Platform admin") : null,
            u.two_factor ? h("span.status-pill.info", "2-step") : null,
            u.must_change_password ? h("span.status-pill.muted", "Pending") : null),
          u.last_login_at ? h("span", { title: when(u.last_login_at) }, ago(u.last_login_at)) : "Never"] };
      }), openUser));
    }
    function openUser(u) {
      var d = drawer(u.name || u.email, u.email);
      function render(u2) {
        u = u2; var body = clear(d.body);
        body.appendChild(section("Account", [
          h("div.stack", switchEl("Can log in", !u.disabled, function (e) { patch({ disabled: !e.target.checked }); }),
            switchEl("Platform admin", u.platform_admin, function (e) { patch({ platform_admin: e.target.checked }); })),
          h("p.muted.small", "Created " + day(u.created_at) + " · last login " + (u.last_login_at ? when(u.last_login_at) : "never")),
          h("button.btn.sm", { type: "button", onclick: function (e) {
            var btn = e.currentTarget;
            confirmBox("Reset the password?", "They're logged out everywhere and get a one-time password to choose a new one.", "Reset").then(function (ok) {
              if (ok) busy(btn, api("POST", "/api/platform/users/" + u.id + "/reset-password").then(function (r) { showTempPassword(u.email, r.temp_password); }));
            });
          } }, "Reset password")]));
        body.appendChild(section("Organisations", u.orgs.length ? h("ul.pf-members", u.orgs.map(function (o) {
          return h("li", h("a.grow", { href: "#/orgs/" + o.tenant_id }, o.name || o.tenant_id), h("span.status-pill.muted", humanise(o.role)));
        })) : h("p.muted.small", "Not in any organisation.")));
        if (!me || u.id !== me.id) body.appendChild(section("Delete", h("div.stack",
          h("p.small.muted", "Deletes their login for good: their memberships, sessions and codes. Their past conversations and the audit log stay."),
          h("div", h("button.btn.danger", { type: "button", onclick: function () { deleteUser(u); } }, "Delete user permanently…")))));
      }
      function deleteUser(u) {
        api("GET", "/api/platform/users/" + u.id + "/deletion").then(function (p) {
          var em = input("email", "", { autocomplete: "off", spellcheck: false, placeholder: u.email });
          var key = input("password", "", { autocomplete: p.confirm_with === "key" ? "off" : "current-password", placeholder: p.confirm_with === "key" ? "rdk_…" : "Your password" });
          var also = h("input", { type: "checkbox" });
          var names = function (rows) { return rows.map(function (r) { return "“" + r.name + "”"; }).join(", "); };
          var parts = [h("p", "This can't be undone.")];
          if (p.needs_owner.length) parts.push(h("div.notice.bad-notice", icon("alert", 16), h("span", "They're the only owner of " + names(p.needs_owner) + ". Make another member the owner first (the business → People).")));
          if (p.alone.length) parts.push(h("label.row", also, h("span", "Also erase " + names(p.alone) + ": they're the only member" + (p.alone.some(function (r) { return r.paying; }) ? " (cancel its paying subscription first)" : "") + ".")));
          parts.push(field("Type their email to confirm", em), p.confirm_with === "key" ? field("Deletion key", key) : field("Your password", key, "The one you log in with. Wrong passwords are recorded and emailed to every platform admin."));
          dialog("Delete " + u.email + "?", parts, [["Cancel", "", function (c) { c(); }], ["Delete permanently", "danger", function (c, btn) {
            busy(btn, api("DELETE", "/api/platform/users/" + u.id, { confirm_email: em.value, key: key.value, delete_orgs: also.checked }).then(function (r) {
              c(); d.close(); load();
              toast(u.email + " was deleted" + (r.orgs_erased.length ? ", with " + r.orgs_erased.join(", ") : ""));
            }));
          }]]);
          setTimeout(function () { em.focus(); }, 50);
        }).catch(fail);
      }
      function patch(body) {
        api("PATCH", "/api/platform/users/" + u.id, body).then(function (u2) { toast("Saved"); render(u2); load(); }).catch(function (e) { fail(e); render(u); });
      }
      render(u);
    }
    load();
  }

  // ---------- hiring: applications from /careers (app/api/careers.py) ----------
  var APP_STATUS = { new: ["New", "info"], shortlisted: ["Shortlisted", "violet"], interview: ["Interview", "warn"], offer: ["Offer", "warn"],
    hired: ["Hired", "ok"], rejected: ["Rejected", "muted"] };
  function appPill(st) { var s = APP_STATUS[st] || [humanise(st), "muted"]; return h("span.status-pill." + s[1], s[0]); }
  function loadAppsCount() {
    api("GET", "/api/platform/careers").then(function (d) {
      var el = document.getElementById("apps-count"); if (el) el.textContent = d.statuses.new ? String(d.statuses.new) : "";
    }).catch(function () {});
  }
  /** A file from an admin-only endpoint: fetched with the session, then saved by the browser. */
  function download(path, fallbackName) {
    return fetch(path, { headers: { Authorization: "Bearer " + token } }).then(function (r) {
      if (!r.ok) return r.json().catch(function () { return {}; }).then(function (res) { throw new Error(errMessage(res) || "Download failed (" + r.status + ")"); });
      var m = /filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") || "");
      return r.blob().then(function (b) {
        var url = URL.createObjectURL(b), a = h("a", { href: url, download: m ? m[1] : fallbackName });
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
      });
    });
  }
  function viewCareers() {
    var st = { status: "", role: "", q: "", page: 1 }, sum = null, timer;
    var tabsBox = h("div"), tableBox = h("div", skTable(5)), foot = h("div.row.pf-pager", { style: "padding:12px 16px;border-top:1px solid var(--line)" });
    var roleSel = select([["", "All roles"]], "", { "aria-label": "Role", onchange: function () { st.role = roleSel.value; st.page = 1; load(); } });
    var exportBtn = h("button.btn", { type: "button", onclick: function (e) {
      busy(e.currentTarget, download("/api/platform/careers/export?" + qs(), "applications.csv"));
    } }, icon("download", 15), "Export CSV");
    var openPage = h("a.btn", { href: "/careers", target: "_blank", rel: "noopener" }, "Open careers page");
    foot.hidden = true;
    main.appendChild(h("div", header("Applications", "People who applied on reyoz.com/careers. New ones first; open one to read it, download the CV and move it along.", [openPage, exportBtn]),
      h("div.card.table-card", h("div.toolbar", tabsBox, h("div.tb-row", searchBox("Search name, email, phone or city", function (v) {
        st.q = v; st.page = 1; clearTimeout(timer); timer = setTimeout(load, 250);
      }), roleSel)), tableBox, foot)));
    function qs() { return "role=" + encodeURIComponent(st.role) + "&status=" + encodeURIComponent(st.status) + "&q=" + encodeURIComponent(st.q); }
    function drawTabs() {
      clear(tabsBox);
      if (!sum) return;
      var items = [["", "All", sum.total]].concat(Object.keys(APP_STATUS).map(function (k) { return [k, APP_STATUS[k][0], sum.statuses[k] || 0]; }));
      tabsBox.appendChild(filterTabs(items, st.status, function (k) { st.status = k; st.page = 1; drawTabs(); load(); }));
    }
    function loadSummary() {
      return api("GET", "/api/platform/careers").then(function (d) {
        sum = d; drawTabs();
        var cur = roleSel.value;
        clear(roleSel);
        [["", "All roles"]].concat(d.roles.map(function (r) { return [r.slug, r.title + " (" + r.total + (r.new ? ", " + r.new + " new" : "") + ")" + (r.open ? "" : " · closed")]; }))
          .forEach(function (o) { roleSel.appendChild(h("option", { value: o[0] }, o[1])); });
        roleSel.value = cur;
        var el = document.getElementById("apps-count"); if (el) el.textContent = d.statuses.new ? String(d.statuses.new) : "";
      }).catch(fail);
    }
    function load() {
      return api("GET", "/api/platform/careers/applications?" + qs() + "&page=" + st.page).then(function (d) {
        clear(tableBox); clear(foot);
        if (!d.applications.length) {
          foot.hidden = true;
          return tableBox.appendChild(sum && !sum.total ? emptyState("users", "No applications yet", "When someone applies on reyoz.com/careers, they appear here.", openPage.cloneNode(true))
            : emptyState("search", "No applications match", "Try another tab, role or search."));
        }
        tableBox.appendChild(table(["Applicant", "Role", "Experience", "Status", "Applied"], d.applications.map(function (a) {
          return { item: a, cells: [h("div", h("b", a.name), h("div.small.muted", a.email + (a.location ? " · " + a.location : ""))),
            h("span.small", a.role_title), h("span.small", a.experience || "—"), appPill(a.status),
            h("span.nowrap", { title: when(a.created_at) }, ago(a.created_at))] };
        }), openApp));
        var from = (d.page - 1) * d.per + 1, to = from + d.applications.length - 1;
        function go(label, p, off) { return h("button.btn.sm", { type: "button", disabled: off, onclick: function () { st.page = p; load().then(function () { window.scrollTo(0, 0); }); } }, label); }
        foot.hidden = false;
        foot.appendChild(h("span.small.muted", from + "–" + to + " of " + d.total));
        foot.appendChild(h("span.grow"));
        if (d.pages > 1) {
          foot.appendChild(go("Previous", d.page - 1, d.page <= 1));
          foot.appendChild(h("span.small", "Page " + d.page + " of " + d.pages));
          foot.appendChild(go("Next", d.page + 1, d.page >= d.pages));
        }
      }).catch(fail);
    }
    function openApp(a) {
      var d = drawer(a.name, a.role_title);
      function render(a) {
        var body = clear(d.body);
        var stSel = select(Object.keys(APP_STATUS).map(function (k) { return [k, APP_STATUS[k][0]]; }), a.status, { "aria-label": "Status" });
        var notes = h("textarea", { rows: 4, maxlength: 5000, placeholder: "Your notes: call outcome, interview feedback…" }, a.notes || "");
        var save = h("button.btn.primary.sm", { type: "button", onclick: function (e) {
          busy(e.currentTarget, api("PATCH", "/api/platform/careers/applications/" + a.id, { status: stSel.value, notes: notes.value }).then(function (a2) {
            toast("Saved"); render(a2); load(); loadSummary();
          }));
        } }, "Save");
        body.appendChild(section("Status", h("div.stack", h("div.row", appPill(a.status), h("span.small.muted", "Applied " + when(a.created_at) + (a.times_applied > 1 ? " · applied " + a.times_applied + " times" : ""))),
          field("Move to", stSel), field("Notes", notes), h("div", save))));
        var rows = [["Email", h("a", { href: "mailto:" + a.email }, a.email)], ["Phone", h("a", { href: "tel:" + String(a.phone || "").replace(/[^+\d]/g, "") }, a.phone)],
          ["Location", a.location], ["Experience", a.experience], ["Can start", a.start], ["Expected pay", a.pay || "—"],
          ["LinkedIn", a.linkedin ? h("a", { href: /^https?:/i.test(a.linkedin) ? a.linkedin : "https://" + a.linkedin, target: "_blank", rel: "noopener noreferrer" }, "Profile") : "—"]];
        body.appendChild(section("Contact", h("dl.dgrid", rows.map(function (r) { return h("div", h("dt", r[0]), h("dd", r[1])); }))));
        body.appendChild(section("CV", a.cv ? h("div.row", h("span.small", a.cv.name + " · " + Math.max(1, Math.round(a.cv.size / 1024)) + " KB" + (a.cv.store && a.cv.store !== "db" ? " · in " + a.cv.store.toUpperCase() : "")),
          h("button.btn.sm", { type: "button", onclick: function (e) { busy(e.currentTarget, download("/api/platform/careers/applications/" + a.id + "/cv", a.cv.name)); } }, icon("download", 14), "Download"))
          : h("p.small.muted", "No CV.")));
        body.appendChild(section("Their answer", h("p", { style: "white-space:pre-wrap" }, a.answer || "—")));
        if (a.message) body.appendChild(section("Anything else", h("p", { style: "white-space:pre-wrap" }, a.message)));
        body.appendChild(section("Delete", h("div.stack", h("p.small.muted", "Deletes the application and the CV for good, for example when they ask you to."),
          h("div", h("button.btn.danger.sm", { type: "button", onclick: function (e) {
            var btn = e.currentTarget;
            confirmBox("Delete " + a.name + "'s application?", "The application and CV are deleted for good.", "Delete", true).then(function (ok) {
              if (ok) busy(btn, api("DELETE", "/api/platform/careers/applications/" + a.id).then(function () { d.close(); toast("Deleted"); load(); loadSummary(); }));
            });
          } }, "Delete application")))));
      }
      render(a);
    }
    loadSummary().then(load);
  }

  // ---------- plans ----------
  function viewPlans() {
    var grid = h("div.pf-plans", { "aria-busy": "true" }, [0, 1, 2].map(function (i) { return skWrap(skCard(["50%", "40%", "60%"][i], 4)); }));
    var newBtn = h("button.btn.primary", { type: "button", onclick: function () { editPlan(null); } }, icon("plus", 15), "New plan");
    main.appendChild(h("div", header("Plans", "What businesses can buy. Prices are per month and per year; features switch parts of the product on.", [newBtn]), grid));
    function load() {
      plansCache = null;
      loadPlans().then(function (d) {
        clear(grid);
        d.plans.forEach(function (p) {
          var cur = p.currency;
          grid.appendChild(h("article.card.pf-plan" + (p.highlighted ? ".hl" : "") + (p.active ? "" : ".off"),
            h("div.spread", h("div", h("h2", { style: "margin:0" }, p.name), h("p.muted.small", p.tagline || "")),
              h("div.badges", !p.active ? h("span.badge.bad", "Archived") : null, p.custom ? h("span.badge.warn", "Custom") : null,
                p.highlighted ? h("span.badge.ok", "Highlighted") : null, p.contact_sales ? h("span.badge", "Contact sales") : null)),
            h("div.pf-price", p.contact_sales ? "Custom pricing" : [h("b", money(p.price.month, cur)), h("span.muted", " / month · " + money(p.price.year, cur) + " / year")]),
            !p.contact_sales && p.prices && p.prices.gbp ? h("p.small.muted", { style: "margin:2px 0 0" }, "UK: " + money(p.prices.gbp.month, "gbp") + " / month · " + money(p.prices.gbp.year, "gbp") + " / year") : null,
            h("ul.pf-feats", Object.keys(d.feature_labels).map(function (k) {
              var on = p.features.indexOf(k) !== -1;
              return h("li" + (on ? "" : ".no"), icon(on ? "check" : "x", 14), d.feature_labels[k]);
            })),
            h("p.small.muted", Object.keys(d.limit_labels).map(function (k) { return d.limit_labels[k].replace(" (empty = 1)", "") + ": " + (p.limits[k] == null ? ((k === "chat_memory_hours" || k === "google_calendars") ? "1" : "unlimited") : p.limits[k]); }).join(" · ")),
            h("div.spread", h("span.small.muted", p.in_use + " organisation" + (p.in_use === 1 ? "" : "s") + (p.custom ? " · id " + p.id : "")),
              h("button.btn.sm", { type: "button", onclick: function () { editPlan(p); } }, icon("edit", 14), "Edit"))));
        });
        grid.appendChild(h("p.muted.small", "New businesses don't get a free trial: they set up and test for free, and pay to go live."));
      }).catch(fail);
    }
    function editPlan(p) {
      loadPlans().then(function () {
        var f = planFields(p);
        var hl = h("input", { type: "checkbox", checked: p && p.highlighted }), cs = h("input", { type: "checkbox", checked: p && p.contact_sales });
        var active = h("input", { type: "checkbox", role: "switch", checked: !p || p.active });
        var sort = input("number", p ? p.sort : 10);
        var ids = (p && p.provider_price_ids) || {};
        var sm = input("text", (ids.stripe || {}).month || "", { placeholder: "price_… (optional)" }), sy = input("text", (ids.stripe || {}).year || "", { placeholder: "price_…" });
        var pm = input("text", (ids.paddle || {}).month || "", { placeholder: "pri_… (optional)" }), py = input("text", (ids.paddle || {}).year || "", { placeholder: "pri_…" });
        var om = input("text", (ids.polar || {}).month || "", { placeholder: "product id (optional)" }), oy = input("text", (ids.polar || {}).year || "", { placeholder: "product id" });
        var km = input("text", (ids.kelviq || {}).month || "", { placeholder: (p && p.id) || "plan identifier" }), ky = input("text", (ids.kelviq || {}).year || "", { placeholder: (p && p.id) || "plan identifier" });
        var d = drawer(p ? "Edit " + p.name : "New plan", p ? "Changes apply to everyone on it straight away." : null);
        d.body.appendChild(h("div.stack", { style: "padding-top:16px" }, f.el,
          h("div.checks", h("label", hl, "Highlight it (\"most popular\")"), h("label", cs, "Contact sales instead of a price")),
          h("div.pf-grid2", field("Order", sort, "Lower comes first")),
          h("details.pf-details", h("summary", "Payment provider price ids"),
            h("p.muted.small", "Optional. Without them a matching price is created at Stripe or Paddle the first time someone buys."),
            h("div.pf-grid2", field("Stripe monthly", sm), field("Stripe yearly", sy), field("Paddle monthly", pm), field("Paddle yearly", py), field("Polar monthly product", om), field("Polar yearly product", oy),
              field("Kelviq plan (monthly)", km), field("Kelviq plan (yearly)", ky)),
            h("p.muted.small", "Kelviq: make a plan in the Kelviq dashboard with monthly and yearly prices. Leave these empty if its identifier is the same as this plan's id" + (p ? " (" + p.id + ")" : "") + ".")),
          switchEl("Available to buy", active.checked, function (e) { active.checked = e.target.checked; }),
          h("div.row.end",
            p ? h("button.btn.danger", { type: "button", onclick: function (e) {
              var btn = e.currentTarget;
              confirmBox(p.in_use ? "Archive " + p.name + "?" : "Delete " + p.name + "?", p.in_use ? "It's in use, so it's archived: nobody new can choose it and current organisations keep it." : "Nobody uses it, so it's deleted.", p.in_use ? "Archive" : "Delete", true)
                .then(function (ok) { if (ok) busy(btn, api("DELETE", "/api/platform/plans/" + p.id).then(function (r) { toast(r.archived ? "Archived" : "Deleted"); d.close(); load(); })); });
            } }, p.in_use ? "Archive" : "Delete") : null,
            h("button.btn.primary", { type: "button", onclick: function (e) {
              var body = Object.assign(f.value(), { highlighted: hl.checked, contact_sales: cs.checked, active: active.checked, sort: parseInt(sort.value, 10) || 0,
                provider_price_ids: { stripe: { month: sm.value, year: sy.value }, paddle: { month: pm.value, year: py.value }, polar: { month: om.value, year: oy.value }, kelviq: { month: km.value, year: ky.value } } });
              busy(e.currentTarget, api(p ? "PUT" : "POST", "/api/platform/plans" + (p ? "/" + p.id : ""), body).then(function () { toast("Saved"); d.close(); load(); }));
            } }, p ? "Save" : "Create plan"))));
      });
    }
    load();
  }

  // ---------- coupons ----------
  var KIND_LABEL = { percent: "Percent off", amount: "Amount off", free_months: "Free months", trial_days: "Longer trial" };
  function couponTermsFields(c) {
    c = c || { kind: "percent", value: 10, duration: "once", duration_months: 3, currency: "usd" };
    var kind = select(Object.keys(KIND_LABEL).map(function (k) { return [k, KIND_LABEL[k]]; }), c.kind);
    var value = input("text", c.kind === "amount" ? fromCents(c.value) : c.value, { inputmode: "decimal" });
    var currency = select([["usd", "USD ($)"], ["gbp", "GBP (£)"]], c.currency || "usd");
    var duration = select([["once", "First payment only"], ["repeating", "Several months"], ["forever", "For as long as they subscribe"]], c.duration || "once");
    var months = input("number", c.duration_months || 3, { min: 1, max: 36 });
    var maxR = input("number", c.max_redemptions || "", { min: 1, placeholder: "No limit" });
    var exp = input("date", (c.expires_at || "").slice(0, 10));
    var planSel = multiSelect([], c.plan_ids, "Any plan");
    loadPlans().then(function (d) { d.plans.filter(function (p) { return p.active; }).forEach(function (p) { planSel.appendChild(h("option", { value: p.id, selected: (c.plan_ids || []).indexOf(p.id) !== -1 }, p.name)); }); });
    var valueField = field("Value", value), curField = field("Currency", currency), durField = field("How long", duration), monthsField = field("Months", months);
    function vis() {
      var k = kind.value;
      valueField.querySelector("label").firstChild.textContent = k === "percent" ? "Percent" : k === "amount" ? "Amount" : k === "free_months" ? "Months free" : "Trial days";
      curField.hidden = k !== "amount"; durField.hidden = k === "free_months" || k === "trial_days";
      monthsField.hidden = durField.hidden || duration.value !== "repeating";
    }
    kind.addEventListener("change", vis); duration.addEventListener("change", vis); vis();
    return {
      el: [h("div.pf-grid3", field("Gives", kind), valueField, curField), h("div.pf-grid3", durField, monthsField),
        h("div.pf-grid3", field("Uses in total", maxR), field("Expires", exp, "Empty = never"), field("Plans", planSel))],
      value: function () {
        return { kind: kind.value, value: kind.value === "amount" ? toCents(value.value) : parseFloat(value.value) || 0, currency: currency.value,
          duration: duration.value, duration_months: parseInt(months.value, 10) || 1, max_redemptions: maxR.value ? parseInt(maxR.value, 10) : null,
          expires_at: exp.value || null, plan_ids: planSel.values() };
      }
    };
  }
  function viewCoupons() {
    var q = "", tab = "active", rows = [], tabsBox = h("div", skTabs(4)), tableBox = h("div", skTable(6));
    main.appendChild(h("div", header("Coupons", "Discount codes businesses enter when they choose a plan.", [
      h("button.btn", { type: "button", onclick: bulkDialog }, "Bulk generate"),
      h("button.btn.primary", { type: "button", onclick: createDialog }, icon("plus", 15), "New coupon")]),
    h("div.card.table-card", h("div.toolbar", tabsBox, h("div.tb-row", searchBox("Search code or description", function (v) { q = v.toLowerCase(); draw(); }))), tableBox)));
    function load(openId) {
      api("GET", "/api/platform/coupons").then(function (d) { rows = d.coupons; draw(); if (openId) openCoupon(openId); }).catch(fail);
    }
    function state(c) { return !c.active ? "inactive" : (c.expires_at && new Date(c.expires_at) < new Date()) || (c.max_redemptions && c.redeemed_count >= c.max_redemptions) ? "used" : "active"; }
    function draw() {
      var counts = { all: rows.length, active: 0, used: 0, inactive: 0 };
      rows.forEach(function (c) { counts[state(c)]++; });
      clear(tabsBox).appendChild(filterTabs([["active", "Active", counts.active], ["used", "Used up or expired", counts.used], ["inactive", "Switched off", counts.inactive], ["all", "All", counts.all]],
        tab, function (t) { tab = t; draw(); }));
      var shown = rows.filter(function (c) { return (tab === "all" || state(c) === tab) && (!q || (c.code + " " + c.description).toLowerCase().indexOf(q) !== -1); });
      clear(tableBox);
      if (!shown.length) return tableBox.appendChild(emptyState("tag", rows.length ? "No coupons match" : "No coupons yet", rows.length ? "Try another filter." : "Create one, or generate a batch of single-use codes."));
      tableBox.appendChild(table(["Code", "Gives", "Used", "Expires", "For", "Status"], shown.map(function (c) {
        var st = state(c);
        return { item: c, cells: [h("span.row", h("b.mono", c.code), copyBtn(function () { return c.code; })),
          h("div", h("span", c.summary), c.description && c.description !== c.summary ? h("div.small.muted", c.description) : null),
          c.redeemed_count + (c.max_redemptions ? " / " + c.max_redemptions : ""), c.expires_at ? day(c.expires_at) : "Never",
          h("span.small", (c.issued_to.length ? c.issued_to.length + " organisation" + (c.issued_to.length === 1 ? "" : "s") : "Anyone with the code") + (c.plan_ids.length ? " · " + c.plan_ids.join(", ") : "")),
          h("span.status-pill." + (st === "active" ? "ok" : st === "used" ? "muted" : "bad"), st === "active" ? "Active" : st === "used" ? "Used up" : "Off")] };
      }), function (c) { openCoupon(c.id); }));
    }
    function createDialog() {
      var code = input("text", "", { placeholder: "e.g. SPRING20 (empty = random)", style: "text-transform:uppercase" });
      var desc = input("text", "", { placeholder: "Optional: shown to the owner" });
      var t = couponTermsFields();
      dialog("New coupon", [field("Code", code), field("Description", desc)].concat(t.el), [["Cancel", "", function (c) { c(); }], ["Create", "primary", function (c, btn) {
        busy(btn, api("POST", "/api/platform/coupons", Object.assign(t.value(), { code: code.value || null, description: desc.value })).then(function (r) {
          c(); toast("Created " + r.code + (r.sync_error ? " (not synced yet: " + r.sync_error + ")" : "")); load();
        }));
      }]]);
      code.focus();
    }
    function bulkDialog() {
      var count = input("number", 20, { min: 1, max: 1000 }), prefix = input("text", "", { placeholder: "e.g. EXPO-", style: "text-transform:uppercase" });
      var t = couponTermsFields({ kind: "percent", value: 20, duration: "once", max_redemptions: 1 });
      dialog("Bulk generate codes", [h("p.muted.small", "Unique codes that share the same discount. Each can be used once unless you say otherwise."),
        h("div.pf-grid2", field("How many", count), field("Prefix", prefix))].concat(t.el), [["Cancel", "", function (c) { c(); }], ["Generate", "primary", function (c, btn) {
        busy(btn, api("POST", "/api/platform/coupons/bulk", { count: parseInt(count.value, 10) || 1, prefix: prefix.value, terms: t.value() }).then(function (r) {
          c(); load();
          dialog(r.codes.length + " codes made", [h("textarea.mono.pf-codes", { readonly: true, rows: 10, value: r.codes.join("\n") }),
            h("div.row", copyBtn(function () { return r.codes.join("\n"); }, "Copy all"))]);
        }));
      }]]);
    }
    function openCoupon(id) {
      var d = drawer("Coupon", null);
      function render(c) {
        var body = clear(d.body), title = d.panel.querySelector(".dr-head h2"); if (title) title.textContent = c.code;
        var desc = input("text", c.description), maxR = input("number", c.max_redemptions || "", { min: 1, placeholder: "No limit" });
        var exp = input("date", (c.expires_at || "").slice(0, 10));
        var on = h("input", { type: "checkbox", role: "switch", checked: c.active });
        body.appendChild(section("Coupon", [h("div.row", h("b.mono.pf-code", c.code), copyBtn(function () { return c.code; })),
          h("p", c.summary), h("p.muted.small", "Used " + c.redeemed_count + (c.max_redemptions ? " of " + c.max_redemptions : "") + " times · created " + day(c.created_at)
            + (c.synced.length ? " · at " + c.synced.join(", ") : "") + (c.batch ? " · batch " + c.batch : "")),
          c.sync_error ? h("p.small.warn-text", "Not at the payment provider yet: " + c.sync_error + " (we try again at checkout)") : null,
          field("Description", desc), h("div.pf-grid2", field("Uses in total", maxR), field("Expires", exp)), h("label.switch", on, "Active"),
          h("div.row", h("button.btn.sm.primary", { type: "button", onclick: function (e) {
            busy(e.currentTarget, api("PATCH", "/api/platform/coupons/" + c.id, { description: desc.value, active: on.checked,
              max_redemptions: maxR.value ? parseInt(maxR.value, 10) : null, expires_at: exp.value || null }).then(function (r) { toast("Saved"); render(r); load(); }));
          } }, "Save"), h("button.btn.sm.danger", { type: "button", onclick: function (e) {
            var btn = e.currentTarget;
            confirmBox(c.redeemed_count ? "Switch off " + c.code + "?" : "Delete " + c.code + "?", c.redeemed_count ? "It's been used, so it's switched off and its history kept." : "It hasn't been used, so it's deleted.", c.redeemed_count ? "Switch off" : "Delete", true)
              .then(function (ok) { if (ok) busy(btn, api("DELETE", "/api/platform/coupons/" + c.id).then(function () { toast("Done"); d.close(); load(); })); });
          } }, c.redeemed_count ? "Switch off" : "Delete"))]));
        // issue to orgs
        var orgSel = multiSelect([], [], "Search organisations…");
        api("GET", "/api/platform/orgs?limit=500").then(function (r) {
          r.orgs.forEach(function (o) { if (c.issued_to.indexOf(o.id) === -1) orgSel.appendChild(h("option", { value: o.id }, (o.name || "Unnamed") + (o.owners[0] ? " · " + o.owners[0] : ""))); });
        }).catch(fail);
        var msg = h("textarea", { rows: 3, placeholder: "Optional message, e.g. Thanks for being with us" });
        body.appendChild(section("Issue to organisations", [
          c.issued_to_orgs.length ? h("p.small", "Only these can use it: ", c.issued_to_orgs.map(function (o, i) { return [i ? ", " : "", h("a", { href: "#/orgs/" + o.id }, o.name)]; }))
            : h("p.small.muted", "Anyone with the code can use it. Issuing it makes it only for the organisations it's issued to."),
          field("Organisations", orgSel), field("Message", msg),
          h("button.btn.sm.primary", { type: "button", onclick: function (e) {
            var ids = orgSel.values(); if (!ids.length) return toast("Choose at least one organisation", true);
            busy(e.currentTarget, api("POST", "/api/platform/coupons/" + c.id + "/issue", { tenant_ids: ids, message: msg.value }).then(function (r) {
              toast("Issued · " + r.notified + " email" + (r.notified === 1 ? "" : "s") + " queued"); render(r); load();
            }));
          } }, "Issue and email the owners")]));
        body.appendChild(section("Used by", c.redemptions.length ? h("ul.pf-members", c.redemptions.map(function (r) {
          return h("li", h("a.grow", { href: "#/orgs/" + r.tenant_id }, r.name || r.tenant_id), h("span.small.muted", day(r.at)));
        })) : h("p.muted.small", "Nobody yet.")));
      }
      api("GET", "/api/platform/coupons/" + id).then(render).catch(function (e) { fail(e); d.close(); });
    }
    load();
  }

  // ---------- referrals ----------
  function viewReferrals() {
    var progBox = h("div", skForm(1)), ovBox = h("div", skWrap(h("div.stack", sk("60%", 12), sk("45%", 12)))), listBox = h("div", skTable(5)), tabsBox = h("div", skTabs(5)), tab = "", data = { referrals: [], overrides: [] };
    main.appendChild(h("div", header("Referrals", "Businesses refer businesses. Set what each side gets; changes always ask who they apply to."),
      h("section.card", progBox),
      h("section.card", h("div.spread", h("div", h("h2", { style: "margin-top:0" }, "Custom terms for some organisations"), h("p.muted.small", "These win over the program for referrals they make.")),
        h("button.btn.sm", { type: "button", onclick: pickOrg }, icon("plus", 14), "Add")), ovBox),
      h("div.card.table-card", h("div.toolbar", tabsBox), listBox)));
    function loadProgram() {
      api("GET", "/api/platform/referrals/program").then(function (p) {
        var ed = termsEditor(p);
        clear(progBox).appendChild(h("div.stack",
          h("div.spread", h("div", h("h2", { style: "margin-top:0" }, "The referral program"), h("p.muted.small", "Version " + p.version + (p.updated_at ? " · changed " + when(p.updated_at) : ""))),
            h("div.pf-preview", h("p.small", h("b", "Referee: "), p.preview.referee), h("p.small", h("b", "Referrer: "), p.preview.referrer))),
          ed.el, h("div.row.end", h("button.btn.primary", { type: "button", onclick: function (e) {
            var btn = e.currentTarget, val = ed.value();
            askScope("the new program").then(function (scope) {
              if (!scope) return;
              busy(btn, api("PUT", "/api/platform/referrals/program", { terms: val, apply_to: scope }).then(function (r) {
                toast("Saved as version " + r.version + (r.updated_referrals ? " · " + r.updated_referrals + " pending referrals updated" : "")); loadProgram(); load();
              }));
            });
          } }, "Save program"))));
      }).catch(fail);
    }
    function load() {
      api("GET", "/api/platform/referrals").then(function (d) { data = d; draw(); }).catch(fail);
    }
    function draw() {
      clear(ovBox).appendChild(data.overrides.length ? h("ul.pf-members", data.overrides.map(function (o) {
        return h("li", h("a.grow", { href: "#/orgs/" + o.id }, o.name || o.id), h("span.small.muted", "version " + (o.terms.version || 1)),
          h("button.btn.sm", { type: "button", onclick: function () {
            api("GET", "/api/platform/orgs/" + o.id + "/referral-terms").then(function (r) { overrideDialog(o.id, o.name, r.effective, load); }).catch(fail);
          } }, "Edit"));
      })) : h("p.muted.small", "None. Everyone is on the program above."));
      var counts = {};
      data.referrals.forEach(function (r) { counts[r.status] = (counts[r.status] || 0) + 1; });
      clear(tabsBox).appendChild(filterTabs([["", "All", data.referrals.length]].concat(Object.keys(REF_STATUS).map(function (k) { return [k, REF_STATUS[k][0], counts[k] || 0]; })),
        tab, function (t) { tab = t; draw(); }));
      var rows = data.referrals.filter(function (r) { return !tab || r.status === tab; });
      clear(listBox);
      if (!rows.length) return listBox.appendChild(emptyState("gift", "No referrals here", "When a business signs up with someone's link, it shows up here."));
      listBox.appendChild(table(["Referrer", "Referred business", "Status", "Reward", "Terms", "Signed up"], rows.map(function (r) {
        return { item: r, cells: [h("a", { href: "#/orgs/" + r.referrer_tenant_id, onclick: function (e) { e.stopPropagation(); } }, r.referrer_name || "—"),
          h("a", { href: "#/orgs/" + r.referee_tenant_id, onclick: function (e) { e.stopPropagation(); } }, r.referee_name || "—"),
          refPill(r.status), r.reward_text || "—", h("span.small.muted", (r.terms.source === "override" ? "custom" : "program") + " v" + r.terms.version), day(r.created_at)] };
      }), openReferral));
    }
    function openReferral(r) {
      var give = h("input", { type: "checkbox", checked: true });
      function set(status, close, btn) {
        busy(btn, api("POST", "/api/platform/referrals/" + r._id + "/status", { status: status, give_reward: give.checked }).then(function () { close(); toast("Marked " + REF_STATUS[status][0].toLowerCase()); load(); }));
      }
      var t = r.terms;
      dialog((r.referrer_name || "Referrer") + " → " + (r.referee_name || "referred business"), [
        h("div.row", refPill(r.status), h("span.muted.small", "Code " + r.code + " · signed up " + day(r.created_at))),
        h("p.small", h("b", "Their discount: "), r.referee_discount ? r.referee_discount.description.replace(/^Referral: /, "") + (r.referee_discount_used_at ? " (used)" : "") : "none"),
        h("p.small", h("b", "Reward: "), r.referrer_reward ? money(r.referrer_reward.amount_cents, r.referrer_reward.currency) + " credit, " + day(r.rewarded_at)
          : t.referrer && t.referrer.enabled ? "not given yet" : "no reward on these terms"),
        h("label.inline", give, "Give the reward when marking converted or rewarded"),
        h("p.muted.small", "Voiding doesn't take back credit already given.")],
      [["Close", "", function (c) { c(); }],
        r.status !== "void" ? ["Void", "danger", function (c, b) { set("void", c, b); }] : null,
        r.status === "signed_up" || r.status === "void" ? ["Mark converted", "", function (c, b) { set("converted", c, b); }] : null,
        r.status !== "rewarded" ? ["Mark rewarded", "primary", function (c, b) { set("rewarded", c, b); }] : null].filter(Boolean));
    }
    function pickOrg() {
      var sel = h("select", { "data-placeholder": "Search organisations…" }, h("option", { value: "" }, "Search organisations…"));
      api("GET", "/api/platform/orgs?limit=500").then(function (r) { r.orgs.forEach(function (o) { sel.appendChild(h("option", { value: o.id }, (o.name || "Unnamed") + (o.referral_code ? " · " + o.referral_code : ""))); }); });
      dialog("Custom terms for…", [field("Organisation", sel)], [["Cancel", "", function (c) { c(); }], ["Next", "primary", function (c) {
        if (!sel.value) return toast("Choose an organisation", true);
        var name = sel.options[sel.selectedIndex].textContent; c();
        api("GET", "/api/platform/orgs/" + sel.value + "/referral-terms").then(function (r) { overrideDialog(sel.value, name, r.effective, load); }).catch(fail);
      }]]);
    }
    loadProgram(); load();
  }

  // ---------- billing settings ----------
  function viewBilling2() { clear(main); viewBilling(); }
  /** Billing settings: which payment provider takes new sign-ups, and each provider's keys (set on the server, only
   *  shown here as set or missing), webhook address and set-up steps. One row per provider, opened for its details. */
  function viewBilling() {
    var box = h("div.pf-bill", skForm(3));
    main.appendChild(h("div", header("Billing settings", "Which payment provider takes the money. Secret keys stay on the server (environment variables), never here."), box));
    api("GET", "/api/platform/billing/provider").then(function (s) {
      clear(box);
      var P = s.providers, retiredList = s.retired || [], subs = s.subscribers || {};
      // what each provider needs: [env name, is it set], where to add the webhook, its events, anything else to do
      var DEFS = [
        { key: "paddle", title: "Paddle", env: P.paddle.env,
          keys: [["PADDLE_API_KEY", P.paddle.api_key], ["PADDLE_WEBHOOK_SECRET", P.paddle.webhook_secret], ["PADDLE_CLIENT_TOKEN", P.paddle.client_token]],
          where: "Developer tools → Notifications → New destination",
          events: ["subscription.*", "transaction.completed", "transaction.payment_failed", "adjustment.created", "adjustment.updated"],
          steps: ["Copy the secret key into PADDLE_WEBHOOK_SECRET.",
            "In Checkout → Checkout configuration, set the default payment link to " + (P.paddle.pay_page || "/pay") + " (live: the domain must be approved first)."] },
        { key: "polar", title: "Polar", env: P.polar.env,
          keys: [["POLAR_ACCESS_TOKEN", P.polar.access_token], ["POLAR_WEBHOOK_SECRET", P.polar.webhook_secret]],
          where: "Settings → Webhooks → Add endpoint (format: Raw)",
          events: ["subscription.* (every one)", "order.paid", "order.refunded"],
          steps: ["Copy the secret (whsec_...) into POLAR_WEBHOOK_SECRET."] },
        { key: "kelviq", title: "Kelviq", env: P.kelviq.env,
          keys: [["KELVIQ_API_KEY", P.kelviq.api_key], ["KELVIQ_WEBHOOK_SECRET", P.kelviq.webhook_secret]],
          where: "Developers → Webhooks → Add endpoint",
          events: ["checkout.completed", "subscription.created", "subscription.updated", "subscription.plan_changed", "subscription.paused",
            "subscription.resumed", "subscription.cancelled", "invoice.paid", "invoice.payment_failed"],
          steps: ["Copy the signing secret (kq_whsec_...) into KELVIQ_WEBHOOK_SECRET."] },
        { key: "stripe", title: "Stripe", env: P.stripe.test_keys ? "test" : P.stripe.secret_key ? "live" : "",
          keys: [["STRIPE_SECRET_KEY", P.stripe.secret_key], ["STRIPE_WEBHOOK_SECRET", P.stripe.webhook_secret]],
          where: "Developers → Webhooks → Add endpoint",
          events: ["checkout.session.completed", "customer.subscription.created", "customer.subscription.updated", "customer.subscription.deleted",
            "invoice.paid", "invoice.payment_failed", "charge.refunded"],
          steps: ["Copy the signing secret (whsec_...) into STRIPE_WEBHOOK_SECRET."] },
        { key: "manual", title: "Manual (no payments)", keys: [] }];
      var byKey = {}; DEFS.forEach(function (d) { byKey[d.key] = d; });
      var ready = function (k) { return k === "manual" || !!P[k].configured; };
      var live = function (d) { return d.env && !/^(sandbox|test)$/i.test(d.env); };
      var paying = Object.keys(subs).reduce(function (n, k) { return n + (subs[k] || 0); }, 0);
      var act = byKey[s.active] || byKey.manual;
      var stranded = retiredList.reduce(function (n, k) { return n + (subs[k] || 0); }, 0);
      var readyCount = DEFS.filter(function (d) { return d.key !== "manual" && ready(d.key); }).length;
      var mark = function (d) { return h("span.pf-mark.pf-mark-" + d.key, { "aria-hidden": "true" }, d.title.charAt(0)); };
      var modePill = function (d) {
        return d.env ? h("span.status-pill." + (live(d) ? "ok" : "warn"), live(d) ? "Live payments" : "Test mode") : null;
      };

      // 1. the one answer this page gives: who takes the money now, and whether it's real money
      var state = s.active === "manual" ? ["muted", "No payments are taken", "Plans activate as soon as they're chosen. Pick a provider below to start charging."]
        : !ready(s.active) ? ["bad", "Not set up", "Its keys are missing on the server, so checkouts fail. Add them, or pick another provider below."]
        : live(act) ? ["ok", "Live payments", "New checkouts and trials are charged for real through " + act.title + "."]
        : ["warn", "Test mode", "Sign-ups go through, but no real money is taken. Put its live keys on the server to start charging."];
      var stat = function (label, value, foot) {
        return h("div.pf-hstat", h("span.small.muted", label), h("b", String(value)), h("span.small.muted", foot));
      };
      box.appendChild(h("section.card.pf-hero.pf-hero-" + state[0],
        h("div.pf-hero-main", mark(act),
          h("div", h("span.pf-eyebrow", "New sign-ups go through"),
            h("div.pf-hero-title", h("b", act.title), h("span.status-pill." + state[0], state[1])),
            h("p.small.muted", state[2]))),
        h("div.pf-hero-stats",
          stat("Paying businesses", paying, Object.keys(subs).filter(function (k) { return subs[k]; }).map(function (k) {
            return subs[k] + " on " + (byKey[k] || { title: k }).title; }).join(" · ") || "None yet"),
          stat("Providers ready", readyCount + " of " + (DEFS.length - 1), "Keys set on the server"),
          stat("Retired", retiredList.length, stranded ? stranded + " still paying there" : "No one left behind"))));

      // 2. every provider, one card each: its state, and the two things you can do with it
      box.appendChild(h("div.pf-sect", h("h2", "Providers"),
        h("p.small.muted", "Switching only changes where new checkouts go. Businesses already paying stay on their provider until you retire it.")));
      DEFS.forEach(function (d) { box.appendChild(provCard(d)); });

      function useIt(d) {
        ask({ title: "Switch to " + d.title + "?", icon: "swap", ok: "Switch to " + d.title,
          text: "New sign-ups and checkouts go through " + d.title + " from now on.",
          note: "Businesses already paying stay on their current provider.",
          action: function () { return api("PUT", "/api/platform/billing/provider", { active: d.key }); }
        }).then(function (ok2) { if (ok2) { toast("New checkouts now use " + d.title); viewBilling2(); } });
      }
      function retire(d, retired, n) {
        var title = d.title;
        ask(retired ? { title: "Bring " + title + " back?", icon: "undo", ok: "Bring back",
            text: "Businesses still on " + title + " keep paying there as normal." }
          : { title: "Retire " + title + "?", tone: "danger", icon: "alert", ok: "Retire " + title,
            text: "Use this if the account is restricted or down. The " + n + " business" + (n === 1 ? "" : "es") +
              " paying through it will be asked to re-enter their card with " + act.title + ".",
            note: "No charge until their paid period ends. Their " + title + " subscription is then cancelled." }
        ).then(function (ok) {
          if (ok) return api("PUT", "/api/platform/billing/retired", { provider: d.key, retired: !retired })
            .then(function () { toast(retired ? title + " is back" : title + " retired"); viewBilling2(); }).catch(fail);
        });
      }
      function provCard(d) {
        var key = d.key, manual = key === "manual", on = key === s.active, configured = ready(key);
        var retired = retiredList.indexOf(key) !== -1, n = subs[key] || 0;
        var set = d.keys.filter(function (k) { return k[1]; }).length, missing = d.keys.length - set;
        var pill = retired ? h("span.status-pill.bad", "Retired")
          : on ? h("span.status-pill.ok", "In use")
          : configured ? h("span.status-pill.info", "Ready") : h("span.status-pill.muted", "Not set up");
        var line = manual ? "No money is taken: plans activate as soon as they're chosen. For testing, and for customers you invoice yourself."
          : retired ? "Retired: its paying businesses are being moved to " + act.title + "."
          : !configured ? missing + " of " + d.keys.length + " keys missing on the server. Add " + (missing === 1 ? "it" : "them") + " to use " + d.title + "."
          : on ? "Taking every new checkout and trial."
          : "Set up and ready to take new sign-ups.";
        var facts = manual ? h("div.pf-pfacts") : h("div.pf-pfacts",
          h("span", h("b" + (missing ? ".bad-text" : ""), set + "/" + d.keys.length), " keys set"),
          h("span", h("b", String(n)), n === 1 ? " paying business" : " paying businesses"));
        var body = manual ? null : h("div.pf-provbody", { hidden: !on },
          h("div",
            h("h3", "Keys on the server"),
            h("ul.pf-keys", d.keys.map(function (k) {
              return h("li", h("code", k[0]), h("span.status-pill." + (k[1] ? "ok" : "bad"), k[1] ? "Set" : "Missing"));
            })),
            h("p.small.muted", "Set in the server's environment, then restart the app. They are never shown or stored here.")),
          h("div",
            h("h3", "Webhook"),
            h("div.row", { style: "flex-wrap:nowrap" }, h("code.pf-url", s.webhook_urls[key]), copyBtn(function () { return s.webhook_urls[key]; })),
            h("ol.pf-steps-sm.small.muted",
              h("li", "In " + d.title + ": " + d.where + ", with the address above."),
              h("li", "Events: ", d.events.map(function (ev, i) { return [i ? ", " : "", h("code", ev)]; })),
              d.steps.map(function (t) { return h("li", t); }))));
        var label = h("span", on ? "Hide details" : "Set-up details");
        var toggle = manual ? null : h("button.btn.sm.ghost.pf-more", { type: "button", "aria-expanded": String(on), onclick: function () {
          body.hidden = !body.hidden;
          toggle.setAttribute("aria-expanded", String(!body.hidden));
          label.textContent = body.hidden ? "Set-up details" : "Hide details";
        } }, h("span.pf-chev"), label);
        var actions = h("div.pf-pact",
          toggle,
          // nothing to retire on a provider that was never set up and has nobody paying through it
          !manual && !on && (retired || configured || n) ? h("button.btn.sm" + (retired ? "" : ".danger"), { type: "button", onclick: function () { retire(d, retired, n); } }, retired ? "Bring back" : "Retire") : null,
          on ? h("span.pf-inuse", icon("check", 15), "Taking sign-ups")
            : h("button.btn.sm.primary", { type: "button", disabled: !configured || retired,
                title: retired ? "Bring it back first" : configured ? "" : "Add its keys on the server first",
                onclick: function () { useIt(d); } }, "Use for new sign-ups"));
        return h("section.card.pf-pcard" + (on ? ".on" : "") + (!configured || retired ? ".dim" : ""),
          h("div.pf-prow",
            h("div.pf-pwho", mark(d),
              h("div", h("div.pf-pname", h("b", d.title), pill, on || configured ? modePill(d) : null), h("p.small.muted", line))),
            facts, actions),
          body);
      }
    }).catch(fail);
  }

  // ---------- questions (app/questions.py) ----------
  /** Which details every business's assistant must collect, and which facts every business must fill in. */
  function viewQuestions() {
    var box = h("div", skForm(2));
    main.appendChild(h("div", header("Questions", "Rules for every business. Mandatory items can't be switched off by a business; optional ones are each business's choice."), box));
    api("GET", "/api/platform/questions").then(draw).catch(fail);
    function seg(label, opts, cur, locked, on) {
      var g = h("div.seg.sm", { role: "group", "aria-label": label }, opts.map(function (o) {
        return h("button", { type: "button", "aria-pressed": String(o[0] === cur), disabled: locked && o[0] !== cur, onclick: function () {
          if (locked) return;
          g.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.v === o[0])); });
          on(o[0]);
        }, "data-v": o[0] }, o[1]);
      }));
      return g;
    }
    function draw(d) {
      clear(box);
      var caller = {}, knowledge = {}, dirty = false;
      var save = h("button.btn.primary", { type: "button", disabled: true }, "Save rules");
      var note = h("span.small.muted", d.updated_at ? "Last saved " + ago(d.updated_at) : "Using the defaults");
      function changed() { dirty = true; save.disabled = false; note.textContent = "Unsaved changes"; }
      var locked = {}; (d.locked || []).forEach(function (k) { locked[k] = 1; });
      box.appendChild(h("section.card",
        h("h2", { style: "margin-top:0" }, "Caller questions"),
        h("p.small.muted", "What the assistant asks when it takes a lead's details. Mandatory: always asked and pressed for once if the caller is unsure. Optional: each business turns it on or off and decides if it's required. Off: never asked. Emergencies always use a short fixed set."),
        h("div.pq-list", d.caller.map(function (q) {
          return h("div.pq-row", h("div", h("b", humanise(q.key)), h("p.small.muted", "“" + q.text + "”")),
            seg(humanise(q.key), [["mandatory", "Mandatory"], ["optional", "Optional"], ["off", "Off"]], q.status, locked[q.key],
              function (v) { caller[q.key] = v; changed(); }),
            locked[q.key] ? h("span.small.muted.pq-why", "Always mandatory: the team needs a way to call back") : null);
        }))));
      box.appendChild(h("section.card",
        h("h2", { style: "margin-top:0" }, "Business facts"),
        h("p.small.muted", "Mandatory facts must be filled in before a business can publish, so its assistant never has to guess them. Optional facts are used when the business adds them."),
        h("div.pq-list.two", d.knowledge.map(function (f) {
          return h("div.pq-row", h("b", f.label),
            seg(f.label, [["mandatory", "Mandatory"], ["optional", "Optional"]], f.status, false, function (v) { knowledge[f.key] = v; changed(); }));
        }))));
      box.appendChild(h("div.sticky-save", note, save));
      save.addEventListener("click", function () {
        busy(save, api("PUT", "/api/platform/questions", { caller: caller, knowledge: knowledge }).then(function (nd) {
          toast("Question rules saved for every business"); draw(nd);
        }));
      });
      window.onbeforeunload = function () { return dirty ? "" : undefined; };
      cleanups.push(function () { window.onbeforeunload = null; });
    }
  }

  // ---------- voice cloning & AI hardware engine ----------
  var pendingDial = null;
  function normalizeLeadPhone(raw, market) {
    var s = String(raw || "").replace(/[\s().-]/g, "");
    if (!s) return "";
    if (s[0] === "+") return s;
    if (s.indexOf("00") === 0) return "+" + s.slice(2);
    var mkt = String(market || "").toUpperCase();
    if (mkt === "UK" || s[0] === "0") return "+44" + s.replace(/^0+/, "");
    if (/^\d{10}$/.test(s)) return "+1" + s;
    if (/^1\d{10}$/.test(s)) return "+" + s;
    return "+" + s;
  }
  function callLead(c) {
    var num = normalizeLeadPhone(c && c.phone, c && c.market);
    if (!num) return toast("This contact doesn't have a phone number yet", true);
    pendingDial = {
      to: num,
      name: (c && (c.name || c.business || c._id)) || "",
      company: (c && c.business) || "",
      email: (c && (c._id || c.email)) || ""
    };
    location.hash = "#/phone/dialer";
  }

  var ENDED_STATES = ["completed", "busy", "no-answer", "failed", "canceled", "ended"];
  function isCallEnded(s) { return ENDED_STATES.indexOf(s) >= 0; }
  function fmtDur(sec) {
    var s = Math.max(0, parseInt(sec || 0, 10));
    return Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" : "") + (s % 60);
  }
  function renderCallInsightCard(c, opts) {
    opts = opts || {};
    var card = h("article.em-callcard");
    var dir = c.direction === "inbound" ? "Inbound" : "Outbound";
    var pill = c.status === "connected" ? "ok" : c.status === "ringing" ? "info" : c.status === "failed" ? "bad" : "muted";
    var meta = [dir, c.from_number + " \u2192 " + c.to_number];
    if (c.duration_s) meta.push(fmtDur(c.duration_s));
    if (c.created_at) meta.push(ago(new Date(c.created_at * 1000).toISOString()));
    var reBtn = c.has_recording ? h("button.btn.sm", { type: "button", onclick: function () {
      busy(reBtn, api("POST", "/api/platform/telephony/call/" + encodeURIComponent(c.id) + "/analyze").then(function (upd) {
        toast("Call analyzed");
        if (opts.onReload) opts.onReload(upd);
      }));
    } }, c.analysis_status === "ready" ? "Re-analyze" : "Analyze") : null;
    card.appendChild(h("div.spread",
      h("div", h("b", meta.slice(0, 2).join(" · ")), h("div.small.muted", meta.slice(2).join(" · "))),
      h("div.row", h("span.status-pill." + pill, humanise(c.status)), reBtn)));
    if (c.has_recording && c.recording_url) {
      card.appendChild(h("audio", { controls: true, preload: "none", src: c.recording_url }));
    } else if (c.analysis_status === "processing") {
      card.appendChild(h("p.small.muted", { style: "margin:0" }, "Saving recording, transcribing speech, and extracting strategy\u2026"));
    }
    if (c.summary) {
      card.appendChild(h("div.em-insight", h("div.em-insight-hd", "Call Summary"), c.summary));
    }
    if (c.strategy) {
      var stratHead = h("div.em-insight-hd", h("span", "AI Sales Strategy"),
        opts.onApplyStage && c.suggested_stage && STAGE_LABELS[c.suggested_stage]
          ? h("button.btn.sm", { type: "button", onclick: function () { opts.onApplyStage(c.suggested_stage); } }, "Set stage: " + STAGE_LABELS[c.suggested_stage])
          : null);
      card.appendChild(h("div.em-insight.strategy", stratHead, c.strategy));
    }
    if (c.extracted_notes) {
      var notesHead = h("div.em-insight-hd", h("span", "Extracted Notes"),
        opts.onAddNotes
          ? h("button.btn.sm", { type: "button", onclick: function () { opts.onAddNotes(c); } }, "+ Add to Outreach Notes")
          : null);
      card.appendChild(h("div.em-insight", notesHead, c.extracted_notes));
    }
    if (c.transcript) {
      card.appendChild(h("details", h("summary.small", { style: "cursor:pointer;font-weight:600" }, "Full transcript"),
        h("pre.em-transcript", c.transcript)));
    }
    return card;
  }
  function createCallSession(onUpdate) {
    var st = { active: null, ws: null, ctx: null, stream: null, nodes: [], tone: null, muted: false, poll: null, liveAt: 0, connectedAt: 0 };
    function stopTone() {
      if (!st.tone) return;
      clearTimeout(st.tone.timer);
      try { st.tone.gain.gain.cancelScheduledValues(0); st.tone.gain.gain.value = 0; } catch (e) {}
      st.tone.oscs.forEach(function (o) { try { o.stop(); o.disconnect(); } catch (e) {} });
      try { st.tone.gain.disconnect(); } catch (e) {}
      st.tone = null;
    }
    function startTone(ctxOpt) {
      var ctx = ctxOpt || st.ctx;
      if (st.tone || !ctx) return;
      var g = ctx.createGain();
      var oscs = [440, 480].map(function (f) { var o = ctx.createOscillator(); o.frequency.value = f; o.connect(g); o.start(); return o; });
      g.gain.value = 0; g.connect(ctx.destination);
      var tone = st.tone = { gain: g, oscs: oscs, timer: null };
      var ring = function (at, s) { g.gain.setTargetAtTime(0.05, at, 0.015); g.gain.setTargetAtTime(0, at + s, 0.015); };
      var burst = function () {
        if (st.tone !== tone || ctx.state === "closed") return;
        var t = ctx.currentTime;
        ring(t, 0.4); ring(t + 0.6, 0.4);
        tone.timer = setTimeout(burst, 3000);
      };
      burst();
    }
    function playLive(ab) {
      if (!st.ctx || ab.byteLength < 2) return;
      var pcm = new Int16Array(ab, 0, ab.byteLength >> 1), buf = st.ctx.createBuffer(1, pcm.length, 16000);
      var ch = buf.getChannelData(0);
      for (var i = 0; i < pcm.length; i++) ch[i] = pcm[i] / 32768;
      var src = st.ctx.createBufferSource();
      src.buffer = buf; src.connect(st.ctx.destination);
      var now = st.ctx.currentTime;
      if (st.liveAt < now + 0.02 || st.liveAt > now + 1) st.liveAt = now + 0.1;
      src.start(st.liveAt);
      st.liveAt += buf.duration;
    }
    function cleanup() {
      stopTone();
      clearInterval(st.poll); st.poll = null;
      if (st.ws) { try { st.ws.close(); } catch (e) {} st.ws = null; }
      st.nodes.forEach(function (n) { try { n.disconnect(); } catch (e) {} });
      st.nodes = [];
      if (st.stream) { st.stream.getTracks().forEach(function (t) { t.stop(); }); st.stream = null; }
      if (st.ctx) { try { st.ctx.close(); } catch (e) {} st.ctx = null; }
      st.muted = false; st.liveAt = 0; st.connectedAt = 0;
    }
    function finishWith(snap) {
      cleanup();
      if (onUpdate) onUpdate(snap, true);
    }
    function startPoll(c) {
      clearInterval(st.poll);
      st.poll = setInterval(function () {
        if (!st.active || st.active.id !== c.id) { clearInterval(st.poll); return; }
        api("GET", "/api/platform/telephony/call/" + encodeURIComponent(c.id)).then(function (c2) {
          if (!st.active || st.active.id !== c.id) return;
          st.active = Object.assign({}, st.active, c2);
          if (c2.status === "connected") { stopTone(); if (!st.connectedAt) st.connectedAt = Date.now(); }
          if (isCallEnded(c2.status)) return finishWith(st.active);
          if (onUpdate) onUpdate(st.active, false);
        }).catch(function () { clearInterval(st.poll); });
      }, 2000);
    }
    function connectAudio(c, playRing) {
      var AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        return Promise.reject(new Error("This browser doesn't support microphone calls. Try 'Via my phone' instead."));
      }
      st.active = c;
      startPoll(c);
      return navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } }).then(function (stream) {
        if (!st.active || st.active.id !== c.id || isCallEnded(st.active.status)) {
          stream.getTracks().forEach(function (t) { t.stop(); });
          return;
        }
        st.stream = stream;
        st.ctx = new AudioCtx();
        if (st.ctx.state === "suspended") st.ctx.resume();
        var wsProto = location.protocol === "https:" ? "wss://" : "ws://";
        var ws = st.ws = new WebSocket(wsProto + location.host + "/api/platform/telephony/call/" + encodeURIComponent(c.id) + "/ws?token=" + encodeURIComponent(c.ws_token));
        ws.binaryType = "arraybuffer";
        ws.onopen = function () {
          if (playRing && st.active && st.active.id === c.id && st.active.status === "ringing") startTone();
        };
        ws.onmessage = function (ev) {
          if (typeof ev.data === "string") {
            try {
              var m = JSON.parse(ev.data);
              if (m.type === "status" && st.active && st.active.id === c.id) {
                st.active.status = m.status;
                if (m.status === "connected") { stopTone(); if (!st.connectedAt) st.connectedAt = Date.now(); }
                if (isCallEnded(m.status)) return finishWith(Object.assign({}, st.active));
                if (onUpdate) onUpdate(st.active, false);
              }
            } catch (e) {}
          } else if (ev.data instanceof ArrayBuffer) {
            stopTone();
            playLive(ev.data);
          }
        };
        ws.onclose = function () {
          if (st.active && st.active.id === c.id && !isCallEnded(st.active.status)) {
            st.active.status = "ended";
            finishWith(Object.assign({}, st.active));
          }
        };
        var src = st.ctx.createMediaStreamSource(stream);
        var ratio = st.ctx.sampleRate / 16000, pos = 0, carry = new Float32Array(0);
        var proc = st.ctx.createScriptProcessor(2048, 1, 1);
        var zero = st.ctx.createGain(); zero.gain.value = 0;
        proc.onaudioprocess = function (e) {
          if (!st.ws || st.ws.readyState !== 1 || st.muted) return;
          var inp = e.inputBuffer.getChannelData(0), buf = inp;
          if (carry.length) { buf = new Float32Array(carry.length + inp.length); buf.set(carry); buf.set(inp, carry.length); }
          var out = [];
          while (pos + ratio <= buf.length) {
            var a = Math.floor(pos), b = Math.max(a + 1, Math.floor(pos + ratio)), sum = 0;
            for (var k = a; k < b; k++) sum += buf[k];
            var s = Math.max(-1, Math.min(1, sum / (b - a)));
            out.push(s < 0 ? s * 32768 : s * 32767);
            pos += ratio;
          }
          var keep = Math.floor(pos);
          carry = buf.slice(keep); pos -= keep;
          if (out.length) {
            var i16 = new Int16Array(out.length);
            for (var j = 0; j < out.length; j++) i16[j] = out[j];
            st.ws.send(i16.buffer);
          }
        };
        src.connect(proc); proc.connect(zero); zero.connect(st.ctx.destination);
        st.nodes.push(src, proc, zero);
      });
    }
    function hangup() {
      var c = st.active;
      if (st.ws && st.ws.readyState === 1) { try { st.ws.send(JSON.stringify({ type: "hangup" })); } catch (e) {} }
      cleanup();
      if (!c) return Promise.resolve(null);
      return api("POST", "/api/platform/telephony/call/" + encodeURIComponent(c.id) + "/hangup").then(function (c2) {
        st.active = c2;
        if (onUpdate) onUpdate(c2, true);
        return c2;
      });
    }
    return { st: st, startPoll: startPoll, connectAudio: connectAudio, cleanup: cleanup, hangup: hangup, stopTone: stopTone };
  }

  var adminInbox = { ws: null, retry: null, dock: null, ringCtx: null, ringTimer: null, session: null, timer: null, current: null };
  function stopInboxRing() {
    clearTimeout(adminInbox.ringTimer); adminInbox.ringTimer = null;
    if (adminInbox.ringCtx) { try { adminInbox.ringCtx.close(); } catch (e) {} adminInbox.ringCtx = null; }
  }
  function startInboxRing() {
    stopInboxRing();
    var AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    try {
      var ctx = adminInbox.ringCtx = new AudioCtx();
      if (ctx.state === "suspended") ctx.resume().catch(function () {});
      var g = ctx.createGain(); g.gain.value = 0; g.connect(ctx.destination);
      [523.25, 659.25].forEach(function (f) { var o = ctx.createOscillator(); o.frequency.value = f; o.connect(g); o.start(); });
      var burst = function () {
        if (adminInbox.ringCtx !== ctx) return;
        var t = ctx.currentTime;
        g.gain.setTargetAtTime(0.05, t, 0.015); g.gain.setTargetAtTime(0, t + 0.35, 0.015);
        g.gain.setTargetAtTime(0.05, t + 0.5, 0.015); g.gain.setTargetAtTime(0, t + 0.85, 0.015);
        adminInbox.ringTimer = setTimeout(burst, 2800);
      };
      burst();
    } catch (e) {}
  }
  function hideInboxDock() {
    stopInboxRing();
    clearInterval(adminInbox.timer); adminInbox.timer = null;
    if (adminInbox.dock) { adminInbox.dock.remove(); adminInbox.dock = null; }
    adminInbox.current = null;
  }
  function renderInboxDock(c) {
    if (!c || isCallEnded(c.status)) return hideInboxDock();
    adminInbox.current = c;
    if (!adminInbox.dock) {
      adminInbox.dock = h("section.card.stack.pf-incoming");
      document.body.appendChild(adminInbox.dock);
    }
    var dock = adminInbox.dock;
    clear(dock);
    dock.setAttribute("data-state", c.status === "ringing" ? "ringing" : "connected");
    var provName = c.provider === "signalwire" ? "SignalWire" : "Twilio";
    if (c.status === "ringing") {
      startInboxRing();
      var ansBtn = h("button.btn.primary", { type: "button", onclick: function () {
        ansBtn.disabled = true;
        stopInboxRing();
        api("POST", "/api/platform/telephony/call/" + encodeURIComponent(c.id) + "/answer").then(function (c2) {
          adminInbox.session = createCallSession(function (upd, ended) {
            if (ended) {
              if (adminInbox.session) adminInbox.session.cleanup();
              adminInbox.session = null;
              hideInboxDock();
              toast("Call ended (" + humanise(upd.status) + ")");
            } else renderInboxDock(upd);
          });
          renderInboxDock(c2);
          return adminInbox.session.connectAudio(c2, false);
        }).catch(function (err) {
          fail(err);
          api("POST", "/api/platform/telephony/call/" + encodeURIComponent(c.id) + "/hangup").catch(function () {});
          hideInboxDock();
        });
      } }, icon("phone", 15), " Answer");
      var decBtn = h("button.btn.danger", { type: "button", onclick: function () {
        decBtn.disabled = true;
        api("POST", "/api/platform/telephony/call/" + encodeURIComponent(c.id) + "/hangup").finally(hideInboxDock);
      } }, "Decline");
      dock.appendChild(h("div.spread",
        h("div", h("span.status-pill.info", "Incoming call · " + provName), h("h3", { style: "margin:6px 0 2px" }, c.from_number),
          h("div.small.muted", "To ", h("b.mono", c.to_number)))),
        h("div.row.end", decBtn, ansBtn));
    } else {
      stopInboxRing();
      var ses = adminInbox.session;
      if (ses && !ses.st.connectedAt) ses.st.connectedAt = Date.now();
      var timerEl = h("b.mono", "0:00");
      var tick = function () {
        if (!ses || !ses.st.connectedAt) return;
        var s = Math.max(0, Math.floor((Date.now() - ses.st.connectedAt) / 1000));
        timerEl.textContent = Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" : "") + (s % 60);
      };
      tick();
      clearInterval(adminInbox.timer);
      adminInbox.timer = setInterval(tick, 500);
      var muteBtn = h("button.btn.sm", { type: "button", onclick: function () {
        if (!ses) return;
        ses.st.muted = !ses.st.muted;
        muteBtn.textContent = ses.st.muted ? "Unmute" : "Mute";
      } }, ses && ses.st.muted ? "Unmute" : "Mute");
      var hangBtn = h("button.btn.sm.danger", { type: "button", onclick: function () {
        hangBtn.disabled = true;
        if (ses) ses.hangup().finally(function () { adminInbox.session = null; hideInboxDock(); });
        else hideInboxDock();
      } }, "Hang up");
      dock.appendChild(h("div.spread",
        h("div", h("span.status-pill.ok", "Connected · " + provName), h("h3", { style: "margin:6px 0 2px" }, c.from_number),
          h("div.small.muted", "On ", h("b.mono", c.to_number))),
        timerEl),
        h("div.row.end", muteBtn, hangBtn));
    }
  }
  function stopAdminInbox() {
    clearTimeout(adminInbox.retry); adminInbox.retry = null;
    if (adminInbox.ws) { try { adminInbox.ws.onclose = null; adminInbox.ws.close(); } catch (e) {} adminInbox.ws = null; }
    if (adminInbox.session) { adminInbox.session.cleanup(); adminInbox.session = null; }
    hideInboxDock();
  }
  function startAdminInbox() {
    if (!token || !me || adminInbox.ws) return;
    api("GET", "/api/platform/telephony/inbox").then(function (d) {
      if (!token || !me || adminInbox.ws) return;
      if (d.ringing && d.ringing.length && !adminInbox.session) renderInboxDock(d.ringing[0]);
      var wsProto = location.protocol === "https:" ? "wss://" : "ws://";
      var ws = adminInbox.ws = new WebSocket(wsProto + location.host + "/api/platform/telephony/inbox/ws?token=" + encodeURIComponent(d.token));
      ws.onmessage = function (ev) {
        try {
          var m = JSON.parse(ev.data);
          if (m.type === "snapshot" && m.ringing && m.ringing.length && !adminInbox.session) renderInboxDock(m.ringing[0]);
          else if (m.type === "incoming_call" && m.call && !adminInbox.session) renderInboxDock(m.call);
          else if (m.type === "incoming_handled" && adminInbox.current && adminInbox.current.id === m.id && !adminInbox.session) hideInboxDock();
        } catch (e) {}
      };
      ws.onclose = function () {
        adminInbox.ws = null;
        if (token && me) adminInbox.retry = setTimeout(startAdminInbox, 5000);
      };
    }).catch(function () {});
  }

  /** Phone calls: the platform's telephony provider (Twilio or SignalWire, saved encrypted; .env is the fallback) and
   *  its numbers. Businesses get a free number automatically when they turn calls on; here the admin moves, frees or
   *  keeps one (keeping it for the platform's own use, e.g. a support line on a SIP phone). How each business's calls
   *  are handled (ring plan, missed calls, call backs) is set by the business on its Phone number page. */
  function viewPhoneCalls(parts) {
    // five tabs: numbers, make a call, accounts & provider switch, transfers, call recording
    var TABS = [["numbers", "Numbers"], ["dialer", "Make a call"], ["account", "Accounts"], ["transfers", "Transfers"], ["recording", "Call recording"]];
    var tab = TABS.some(function (t) { return t[0] === (parts || [])[0]; }) ? parts[0] : null;
    var asked = !!tab, data = null;
    var kpis = h("div.kpis.pf-phone-kpis"), tabsBox = h("div.pf-phone-tabs");
    var boxes = { numbers: h("div", skForm(3)), dialer: h("div", skForm(2)), account: h("div", skForm(2)), transfers: h("div", skForm(2)), recording: h("div", skForm(2)) };
    main.appendChild(h("div.pf-phone", header("Phone calls", "The telephony provider behind every business's phone number, and which business has each number."),
      kpis, tabsBox, boxes.numbers, boxes.dialer, boxes.account, boxes.transfers, boxes.recording));
    function show(t, quiet) {
      tab = t;
      TABS.forEach(function (x) { boxes[x[0]].hidden = x[0] !== t; });
      clear(tabsBox);
      var broken = data && data.numbers ? data.numbers.filter(function (n) { return n.business && !n.connected; }).length : 0;
      tabsBox.appendChild(filterTabs(TABS.map(function (x) {
        return [x[0], x[1], x[0] === "numbers" && data && data.numbers ? data.numbers.length : null];
      }), t, function (v) { show(v); }));
      if (broken && t !== "numbers") tabsBox.appendChild(h("span.status-pill.warn", broken + (broken === 1 ? " number needs" : " numbers need") + " connecting"));
      if (!quiet) history.replaceState(null, "", "#/phone" + (t === "numbers" ? "" : "/" + t));
    }
    show(tab || "numbers", true);
    api("GET", "/api/platform/twilio").then(draw).catch(fail);
    recordingInto(boxes.recording);
    transfersInto(boxes.transfers);

    function providerLabel(p) { return p === "signalwire" ? "SignalWire" : "Twilio"; }
    function inUse(d) { return (d.enabled && d.enabled.length ? d.enabled : [d.provider || "twilio"]); }
    function inUseLabel(d) { return inUse(d).map(providerLabel).join(" and "); }

    function draw(d) {
      data = d;
      var nums = d.numbers || [], label = inUseLabel(d);
      var count = function (f) { return nums.filter(f).length; };
      var withBiz = count(function (n) { return n.business; }), kept = count(function (n) { return !n.business && n.kept; });
      var broken = count(function (n) { return n.business && !n.connected; });
      clear(kpis);
      kpis.hidden = !d.configured;
      if (d.configured) [["Numbers in " + label, nums.length, "phone", d.account_name ? "Account: " + d.account_name : "Connected"],
        ["With a business", withBiz, "org", broken ? broken + " not connected yet" : "All connected"],
        ["Free", nums.length - withBiz - kept, "plus", "For the next business"],
        ["Kept for us", kept, "tag", "Never given out"]].forEach(function (k) { kpis.appendChild(kpi(k[0], k[1], k[2], k[3])); });
      drawAccount(d); drawNumbers(d, broken); drawDialer(d);
      show(asked || d.configured ? tab : "account", true);      // nothing connected yet: start where it's connected
    }

    function drawAccount(d) {
      var box = boxes.account;
      clear(box);
      var active = d.provider || "twilio", activeName = providerLabel(active);
      var tw = (d.providers && d.providers.twilio) || d;
      var sw = (d.providers && d.providers.signalwire) || {};

      // 1. Providers in use: Twilio, SignalWire or both at once (both providers' credentials stay saved independently)
      var enabledNow = inUse(d), boxesOn = {};
      var useCard = h("section.card.stack");
      useCard.appendChild(h("div.spread",
        h("h2", "Providers in use"),
        h("span.status-pill." + (d.configured ? "ok" : "muted"), d.configured ? inUseLabel(d) : activeName + " (not connected)")));
      useCard.appendChild(h("p.muted.small",
        "Use one provider or both at the same time. Each number stays with the provider whose account it's in: that business's calls, " +
        "transfers, voicemail and call backs go through it. New numbers come from the default provider first, then from the other one."));
      var defSel = select([], active, { "aria-label": "Default provider" });
      var defWrap = field("Default provider", defSel, "New numbers come from here first. Your calls under Make a call go through the account the From number is in.");
      var optsRow = h("div.pf-switch", { role: "group", "aria-label": "Providers in use" }, [["twilio", "Twilio", tw], ["signalwire", "SignalWire", sw]].map(function (o) {
        var key = o[0], info = o[2], on = enabledNow.indexOf(key) >= 0;
        var cb = h("input", { type: "checkbox", value: key, checked: on, disabled: !info.configured && !on, onchange: sync });
        boxesOn[key] = cb;
        var n = info.businesses || 0;
        var desc = !info.configured ? "Not connected yet: connect it below"
          : (n ? n + (n === 1 ? " business has" : " businesses have") + " its numbers" : "Connected") + (on && key === active && enabledNow.length > 1 ? " · default" : "");
        return h("label.pf-opt" + (on ? ".on" : ""), cb, h("span", h("b", o[1]), h("small.muted", desc)));
      }));
      function chosen() { return ["twilio", "signalwire"].filter(function (k) { return boxesOn[k].checked; }); }
      function sync() {
        optsRow.querySelectorAll(".pf-opt").forEach(function (el) { el.classList.toggle("on", el.querySelector("input").checked); });
        var on = chosen(), keep = defSel.value;
        clear(defSel);
        on.forEach(function (k) { defSel.appendChild(h("option", { value: k }, providerLabel(k))); });
        defSel.value = on.indexOf(keep) >= 0 ? keep : on.indexOf(active) >= 0 ? active : (on[0] || "");
        defWrap.hidden = on.length < 2;
      }
      var saveUse = h("button.btn.primary", { type: "button", onclick: function () {
        var on = chosen();
        if (!on.length) return toast("Choose at least one provider", true);
        busy(saveUse, api("PUT", "/api/platform/telephony/providers", { enabled: on, default: defSel.value || on[0] }).then(function (d2) {
          if (d2) { toast(on.length > 1 ? "Using Twilio and SignalWire" : "Using " + providerLabel(on[0]) + " only"); draw(d2); }
        }));
      } }, "Save");
      useCard.appendChild(optsRow);
      useCard.appendChild(defWrap);
      useCard.appendChild(h("div.row.end", saveUse));
      sync();
      box.appendChild(useCard);

      // 2. Twilio account card
      var sid = input("text", tw.source === "saved" ? tw.account_sid : "", { placeholder: "AC…", autocomplete: "off", spellcheck: false });
      var tok = input("password", "", { placeholder: tw.source === "saved" ? "Saved (" + tw.token_hint + "). Leave empty to keep it" : "Auth Token", autocomplete: "new-password" });
      var twSave = h("button.btn.primary", { type: "submit" }, tw.source === "saved" ? "Check and save" : "Connect Twilio");
      var twStatus = tw.configured
        ? h("span.status-pill." + (enabledNow.indexOf("twilio") >= 0 ? "ok" : "muted"),
          (tw.source === "saved" ? (enabledNow.indexOf("twilio") < 0 ? "Connected" : enabledNow.length > 1 && active === "twilio" ? "In use (default)" : "In use")
            + (tw.account_name ? ": " + tw.account_name : "") : "Using the server's .env keys"))
        : h("span.status-pill.muted", "Not connected");
      box.appendChild(h("form.card.stack", { onsubmit: function (e) {
        e.preventDefault();
        busy(twSave, api("PUT", "/api/platform/twilio", { account_sid: sid.value.trim(), auth_token: tok.value.trim() }).then(function (d2) {
          toast("Twilio connected"); draw(d2); }));
      } },
        h("div.spread", h("h2", "Twilio account"), twStatus),
        h("p.muted.small", "From the Twilio console's home page (Account Info). The token is checked with Twilio, stored encrypted, and never shown again."),
        h("div.grid2", field("Account SID", sid), field("Auth Token", tok)),
        h("div.row.end",
          tw.source === "saved" ? h("button.btn", { type: "button", onclick: function (e) {
            var btn = e.currentTarget;
            confirmBox("Remove the Twilio account?", "Saved Twilio credentials will be cleared (falling back to .env if set).", "Remove", true)
              .then(function (ok) {
                if (ok) busy(btn, api("PUT", "/api/platform/twilio", { account_sid: "", auth_token: "" }).then(function (d2) { toast("Twilio removed"); draw(d2); }));
              });
          } }, "Remove") : null, twSave)));

      // 3. SignalWire account card (Compatibility API / LaML)
      var swSpace = input("text", sw.source === "saved" ? sw.space_url : "", { placeholder: "your-space.signalwire.com", autocomplete: "off", spellcheck: false });
      var swPid = input("text", sw.source === "saved" ? sw.project_id : "", { placeholder: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx", autocomplete: "off", spellcheck: false });
      var swTok = input("password", "", { placeholder: sw.source === "saved" ? "Saved (" + sw.token_hint + "). Leave empty to keep it" : "API Token", autocomplete: "new-password" });
      var swKey = input("password", "", { placeholder: sw.source === "saved" && sw.has_signing_key ? "Saved (" + sw.signing_key_hint + "). Leave empty to keep it" : "Webhook Signing Key", autocomplete: "new-password" });
      var swSave = h("button.btn.primary", { type: "submit" }, sw.source === "saved" ? "Check and save" : "Connect SignalWire");
      var swStatus = sw.configured
        ? h("span.status-pill." + (enabledNow.indexOf("signalwire") >= 0 ? "ok" : "muted"),
          (sw.source === "saved" ? (enabledNow.indexOf("signalwire") < 0 ? "Connected" : enabledNow.length > 1 && active === "signalwire" ? "In use (default)" : "In use")
            + (sw.account_name ? ": " + sw.account_name : "") : "Using the server's .env keys"))
        : h("span.status-pill.muted", "Not connected");
      box.appendChild(h("form.card.stack", { onsubmit: function (e) {
        e.preventDefault();
        busy(swSave, api("PUT", "/api/platform/signalwire", {
          space_url: swSpace.value.trim(), project_id: swPid.value.trim(),
          api_token: swTok.value.trim(), signing_key: swKey.value.trim()
        }).then(function (d2) { toast("SignalWire connected"); draw(d2); }));
      } },
        h("div.spread", h("h2", "SignalWire account (Compatibility API / LaML)"), swStatus),
        h("p.muted.small", "From your SignalWire Space Dashboard → API Credentials. Checked against the LaML Compatibility API, stored encrypted, and never shown again."),
        sw.configured && !sw.has_signing_key ? h("div.notice", icon("alert", 16),
          h("span", "Signing Key isn't set yet — incoming SignalWire webhooks will fail signature verification until you add it.")) : null,
        h("div.grid2",
          field("Space URL", swSpace, "Your Space hostname, e.g. acme.signalwire.com"),
          field("Project ID", swPid, "UUID from API Credentials"),
          field("API Token", swTok, "Used for REST API calls"),
          field("Signing Key", swKey, "Webhook Signing Key used to verify incoming webhooks")),
        h("div.row.end",
          sw.source === "saved" ? h("button.btn", { type: "button", onclick: function (e) {
            var btn = e.currentTarget;
            confirmBox("Remove the SignalWire account?", "Saved SignalWire credentials will be cleared (falling back to .env if set).", "Remove", true)
              .then(function (ok) {
                if (ok) busy(btn, api("PUT", "/api/platform/signalwire", { space_url: "", project_id: "", api_token: "", signing_key: "" }).then(function (d2) { toast("SignalWire removed"); draw(d2); }));
              });
          } }, "Remove") : null, swSave)));

      if (!d.configured) return;
      // the addresses the active provider calls, under the account they belong to
      var hook = function (label, url, help) {
        return h("div.pf-hook", h("div", h("b", label), h("div.small.muted", help)),
          h("div.row", { style: "flex-wrap:nowrap" }, input("text", url, { readonly: true, "aria-label": label, style: "flex:1;min-width:0" }), copyBtn(function () { return url; })));
      };
      enabledNow.forEach(function (p) {
        var v = (d.providers && d.providers[p]) || d, name = providerLabel(p);
        if (!v.configured) return;
        box.appendChild(h("section.card.stack",
          h("h2", "Webhooks (" + name + ")"),
          h("p.muted.small", "Set automatically when a number is given to a business. Only needed for a number you set up by hand: paste these into its Voice settings in " + name + "."),
          hook("A call comes in", v.webhook_url, "HTTP POST"),
          hook("Call status changes", v.status_callback_url, "HTTP POST")));
      });
    }

    function drawNumbers(d, broken) {
      var box = boxes.numbers;
      clear(box);
      var active = d.provider || "twilio", label = inUseLabel(d), both = inUse(d).length > 1;
      if (!d.configured) {
        return box.appendChild(h("section.card", emptyState("phone", "No " + label + " account yet", "Connect an account and its numbers show here.",
          h("button.btn.primary", { type: "button", onclick: function () { show("account"); } }, "Connect " + label))));
      }
      var nums = d.numbers;
      var card = h("section.card.table-card.pf-numbers");
      if (broken) card.appendChild(h("div.notice.pf-pad-notice", icon("alert", 16), h("span", broken + (broken === 1 ? " number is" : " numbers are") +
        " assigned to a business but calls don't reach this server yet. Press Connect on " + (broken === 1 ? "it" : "each") + ".")));
      if (nums === null) card.appendChild(h("p.bad-text.small.pf-pad", label + " didn't return the numbers. Check the account on the Accounts tab."));
      else if ((d.unreachable || []).length) card.appendChild(h("p.bad-text.small.pf-pad", d.unreachable.map(providerLabel).join(" and ") +
        " didn't return its numbers, so only the other account's are shown. Check it on the Accounts tab."));
      else if (!nums.length) card.appendChild(emptyState("phone", "No numbers yet", "Buy one in " + label + " and it shows here."));
      else {
        // the ones that need attention first, then those with a business, free ones, and those kept for us
        var rank = function (n) { return n.business ? (n.connected ? 1 : 0) : n.kept ? 3 : 2; };
        nums = nums.slice().sort(function (x, y) { return rank(x) - rank(y) || String(x.number).localeCompare(String(y.number)); });
        card.appendChild(table(["Number", "Status", "Who it answers for"], nums.map(function (n) {
          var KEEP = "__keep", was = n.business ? n.business.id : n.kept ? KEEP : "";
          var pick = select([["", "Free: for the next business"], [KEEP, "Kept for us: never given out"]].concat(
            d.businesses.map(function (b) { return [b.id, b.name || b.id]; })), was);
          var go = h("button.btn.sm", { type: "button", onclick: function (e) {
            var btn = e.currentTarget, v = pick.value, tid = v && v !== KEEP ? v : null;
            var send = function () {
              busy(btn, api("POST", "/api/platform/twilio/assign", { number: n.number, tenant_id: tid, keep: v === KEEP, provider: n.provider || "" }).then(function (d2) {
                toast(tid ? n.number + " now answers for " + pick.options[pick.selectedIndex].text : v === KEEP ? n.number + " kept for your own use" : n.number + " freed");
                draw(d2); }));
            };
            if (!(tid && n.elsewhere && !n.business)) return send();
            confirmBox("Take " + n.number + " over?", "Its calls go somewhere else in " + providerLabel(n.provider || active) + " right now (" + (n.voice_url || "a LaML/TwiML App or SIP trunk") +
              "). Giving it to a business points it at this server instead, and that setup stops getting its calls.", "Give it to the business", true)
              .then(function (ok) { if (ok) send(); });
          } }, n.business && !n.connected ? "Connect" : "Save");
          if (n.business && !n.connected) go.classList.add("primary");
          // [pill colour, pill, the line under it]
          var state = n.business ? (n.connected ? ["ok", "Connected", "Calls reach this server"]
              : ["warn", "Not connected", "Its calls don't come here yet"])
            : n.kept ? ["muted", "Kept for us", n.elsewhere ? "Its calls go elsewhere in " + providerLabel(n.provider || active) : "Never given out"]
            : n.elsewhere ? ["muted", "In use elsewhere", "Not given out automatically"]
            : ["info", "Free", "Next business in its country gets it"];
          return { cells: [
            h("div", h("b.mono", n.number), n.name && n.name !== n.number ? h("div.small.muted", n.name) : null,
              both && n.provider ? h("span.status-pill.muted", providerLabel(n.provider)) : null),
            h("div", h("span.status-pill." + state[0], state[1]), h("div.small.muted", state[2])),
            h("div.row.pf-assign", pick, go)] };
        })));
      }
      box.appendChild(card);
      box.appendChild(h("details.card.pf-help", h("summary", "How numbers are given out"),
        h("ul.small.muted",
          h("li", "Buy numbers in " + label + " and they show here straight away."),
          h("li", "A business gets a free number automatically when it turns on phone calls: +44 for UK businesses, +1 for US." +
            (both ? " It comes from " + providerLabel(active) + " (the default) first, then from the other account." : "")),
          h("li", "Here you can move a number to another business, free it, or keep it for your own use."),
          h("li", "A number whose calls already go somewhere else in " + label + " (a TwiML/LaML Bin, a SIP phone) is never given out automatically."))));
    }

    function drawDialer(d) {
      var box = boxes.dialer;
      clear(box);
      var label = inUseLabel(d), bothOn = inUse(d).length > 1;
      if (!d.configured) {
        return box.appendChild(h("section.card", emptyState("phone", "No " + label + " account yet", "Connect a telephony provider first before making outbound calls.",
          h("button.btn.primary", { type: "button", onclick: function () { show("account"); } }, "Open Accounts"))));
      }
      var lead = pendingDial; pendingDial = null;
      var nums = d.numbers || [];
      var MY_KEY = "va_admin_my_phone";
      var CUSTOM = "__custom";
      var fromOpts = nums.map(function (n) {
        var note = n.business ? " (" + (n.business.name || n.business.id) + ")" : n.kept ? " (Kept for us)" : "";
        return [n.number, n.number + note + (bothOn && n.provider ? " · " + providerLabel(n.provider) : "")];
      }).concat([[CUSTOM, "Enter another verified number\u2026"]]);
      var fromPick = select(fromOpts, nums.length ? nums[0].number : CUSTOM);
      var customFrom = input("tel", "", { placeholder: "+14409043909", autocomplete: "off" });
      var customProvider = bothOn ? select([["twilio", "Twilio"], ["signalwire", "SignalWire"]], d.provider || "twilio") : null;
      var customProviderWrap = bothOn ? field("Provider for this number", customProvider,
        "Choose the account that owns this custom From number. Twilio and SignalWire have separate international permissions.") : null;
      var customWrap = h("div", { hidden: fromPick.value !== CUSTOM, style: "margin-top:8px" }, customFrom, customProviderWrap);
      fromPick.addEventListener("change", function () { customWrap.hidden = fromPick.value !== CUSTOM; if (!customWrap.hidden) customFrom.focus(); });

      var toIn = input("tel", lead ? lead.to : "", { placeholder: "+12145550199", autocomplete: "off" });
      var myIn = input("tel", read(MY_KEY) || "", { placeholder: "+12145550100", autocomplete: "tel" });
      var mode = "browser";
      var myWrap = field("Your phone number (rings you first)", myIn, "Must be a full E.164 number, e.g. +1... or +44...");
      myWrap.hidden = true;

      var modeGroup = h("div.pf-switch", { role: "radiogroup", "aria-label": "Call method" }, [
        ["browser", "From this browser", "Use your computer's microphone and speakers"],
        ["phone", "Via my phone", "Rings your phone first, then dials the destination"]
      ].map(function (o) {
        var r = h("input", { type: "radio", name: "pf-dial-mode", value: o[0], checked: o[0] === mode, onchange: function () {
          mode = o[0];
          myWrap.hidden = mode !== "phone";
          modeGroup.querySelectorAll(".pf-opt").forEach(function (el) { el.classList.toggle("on", el.querySelector("input").checked); });
        } });
        return h("label.pf-opt" + (o[0] === mode ? ".on" : ""), r, h("span", h("b", o[1]), h("small.muted", o[2])));
      }));

      var callBtn = h("button.btn.primary", { type: "submit" }, icon("phone", 16), " Start call");
      var liveBox = h("section.card.stack", { hidden: true });
      var histBox = h("section.card.table-card", h("div.pf-pad", h("span.muted.small", "Loading recent calls\u2026")));

      var timer = null;
      var session = createCallSession(function (c, ended) {
        renderLive(c);
        if (ended) {
          clearInterval(timer); timer = null;
          callBtn.disabled = false;
          loadHistory();
        }
      });
      var st = session.st;
      cleanups.push(function () {
        clearInterval(timer); timer = null;
        if (st.active && !isCallEnded(st.active.status) && st.ws && st.ws.readyState === 1) {
          try { st.ws.send(JSON.stringify({ type: "hangup" })); } catch (e) {}
        }
        session.cleanup();
      });

      function renderLive(c) {
        if (!c) { liveBox.hidden = true; return; }
        liveBox.hidden = false;
        clear(liveBox);
        var ended = isCallEnded(c.status);
        var pillCls = c.status === "connected" ? "ok" : ended ? "muted" : "info";
        var statusTxt = c.status === "connected" ? "Connected" : c.status === "ringing" ? "Ringing\u2026"
          : c.status === "dialing_callee" ? "Connecting to destination\u2026" : humanise(c.status);
        var timerEl = h("b.mono", "0:00");
        if (c.status === "connected" && !st.connectedAt) st.connectedAt = Date.now();
        function tick() {
          if (!st.connectedAt) return;
          var s = Math.max(0, Math.floor((Date.now() - st.connectedAt) / 1000));
          timerEl.textContent = Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" : "") + (s % 60);
        }
        tick();
        if (c.status === "connected" && !timer) timer = setInterval(tick, 500);
        var muteBtn = c.mode === "browser" && !ended ? h("button.btn", { type: "button", onclick: function () {
          st.muted = !st.muted;
          muteBtn.textContent = st.muted ? "Unmute" : "Mute";
        } }, st.muted ? "Unmute" : "Mute") : null;
        var hangBtn = !ended ? h("button.btn.danger", { type: "button", onclick: function () {
          hangBtn.disabled = true;
          clearInterval(timer); timer = null;
          session.hangup().then(function (c2) {
            callBtn.disabled = false;
            if (c2) renderLive(c2);
            loadHistory();
          }).catch(fail);
        } }, "Hang up") : h("button.btn", { type: "button", onclick: function () { liveBox.hidden = true; } }, "Dismiss");

        liveBox.appendChild(h("div.spread",
          h("div", h("h2", "Active call"), h("div.small.muted", "From ", h("b.mono", c.from_number), " \u2192 ", h("b.mono", c.to_number), " (" + providerLabel(c.provider) + ")")),
          h("div.row", h("span.status-pill." + pillCls, statusTxt), c.status === "connected" ? timerEl : null, muteBtn, hangBtn)));
      }

      function loadHistory() {
        api("GET", "/api/platform/telephony/calls").then(function (res) {
          clear(histBox);
          var calls = (res && res.calls) || [];
          if (!calls.length) return histBox.appendChild(h("div.pf-pad", h("h3", "Recent admin calls"), h("p.muted.small", "No admin calls yet in this server session.")));
          histBox.appendChild(h("div.pf-pad", h("h3", { style: "margin:0" }, "Recent admin calls")));
          histBox.appendChild(table(["Direction", "From", "To", "Method", "Status", "When", ""], calls.map(function (c) {
            var dir = c.direction === "inbound" ? "Inbound" : "Outbound";
            var redialTo = c.direction === "inbound" ? c.from_number : c.to_number;
            var redialFrom = c.direction === "inbound" ? c.to_number : c.from_number;
            var detailsBtn = (c.has_recording || c.strategy || c.transcript || c.analysis_status === "processing")
              ? h("button.btn.sm", { type: "button", onclick: function () {
                var box = h("div.stack");
                function drawModal(item) {
                  clear(box).appendChild(renderCallInsightCard(item, { onReload: function (upd) { drawModal(upd); loadHistory(); } }));
                }
                drawModal(c);
                dialog("Call recording & AI insights", box, [["Close", "primary", function (cl) { cl(); }]]);
              } }, "Details") : null;
            return { cells: [
              h("span.small", dir),
              h("span.mono", c.from_number),
              h("span.mono", c.to_number),
              c.mode === "phone" ? "Via phone" : "Browser",
              h("span.status-pill." + (c.status === "connected" ? "ok" : c.status === "ringing" ? "info" : c.status === "failed" ? "bad" : "muted"), humanise(c.status)),
              h("span.small.muted", ago(new Date(c.created_at * 1000).toISOString())),
              h("div.row", { style: "gap:6px;flex-wrap:nowrap" }, detailsBtn, h("button.btn.sm", { type: "button", onclick: function () {
                if ([].slice.call(fromPick.options).some(function (o) { return o.value === redialFrom; })) {
                  fromPick.value = redialFrom; customWrap.hidden = true;
                } else {
                  fromPick.value = CUSTOM; customFrom.value = redialFrom; customWrap.hidden = false;
                }
                toIn.value = redialTo;
                toIn.focus();
              } }, "Use numbers"))
            ] };
          })));
        }).catch(function () {});
      }

      box.appendChild(h("form.card.stack", { onsubmit: function (e) {
        e.preventDefault();
        var fromNum = (fromPick.value === CUSTOM ? customFrom.value : fromPick.value).trim();
        var toNum = toIn.value.trim();
        var myNum = myIn.value.trim();
        if (!fromNum || !toNum) return toast("Enter both a From number and a To number", true);
        if (mode === "phone") {
          if (!myNum) return toast("Enter your phone number so we can ring you first", true);
          store(MY_KEY, myNum);
        }
        clearInterval(timer); timer = null;
        session.cleanup();
        callBtn.disabled = true;
        var fromRow = nums.filter(function (n) { return n.number === fromNum; })[0];
        var requestedProvider = fromRow && fromRow.provider ? fromRow.provider
          : (bothOn && fromPick.value === CUSTOM ? customProvider.value : "");
        api("POST", "/api/platform/telephony/call", {
          from_number: fromNum, to_number: toNum, mode: mode, my_number: myNum,
          provider: requestedProvider,
          contact_email: lead && lead.email ? lead.email : "",
          contact_name: lead && lead.name ? lead.name : "",
          business: lead && lead.company ? lead.company : ""
        })
          .then(function (c) {
            st.active = c;
            renderLive(c);
            loadHistory();
            if (mode === "browser") {
              return session.connectAudio(c, true).catch(function (err) {
                fail(err);
                session.hangup().catch(function () {});
                callBtn.disabled = false;
              });
            }
            session.startPoll(c);
          }).catch(function (err) {
            callBtn.disabled = false;
            fail(err);
          });
      } },
        h("div.spread",
          h("h2", "Make an outbound call"),
          h("span.status-pill.ok", "Using " + label)),
        lead ? h("div.notice", icon("phone", 16),
          h("span", "Calling ", h("b", lead.name), lead.company && lead.company !== lead.name ? " (" + lead.company + ")" : "", " · ",
            h("a", { href: "#/email/contacts" }, "Back to Contacts"))) : null,
        h("p.muted.small", "Place a call using any number in your " + label + " account (or another verified Caller ID) directly from your browser or by bridging to your phone."),
        h("div.grid2",
          field("From number (Caller ID)", h("div", fromPick, customWrap), "The number the recipient sees on their screen"),
          field("To number", toIn, "Full number with country code, e.g. +14405550199")),
        field("How to connect", modeGroup),
        myWrap,
        h("div.row.end", callBtn)));
      box.appendChild(liveBox);
      box.appendChild(histBox);
      loadHistory();
    }
  }

  /** File storage: where public files (images in emails) are kept: this server's disk, Cloudflare R2, or Amazon S3
   *  (or another S3-compatible service through its endpoint). Both stores' details are saved (secrets encrypted) and
   *  switching checks the chosen one end to end first (app/services/storage_admin.py). */
  /** Storage: where files are kept, and the backups of all the data, as two tabs of one page. */
  function viewStorage(parts, startTab) {
    var boxes = { files: h("div", skForm(3)), backups: h("div", skForm(2)) };
    var about = { files: "Where images in emails are kept. Switching only changes where new files go: files already uploaded stay where they are.",
      backups: "Download a copy of all the data, or restore one. Use it to move to a new server too." };
    var lead = h("p.muted.small");
    var tabs = h("div.seg", { role: "group", "aria-label": "What to show" }, [["files", "File storage"], ["backups", "Backups"]].map(function (o) {
      return h("button", { type: "button", "data-v": o[0], onclick: function () { show(o[0]); } }, o[1]);
    }));
    function show(tab) {
      tabs.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.v === tab)); });
      boxes.files.hidden = tab !== "files"; boxes.backups.hidden = tab !== "backups";
      lead.textContent = about[tab];
    }
    main.appendChild(h("div", header("Storage", "Where files are kept, and backups of all the data."),
      h("div.stack", { style: "margin-bottom:14px" }, tabs, lead), boxes.files, boxes.backups));
    show(startTab === "backups" ? "backups" : "files");
    storageInto(boxes.files);
    backupsInto(boxes.backups);
  }

  function storageInto(box) {
    api("GET", "/api/platform/storage").then(draw).catch(fail);
    function draw(d) {
      clear(box);
      var choice = d.chosen || d.active, forms = {}, cards = {};
      var DEFS = {
        r2: [["account_id", "Account ID", "32 letters and digits", "Cloudflare → R2 → Overview"],
          ["bucket", "Bucket", "reyoz-media"],
          ["access_key_id", "Access key ID", "", "R2 → Manage API tokens → Object Read & Write, this bucket only"],
          ["secret_access_key", "Secret access key"],
          ["public_url", "Public address", "https://media.example.com", "The bucket's custom domain (best for email) or its r2.dev address"]],
        s3: [["region", "Region", "eu-west-2", "Where the bucket is, e.g. eu-west-2 (London) or us-east-1"],
          ["bucket", "Bucket", "reyoz-media"],
          ["access_key_id", "Access key ID", "AKIA…", "An IAM user that may put, get and delete objects in this bucket"],
          ["secret_access_key", "Secret access key"],
          ["public_url", "Public address (optional)", "https://media.example.com", "Leave empty to use the bucket's own address, or use a CloudFront address"],
          ["endpoint", "Endpoint (only for other S3 services)", "https://s3.example.com", "Empty for Amazon S3. Fill in for MinIO, Wasabi, Backblaze B2 and similar"]]
      };
      function storeCard(p, title, help) {
        var v = d.providers[p], inputs = {};
        DEFS[p].forEach(function (f) {
          inputs[f[0]] = f[0] === "secret_access_key"
            ? input("password", "", { placeholder: v.secret_hint ? "Saved (" + v.secret_hint + "). Leave empty to keep it" : "", autocomplete: "new-password" })
            : input("text", v[f[0]] || "", { placeholder: f[2] || "", spellcheck: false, autocomplete: "off" });
        });
        forms[p] = inputs;
        var pill = v.complete ? h("span.status-pill." + (d.active === p ? "ok" : "muted"), d.active === p ? "In use" : "Ready") : h("span.status-pill.muted", "Not set up");
        return (cards[p] = h("section.card.stack", { hidden: choice !== p },
          h("div.spread", h("h2", title), pill),
          h("p.muted.small", help),
          h("div.grid2", DEFS[p].map(function (f) { return field(f[1], inputs[f[0]], f[3]); })),
          v.from_env.length ? h("p.small.muted", "Now coming from the server's .env: " + v.from_env.map(humanise).join(", ") + ". Saving here takes over.") : null,
          v.complete ? h("div.row.end", h("button.btn.sm", { type: "button", onclick: function (e) {
            busy(e.currentTarget, api("POST", "/api/platform/storage/test/" + p).then(function (r) { toast(r.message, !r.ok); }));
          } }, "Test the saved details")) : null));
      }
      var OPTS = [["disk", "This server", "Images stay on the server with a copy in the database. Fine to start with."],
        ["r2", "Cloudflare R2", "10 GB free, no charge for downloads."],
        ["s3", "Amazon S3", "Or any S3-compatible service through its endpoint."]];
      var save = h("button.btn.primary", { type: "button", onclick: function () {
        var body = { active: choice, r2: {}, s3: {} };
        ["r2", "s3"].forEach(function (p) { Object.keys(forms[p]).forEach(function (k) { body[p][k] = forms[p][k].value.trim(); }); });
        busy(save, api("PUT", "/api/platform/storage", body).then(function (d2) {
          var where = choice === "disk" ? "this server" : d2.names[choice], e = d2.existing || {};
          var away = (e.disk || 0) + (e.r2 || 0) + (e.s3 || 0) - (e[choice] || 0);
          toast((choice === "disk" ? "New images are kept on this server" : "Checked: new images now go to " + where) +
            (away ? ". " + away + " image" + (away === 1 ? " is" : "s are") + " still where they were: move them below if you like" : ""));
          draw(d2);
        }));
      } }, "Check and save");
      box.appendChild(h("section.card",
        h("h2", { style: "margin-top:0" }, "Where new files go"),
        h("p.small.muted", "Pick a store and save. R2 and S3 are checked first (upload, load from the public address, delete), so a mistake never switches you over. Both stores' details are kept, so you can switch back at any time."),
        h("div.pf-switch", { role: "radiogroup", "aria-label": "File storage" }, OPTS.map(function (o) {
          var lab = h("label.pf-opt" + (choice === o[0] ? ".on" : ""),
            h("input", { type: "radio", name: "pf-storage", checked: choice === o[0], onchange: function () {
              choice = o[0];
              box.querySelectorAll(".pf-switch .pf-opt").forEach(function (x) { x.classList.remove("on"); });
              lab.classList.add("on");
              cards.r2.hidden = choice !== "r2"; cards.s3.hidden = choice !== "s3";
            } }),
            h("span", h("b", o[1]), h("small.muted", d.active === o[0] ? "In use" : o[2])));
          return lab;
        })),
        d.chosen && d.chosen !== d.active ? h("p.small.warn-text", d.names[d.chosen] + " is chosen but its details are incomplete, so files are kept on this server.") : null));
      box.appendChild(movedCard(d, function (d2) { clear(box); draw(d2); }));
      box.appendChild(storeCard("r2", "Cloudflare R2", "R2 → Create bucket. Then the bucket → Settings → Public access: connect a custom domain such as media.yourdomain.com (spam filters trust it more than r2.dev)."));
      box.appendChild(storeCard("s3", "Amazon S3", "S3 → Create bucket. Images in emails must load for anyone: allow public reads of the bucket with a bucket policy, or put CloudFront in front of it and use that address."));
      box.appendChild(h("div.sticky-save", h("span.muted.small", "Secret keys are stored encrypted and never shown again."), save));
    }
  }

  /** "Files already uploaded" on File storage: where the images emails point at are now, and the optional move into
   *  the store in use (copies; the originals stay, so emails already sent keep their images). */
  function movedCard(d, redraw) {
    var e = d.existing || { disk: 0, r2: 0, s3: 0 }, act = d.active, where = act === "disk" ? "this server" : d.names[act];
    var total = e.disk + e.r2 + e.s3, away = total - (e[act] || 0);
    var parts = [["disk", "this server"], ["r2", "Cloudflare R2"], ["s3", "Amazon S3"]].filter(function (x) { return e[x[0]]; })
      .map(function (x) { return e[x[0]] + " on " + x[1]; });
    var btn = h("button.btn.sm", { type: "button", onclick: function () {
      ask({ title: "Move " + away + " image" + (away === 1 ? "" : "s") + " to " + where + "?", icon: "swap", ok: "Move them",
        text: "Each image that's somewhere else is copied to " + where + ", and your email templates, campaigns and messages are updated to use the copies.",
        note: "The originals stay where they are, so emails already sent keep showing their images.",
        action: function () {
          return api("POST", "/api/platform/storage/move").then(function (r) {
            toast(r.moved + " of " + r.found + " moved to " + where + (r.failed.length ? ". Not moved: " + r.failed.join("; ") : ""), !!r.failed.length);
            return api("GET", "/api/platform/storage").then(redraw);
          });
        } });
    } }, icon("swap", 14), "Move them to " + where);
    return h("section.card.stack",
      h("div.spread", h("h2", "Files already uploaded"), away ? btn : null),
      h("p.small.muted", total ? "Images your emails use: " + parts.join(" · ") + "." : "No images in your emails yet."),
      total ? h("p.small" + (away ? ".muted" : ".ok-text"), away
        ? "Switching doesn't move them: they keep working where they are. Moving is optional: it copies them to " + where + " and points your emails at the copies."
        : "All of them are on " + where + ".") : null);
  }

  /** Transfers, on the Phone calls page (app/transfers.py): may assistants put callers through to the business's team? Off here is off for
   *  every business at once (e.g. while Twilio won't let calls go out); each plan also has it as a feature ("Transfer calls to the team"),
   *  and one business can have it added or removed with its overrides. Off, the assistant is AI only: it never offers or tries a transfer,
   *  and a caller who asks for a person is promised a call back. */
  function transfersInto(box) {
    api("GET", "/api/platform/transfers").then(draw).catch(function () {
      clear(box); box.appendChild(h("section.card.stack", h("h2", "Transfers"), h("p.bad-text.small", "Couldn't load the transfer settings. Reload the page to try again.")));
    });
    function draw(d) {
      clear(box);
      var on = d.settings.enabled;
      var sw = switchEl("Assistants can put callers through to the team", on, function (e) {
        var want = e.currentTarget.checked, input = e.currentTarget;
        input.checked = !want;                                   // until confirmed and saved
        ask(want ? { title: "Turn transfers back on?", icon: "phone", ok: "Turn on",
            text: "Assistants on plans with \u201c" + d.label + "\u201d ring the team again when a caller asks for a person, or when a forwarding rule says so." }
          : { title: "Turn transfers off for everyone?", tone: "danger", icon: "alert", ok: "Turn off",
            text: "No assistant will ring the team, transfer a phone call or offer \u201cCall the team\u201d. A caller who asks for a person is told the team will call back, and their details are taken.",
            note: "Use this while calls can't go out (for example while Twilio holds them). Chat hand-overs still work." }
        ).then(function (ok) {
          if (!ok) return;
          api("PUT", "/api/platform/transfers", { enabled: want }).then(function (d2) {
            toast(want ? "Transfers are on" : "Transfers are off: assistants take details for a call back"); draw(d2);
          }).catch(fail);
        });
      });
      var withIt = d.plans.filter(function (p) { return p.on; }), without = d.plans.filter(function (p) { return !p.on; });
      var names = function (list) { return list.length ? list.map(function (p) { return p.name + (p.custom ? " (custom)" : ""); }).join(", ") : "None"; };
      box.appendChild(h("section.card.stack",
        h("div.spread", h("h2", "Transfers to a person"), h("span.status-pill." + (on ? "ok" : "warn"), on ? "On" : "Off for everyone")),
        h("p.muted.small", on ? "An assistant can ring the team, transfer a phone call or offer \u201cCall the team\u201d in the chat, when its business\u2019s plan includes \u201c" + d.label + "\u201d and the forwarding rules say so."
          : "No assistant puts anyone through right now. Asked for a person, it says the team will call back and takes the details. Chat hand-overs still work."),
        sw));
      box.appendChild(h("section.card.stack",
        h("h2", "By plan"),
        h("p.muted.small", "A plan without \u201c" + d.label + "\u201d is an AI-only receptionist: it answers, books and takes details, and never transfers. Tick or untick it on each plan in Plans; for one business, add or remove it with that business\u2019s overrides."),
        h("div.pf-facts",
          h("div.pf-fact", h("span.small.muted", "Can transfer"), h("b", String(withIt.length)), h("span.small.muted", names(withIt))),
          h("div.pf-fact", h("span.small.muted", "AI only"), h("b", String(without.length)), h("span.small.muted", names(without)))),
        h("div.row", h("a.btn.sm", { href: "#/plans" }, "Open Plans"))));
    }
  }

  /** Call recording, on the Phone calls page (app/voice/recording.py): every browser and phone call is recorded (businesses agree to it in the
   *  Terms and Privacy Policy at sign-up). Here: the notice Twilio says to phone callers first, and how long to keep them. */
  function recordingInto(box) {
    api("GET", "/api/platform/recording").then(draw).catch(function () {
      clear(box); box.appendChild(h("section.card.stack", h("h2", "Call recording"), h("p.bad-text.small", "Couldn't load the recording settings. Reload the page to try again.")));
    });
    function draw(d) {
      clear(box);
      var s = d.settings;
      var on = switchEl("Say the notice to phone callers before the assistant answers", s.phone_notice);
      var text = input("text", s.notice_text, { maxlength: 200, placeholder: d.default_notice });
      var keep = input("number", s.retention_days, { min: 0, max: 3650 });
      var save = h("button.btn.primary", { type: "button", onclick: function () {
        busy(save, api("PUT", "/api/platform/recording", { phone_notice: on.querySelector("input").checked, notice_text: text.value,
          retention_days: parseInt(keep.value, 10) || 0 }).then(function (d2) { toast("Recording settings saved"); draw(d2); }));
      } }, "Save recording settings");
      var fact = function (label, value, tone, help) {
        return h("div.pf-fact", h("span.small.muted", label), h("b" + (tone ? "." + tone : ""), value), help ? h("span.small.muted", help) : null);
      };
      box.appendChild(h("section.card.stack",
        h("div.spread", h("h2", "Recording"), h("span.status-pill.ok", "Every call is recorded")),
        h("p.muted.small", "Browser and phone calls are recorded, to investigate problems and refine the assistant. Each business plays its own on its Calls page."),
        h("div.pf-facts",
          fact("Recorded so far", d.recorded_calls + (d.recorded_calls === 1 ? " call" : " calls")),
          fact("Kept for", s.retention_days ? s.retention_days + " days" : "Forever"),
          d.r2_bucket ? fact("Copy off the server", d.r2_waiting ? d.r2_waiting + " waiting" : "All copied", d.r2_waiting ? "warn-text" : "ok-text", "R2 bucket " + d.r2_bucket)
            : fact("Copy off the server", "Not set up", "warn-text", "Set RECORDINGS_R2_BUCKET and its keys on the server"))));
      box.appendChild(h("section.card.stack",
        h("h2", "Notice to callers"),
        on,
        field("The notice", text, "Said by Twilio before the call reaches the assistant (or voicemail). {business_name} becomes the business's name."),
        h("p.small.muted", "Browser calls have no spoken notice: businesses agree at sign-up (the Terms and Privacy Policy say calls are recorded).")));
      box.appendChild(h("section.card.stack",
        h("h2", "Keeping recordings"),
        h("div.pf-days", field("Keep recordings for (days)", keep, "0 = keep them forever")),
        h("p.small.muted", "Saved after each call (caller on the left, assistant on the right), erased with the business, and left out of the emailed backup. Recording costs the live call nothing.")));
      box.appendChild(h("div.row.end.pf-phone-save", save));
    }
  }

  /** Lead clean-up, a tab of Assistant (app/brain/lead_quality.py): leads saved with something that isn't a detail ("Like" as a name, "8"
   *  as a number). Shown first, changed only when you apply; the details from before stay on each lead. */
  function leadCleanupInto(box, oncount) {
    api("GET", "/api/platform/lead-cleanup").then(draw).catch(fail);
    function show(v) { return v == null ? "(removed)" : String(v); }
    function when(t) { var d = new Date(String(t || "").replace(" ", "T")); return isNaN(d) ? "" : d.toLocaleString(); }
    function draw(d) {
      clear(box);
      if (oncount) oncount(d.leads.length);
      if (!d.leads.length) {
        box.appendChild(h("section.card", emptyState("check", "Nothing to clean up", "Every lead's name, number and email look right.")));
        return;
      }
      var apply = h("button.btn.primary", { type: "button", onclick: function () {
        ask({ title: "Clean up " + d.leads.length + " lead" + (d.leads.length === 1 ? "" : "s") + "?", ok: "Clean them up",
          text: "Each change below is made. The details from before are kept on each lead, so nothing is lost."
        }).then(function (ok) {
          if (!ok) return;
          busy(apply, api("POST", "/api/platform/lead-cleanup", { lead_ids: d.leads.map(function (l) { return l.lead_id; }) })
            .then(function (d2) { toast(d2.cleaned + " lead" + (d2.cleaned === 1 ? "" : "s") + " cleaned up"); draw(d2); }));
        });
      } }, "Clean up " + d.leads.length + " lead" + (d.leads.length === 1 ? "" : "s"));
      box.appendChild(h("section.card.stack",
        h("div.spread", h("p.small", { style: "margin:0" }, d.leads.length + " lead" + (d.leads.length === 1 ? " has" : "s have") + " details that will change. Nothing changes until you click the button."), apply),
        h("div.table-wrap", h("table.dt",
          h("thead", h("tr", h("th", "Business"), h("th", "Saved"), h("th", "Detail"), h("th", "Now"), h("th", "After"))),
          h("tbody", d.leads.map(function (l) {
            return l.changes.map(function (c, i) {
              return h("tr", i ? h("td") : h("td", l.business || l.tenant_id), i ? h("td") : h("td.small", when(l.created_at)),
                h("td", c.field.replace(/_/g, " ")), h("td", h("code", show(c.before))), h("td", h("code", show(c.after))));
            });
          }))))));
    }
  }

  /** Business categories (app/business_categories.py): the kinds of business on the platform, and the questions the
   *  chat widget suggests for each. A business's category is set on its page (Businesses -> a business -> Chat widget). */
  function viewCategories() {
    var box = h("div", skForm(2));
    main.appendChild(h("div", header("Business categories", "The kinds of business on the platform, and the questions their chat widget suggests to visitors."), box));
    api("GET", "/api/platform/categories").then(draw).catch(fail);
    function draw(d) {
      clear(box);
      var items = d.items.map(function (c) { return { key: c.key, name: c.name, questions: c.questions.slice() }; });
      var def = d.default, list = h("div.stack");
      function drawItems() {
        clear(list);
        items.forEach(function (c, i) {
          var name = input("text", c.name, { maxlength: d.name_chars, placeholder: "e.g. Plumbers", "aria-label": "Category name" });
          name.addEventListener("input", function () { c.name = name.value; });
          var qs = h("textarea", { rows: Math.max(3, c.questions.length + 1), maxlength: (d.question_chars + 1) * d.max_questions,
            "aria-label": "Widget questions for " + (c.name || "this category") }, c.questions.join("\n"));
          qs.addEventListener("input", function () { c.questions = qs.value.split("\n").map(function (x) { return x.trim(); }).filter(Boolean); });
          var isDef = h("label.row", { style: "gap:6px;align-items:center" },
            h("input", { type: "radio", name: "cat-default", checked: c.key ? c.key === def : false, onchange: function () { def = c.key || ("new:" + i); } }),
            h("span.small", "Default for new businesses"));
          var used = c.key ? (d.in_use[c.key] || 0) : 0;
          var remove = h("button.btn.sm.danger", { type: "button", disabled: items.length < 2, onclick: function () {
            if (used) {
              ask({ title: "Remove \u201c" + c.name + "\u201d?", tone: "warn", ok: "Remove",
                text: used + (used === 1 ? " business is" : " businesses are") + " in it. They'll use the default category's questions until you give them another one."
              }).then(function (ok) { if (ok) { items.splice(i, 1); drawItems(); } });
            } else { items.splice(i, 1); drawItems(); }
          } }, "Remove");
          list.appendChild(h("section.card.stack",
            field("Name", name),
            field("Questions the widget suggests", qs, "One a line, up to " + d.max_questions + ", " + d.question_chars + " characters each. Shown as buttons when a visitor opens the chat. {business_name} becomes the business's name; {v_quote} says \u201cquote\u201d or \u201cestimate\u201d for their country."),
            // every card ends the same way: the default choice on the left; how many use it, then Remove, on the right
            h("div.spread.pf-cat-foot", isDef,
              h("div.row", { style: "gap:12px;align-items:center" },
                h("span.small.muted", c.key ? used + (used === 1 ? " business" : " businesses") : "New"), remove))));
        });
      }
      drawItems();
      var add = h("button.btn", { type: "button", onclick: function () {
        items.push({ key: "", name: "", questions: [] }); drawItems();
        var ins = list.querySelectorAll("input[type=text]"); if (ins.length) ins[ins.length - 1].focus();
      } }, "Add a category");
      var save = h("button.btn.primary", { type: "button", onclick: function () {
        var payload = items.map(function (c) { return { key: c.key, name: c.name, questions: c.questions }; });
        var dk = def;
        if (String(dk).indexOf("new:") === 0) { var idx = +dk.slice(4); dk = null; payload.unshift(payload.splice(idx, 1)[0]); }
        busy(save, api("PUT", "/api/platform/categories", { items: payload, default: dk }).then(function (d2) {
          toast("Saved. Websites show the new questions on the next page load."); draw(d2);
        }));
      } }, "Save");
      box.appendChild(h("p.small.muted", "Each business uses its category's questions. Set a business's category on its page (Businesses \u2192 the business \u2192 Chat widget). Businesses without one use the default."));
      box.appendChild(list);
      box.appendChild(h("div.spread", { style: "margin-top:14px" }, add, save));
    }
  }

  /** Voice calls (app/voice/call_settings.py), for every business: what the assistant does when the caller goes quiet,
   *  and how it says words its voice gets wrong ("SaaS" -> "sass"). Changes reach live calls within 15 seconds. */
  function viewVoiceCalls() {
    var box = h("div", skForm(2));
    main.appendChild(h("div", header("Voice calls", "For every business's browser and phone calls: what happens when the caller goes quiet, and how words are said."), box));
    api("GET", "/api/platform/voice-calls").then(draw).catch(fail);
    function draw(d) {
      clear(box);
      var s = d.settings, L = d.limits;
      var first = input("number", s.silence_first_s, { min: L.silence_first_s[0], max: L.silence_first_s[1] });
      var between = input("number", s.silence_between_s, { min: L.silence_between_s[0], max: L.silence_between_s[1] });
      var checks = input("number", s.silence_checks, { min: L.silence_checks[0], max: L.silence_checks[1] });
      var prompts = h("textarea", { rows: 4, maxlength: 1100 }, (s.silence_prompts || []).join("\n"));
      var bye = h("textarea", { rows: 2, maxlength: 300 }, s.silence_goodbye);
      var summary = h("p.small.muted");
      function sum() {
        var f = parseInt(first.value, 10) || 0, b = parseInt(between.value, 10) || 0, n = parseInt(checks.value, 10) || 0;
        summary.textContent = "After " + f + " s of silence it checks in, up to " + n + (n === 1 ? " time" : " times") + ", " + b +
          " s apart. If the caller still says nothing " + b + " s after the last one, it says the goodbye and ends the call (about " +
          (f + b * n) + " s of silence in all, plus the time the lines take to say). Any sound from the caller starts the count again.";
      }
      [first, between, checks].forEach(function (el) { el.addEventListener("input", sum); });
      sum();

      var rows = (s.pronunciations || []).map(function (p) { return { word: p.word, say: p.say }; });
      var list = h("div.stack");
      function drawRows() {
        clear(list);
        if (!rows.length) list.appendChild(h("p.small.muted", "No pronunciations: every word is said as the voice reads it."));
        rows.forEach(function (r, i) {
          var w = input("text", r.word, { maxlength: 40, placeholder: "Written", "aria-label": "Word as written" });
          var sy = input("text", r.say, { maxlength: 80, placeholder: "Said as", "aria-label": "How to say it" });
          w.addEventListener("input", function () { r.word = w.value; });
          sy.addEventListener("input", function () { r.say = sy.value; });
          list.appendChild(h("div.row", { style: "gap:8px;align-items:center" }, h("div", { style: "flex:1" }, w), h("span.muted", "→"),
            h("div", { style: "flex:1" }, sy),
            h("button.btn.sm", { type: "button", "aria-label": "Remove " + (r.word || "this one"), onclick: function () { rows.splice(i, 1); drawRows(); } }, "Remove")));
        });
      }
      drawRows();
      var add = h("button.btn.sm", { type: "button", onclick: function () {
        if (rows.length >= d.max_pronunciations) return toast("Up to " + d.max_pronunciations);
        rows.push({ word: "", say: "" }); drawRows();
        var ins = list.querySelectorAll("input"); if (ins.length > 1) ins[ins.length - 2].focus();
      } }, "Add a word");

      var tryText = input("text", "We're a SaaS company, open 24/7.", { maxlength: 500 });
      var tryOut = h("p.small");
      var tryBtn = h("button.btn.sm", { type: "button", onclick: function () {
        busy(tryBtn, api("POST", "/api/platform/voice-calls/preview", { text: tryText.value }).then(function (r) { tryOut.textContent = "Said as: " + r.spoken; }));
      } }, "Check");

      var save = h("button.btn.primary", { type: "button", onclick: function () {
        busy(save, api("PUT", "/api/platform/voice-calls", {
          silence_first_s: parseInt(first.value, 10), silence_between_s: parseInt(between.value, 10), silence_checks: parseInt(checks.value, 10),
          silence_prompts: prompts.value.split("\n").map(function (x) { return x.trim(); }).filter(Boolean),
          silence_goodbye: bye.value,
          pronunciations: rows.filter(function (r) { return r.word.trim() && r.say.trim(); })
        }).then(function (d2) { toast("Saved. Live calls use it within 15 seconds."); draw(d2); }));
      } }, "Save");

      box.appendChild(h("section.card.stack", h("h2", "When the caller goes quiet"),
        h("div.row", { style: "gap:12px;flex-wrap:wrap" },
          field("First check-in after (seconds)", first, L.silence_first_s[0] + " to " + L.silence_first_s[1]),
          field("Then every (seconds)", between, L.silence_between_s[0] + " to " + L.silence_between_s[1]),
          field("Check-ins before ending the call", checks, L.silence_checks[0] + " to " + L.silence_checks[1])),
        summary,
        field("What it says to check in", prompts, "One line each, used in order: the first check-in says the first line, the second the second. If there are more check-ins than lines, the last line is said again."),
        field("What it says before ending the call", bye, "Said once, then the call ends.")));
      box.appendChild(h("section.card.stack", h("div.spread", h("h2", "Pronunciations"), add),
        h("p.small.muted", "Words the voice says wrongly, and how to say them instead: write it the way it sounds (\"SaaS\" → \"sass\"). Only the voice changes: the words on screen and in transcripts stay as written. A word in capitals (\"IT\") only matches in capitals; any other word matches in any case. Also used for what Twilio says on phone calls."),
        list,
        h("div.row", { style: "gap:8px;align-items:flex-end" }, h("div", { style: "flex:1" }, field("Try a sentence (with the saved list)", tryText)), tryBtn),
        tryOut));
      box.appendChild(h("div.row", save));
    }
  }

  /** Backups: the whole database (and the cloned voices) in one .tar.gz that can be downloaded, and restored here or on
   *  another server (app/services/backups.py). Making one and restoring run in the background; this page polls. */
  function backupsInto(box) {
    var timer = null;
    load();
    function load() { api("GET", "/api/platform/backups").then(draw).catch(fail); }
    function poll(on) {
      clearTimeout(timer);
      if (on) timer = setTimeout(function () { if (document.body.contains(box)) load(); }, 2000);
    }
    function size(n) { return n == null ? "" : n < 1048576 ? Math.max(1, Math.round(n / 1024)) + " KB" : (n / 1048576).toFixed(n < 104857600 ? 1 : 0) + " MB"; }
    function when(t) { if (!t) return ""; var d = new Date(String(t).replace(" ", "T")); return isNaN(d) ? String(t) : d.toLocaleString(); }
    function download(b, btn) {
      busy(btn, api("POST", "/api/platform/backups/" + encodeURIComponent(b.name) + "/link").then(function (r) {
        var a = h("a", { href: r.url, download: b.name, hidden: true }); document.body.appendChild(a); a.click(); a.remove();
      }));
    }
    function restore(b) {
      ask({ title: "Restore this backup?", tone: "danger", icon: "alert", ok: "Restore",
        text: "Everything in the database is replaced with the backup from " + when(b.made_at || b.created_at) + " (" + (b.documents || 0) + " records" + (b.voices ? ", " + b.voices + " voice files" : "") + "). Changes made since then are lost.",
        note: "A backup of the current data is made first, so you can undo this. Restart the app afterwards so every setting is reloaded. If your account isn't in the backup (one made on another server), you're logged out: log in again after the restart.",
        input: { label: "Type RESTORE to confirm", placeholder: "RESTORE", validate: function (v) { return v.trim().toUpperCase() === "RESTORE" ? "" : "Type RESTORE"; } },
        action: function (v) { return api("POST", "/api/platform/backups/" + encodeURIComponent(b.name) + "/restore", { confirm: v }).then(draw); }
      }).then(function (v) { if (v) toast("Restoring… keep this page open to follow it"); });
    }
    function remove(b) {
      ask({ title: "Delete this backup?", tone: "danger", ok: "Delete", text: b.name + " is deleted from the server. Copies you downloaded aren't affected.",
        action: function () { return api("DELETE", "/api/platform/backups/" + encodeURIComponent(b.name)).then(draw); } });
    }
    function draw(d) {
      clear(box);
      var running = d.busy || d.backups.some(function (b) { return b.status === "running"; }) || (d.restore && d.restore.status === "running");
      var make = h("button.btn.primary", { type: "button", disabled: d.busy, onclick: function () {
        busy(make, api("POST", "/api/platform/backups").then(function (d2) { toast("Making a backup…"); draw(d2); }));
      } }, icon("download", 15), "Make a backup");
      var file = h("input", { type: "file", accept: ".gz,.tgz,application/gzip", hidden: true, onchange: function () {
        var f = file.files[0]; if (!f) return;
        up.disabled = true; up.lastChild.textContent = "Uploading " + size(f.size) + "…";
        request("POST", "/api/platform/backups/upload", { body: f, headers: { "Content-Type": "application/gzip" } })
          .then(function (d2) { toast("Uploaded. Restore it from the list when you're ready."); draw(d2); })
          .catch(function (e) { fail(e); up.disabled = false; up.lastChild.textContent = "Upload a backup"; });
      } });
      var up = h("button.btn", { type: "button", disabled: d.busy, onclick: function () { file.click(); } }, icon("upload", 15), h("span", "Upload a backup"));
      box.appendChild(h("section.card.stack",
        h("div.spread", h("h2", "Make or upload a backup"), h("div.row", file, up, make)),
        h("p.small.muted", "A backup holds every business, account, conversation, lead, plan and setting, plus the cloned voices. Left out: logins, one-time codes, caches and the unused postcode tables (" + d.skipped.join(", ") + "). Pre-recorded answer audio isn't included; it's recorded again automatically."),
        h("p.small.muted", "Keep downloaded backups somewhere safe: they contain customer data. Encrypted settings (the Twilio token, storage keys) can only be read on a server with the same SESSION_SECRET, so copy that to a new server too.")));
      if (d.restore) {
        var r = d.restore, rs = r.status;
        box.appendChild(h("section.card.stack",
          h("div.spread", h("h2", "Last restore"), h("span.status-pill." + (rs === "done" ? "ok" : rs === "running" ? "warn" : "bad"), rs === "done" ? "Done" : rs === "running" ? "Running" : "Failed")),
          h("p.small", r.name + (r.by ? " · by " + r.by : "") + (r.started_at ? " · " + when(r.started_at) : "")),
          rs === "running" ? h("p.small.muted", (r.step || "Working") + "…") : null,
          rs === "done" ? h("p.small", r.collections + " collections and " + r.documents + " records restored" + (r.voices ? ", " + r.voices + " voice files" : "") + ". The data from before is saved as " + r.safety + ". Restart the app so every setting is reloaded.") : null,
          rs === "done" && r.emptied && r.emptied.length ? h("p.small.muted", "Not in the backup, so emptied: " + r.emptied.join(", ")) : null,
          rs === "done" && r.warnings && r.warnings.length ? h("p.small.warn-text", r.warnings.join(" · ")) : null,
          rs === "error" ? h("p.small.bad-text", r.error || "It stopped before finishing.") : null));
      }
      var list = h("section.card.stack", h("h2", "Backups on this server"), h("p.small.muted", "Stored in " + d.folder + "."));
      if (!d.backups.length) list.appendChild(h("p.muted.small", "No backups yet."));
      d.backups.forEach(function (b) {
        var kind = { manual: "Made here", "before-restore": "Made before a restore", uploaded: "Uploaded", daily: "Daily (automatic)" }[b.kind] || "";
        var state = b.status === "running" ? h("span.status-pill.warn", "Making…") : b.status === "error" ? h("span.status-pill.bad", "Failed") : null;
        var dl = h("button.btn.sm", { type: "button", onclick: function (e) { download(b, e.currentTarget); } }, "Download");
        list.appendChild(h("div.pf-twnum",
          h("div", h("b.mono", b.name), state,
            h("div.small.muted", [kind, b.by ? "by " + b.by : "", b.source && b.kind === "uploaded" ? "from " + b.source : "", b.made_at && b.kind === "uploaded" ? "made " + when(b.made_at) : ""].filter(Boolean).join(" · ")),
            b.status === "ready" ? h("div.small.muted", size(b.size) + " · " + (b.collections || 0) + " collections · " + (b.documents || 0) + " records" + (b.voices ? " · " + b.voices + " voice files" : "")) : null,
            b.status === "error" ? h("div.small.bad-text", b.error || "") : null),
          h("div.row", b.status === "ready" ? dl : null,
            b.status === "ready" ? h("button.btn.sm", { type: "button", disabled: d.busy, onclick: function () { restore(b); } }, "Restore") : null,
            b.status !== "running" ? h("button.btn.sm.danger", { type: "button", disabled: d.busy, onclick: function () { remove(b); } }, "Delete") : null)));
      });
      box.appendChild(list);
      poll(running);
    }
  }

  function viewVoiceEngine() {
    var box = h("div", skForm(3));
    main.appendChild(h("div", header("Voice cloning & AI engine", "Switch voice cloning models (F5-TTS studio diffusion vs OpenVoice v2) and toggle compute device hardware acceleration (Apple Silicon MPS / NVIDIA CUDA / CPU)."), box));
    api("GET", "/api/platform/voice-engine").then(draw).catch(fail);

    function draw(d) {
      clear(box);
      var engine = d.engine || "f5-tts";
      var device = d.device || "auto";
      var tau = d.openvoice_tau != null ? d.openvoice_tau : 0.0;
      var nfe = d.f5_nfe_steps || 32;
      var enforceGender = d.enforce_gender != null ? d.enforce_gender : true;
      var dirty = false;

      var save = h("button.btn.primary", { type: "button", disabled: true }, "Save engine settings");
      var note = h("span.small.muted", "No changes");
      function changed() { dirty = true; save.disabled = false; note.textContent = "Unsaved changes"; }

      // 1. Hardware Status Banner
      var hw = d.hardware || {};
      var hwBadge = hw.mps_available ? "Apple Silicon GPU (MPS) Available" :
                    hw.cuda_available ? ("CUDA GPU Available: " + (hw.gpu_name || "")) :
                    ("CPU (" + (hw.cpu_count || 1) + " cores)");
      var hwColor = hw.mps_available || hw.cuda_available ? "#10b981" : "#6b7280";

      var hwCard = h("div.card.pad",
        h("div.row.between",
          h("div",
            h("b", "Compute Hardware Detection"),
            h("p.small.muted", "Active device resolution: ", h("span.mono.bold", hw.device_resolved || "cpu"))),
          h("span.chip", { style: "background:" + hwColor + ";color:#fff;font-weight:600" }, hwBadge)
        )
      );

      // 2. Compute Device Selector
      var devCards = [
        ["auto", "Auto Detect (Recommended)", "Automatically selects Apple Silicon GPU (MPS) on Mac or CUDA on Linux servers with fallback to multi-core CPU."],
        ["mps", "Apple Silicon GPU (Metal / MPS)", "Forces execution on Mac Apple Silicon GPU via PyTorch Metal backend for fast neural diffusion inference."],
        ["cuda", "NVIDIA GPU (CUDA)", "Uses dedicated NVIDIA GPU tensor cores when deployed in cloud environments."],
        ["cpu", "Host CPU Only", "Runs all voice cloning models strictly on host CPU cores without GPU."]
      ].map(function (dev) {
        var isAvail = dev[0] === "auto" || dev[0] === "cpu" || (dev[0] === "mps" && hw.mps_available) || (dev[0] === "cuda" && hw.cuda_available);
        var radio = h("input", { type: "radio", name: "dev_sel", value: dev[0], checked: device === dev[0] });
        radio.addEventListener("change", function () { device = dev[0]; changed(); });
        return h("label.card.pad", { style: "display:flex;gap:12px;cursor:pointer;margin-bottom:8px;opacity:" + (isAvail ? "1" : "0.5") },
          radio,
          h("div",
            h("b", dev[1], !isAvail ? h("span.small.danger", " (Not detected on this machine)") : null),
            h("p.small.muted", dev[2]))
        );
      });
      var devSec = h("div.card.pad",
        h("b", "Target Hardware Device"),
        h("p.small.muted", "Select the compute device for running voice synthesis and diffusion steps:"),
        h("div", devCards)
      );

      // 3. Voice Clone Engine Selection
      var engineCards = (d.engines || []).map(function (eng) {
        var isSel = engine === eng.id;
        var radio = h("input", { type: "radio", name: "eng_sel", value: eng.id, checked: isSel });
        radio.addEventListener("change", function () { engine = eng.id; changed(); drawSub(); });
        return h("label.card.pad", { style: "display:flex;gap:12px;cursor:pointer;margin-bottom:8px" },
          radio,
          h("div",
            h("div.row.between",
              h("b", eng.name),
              h("span.chip", { style: "background:" + (eng.available ? "#0284c7" : "#64748b") + ";color:#fff" }, eng.available ? "Installed & Ready" : "Not Installed")
            ),
            h("p.small.muted", eng.description))
        );
      });

      var subBox = h("div");
      function drawSub() {
        clear(subBox);
        if (engine === "f5-tts") {
          var nfeInput = input("number", nfe, { min: 8, max: 64, step: 2 });
          nfeInput.addEventListener("input", function () { nfe = +nfeInput.value || 32; changed(); });
          subBox.appendChild(h("div.card.pad",
            h("b", "F5-TTS Fine-Tuning"),
            h("p.small.muted", "Number of Function Evaluation (NFE) ODE solver steps. 32 delivers pristine studio accuracy. 16–24 provides faster real-time generation on CPU."),
            h("label", h("span.small", "Diffusion Steps (NFE): "), nfeInput)
          ));
        } else {
          var tauInput = input("number", tau, { min: 0.0, max: 1.0, step: 0.05 });
          tauInput.addEventListener("input", function () { tau = +tauInput.value || 0.0; changed(); });
          var genderCheck = h("input", { type: "checkbox", checked: enforceGender });
          genderCheck.addEventListener("change", function () { enforceGender = genderCheck.checked; changed(); });

          subBox.appendChild(h("div.card.pad",
            h("b", "OpenVoice v2 Timbre Tuning"),
            h("p.small.muted", "Tuning parameters for tone-color conversion over Kokoro base speech:"),
            h("div", { style: "margin-bottom:12px" },
              h("label", h("span.small", "Temperature (TAU, default 0.0 for clean phase without buzz): "), tauInput)
            ),
            h("label", { style: "display:flex;gap:8px;align-items:center;cursor:pointer" },
              genderCheck,
              h("span", h("b", "Enforce Gender & Pitch Matching"), h("span.small.muted", " (Prevents male voices from being synthesized by female Kokoro base voices)"))
            )
          ));
        }
      }
      drawSub();

      var engSec = h("div.card.pad",
        h("b", "Voice Cloning Engine"),
        h("p.small.muted", "Select the model used when business owners record and clone their voice:"),
        h("div", engineCards),
        subBox
      );

      box.appendChild(hwCard);
      box.appendChild(devSec);
      box.appendChild(engSec);
      box.appendChild(h("div.sticky-save", note, save));

      save.addEventListener("click", function () {
        busy(save, api("PUT", "/api/platform/voice-engine", {
          engine: engine,
          device: device,
          openvoice_tau: tau,
          f5_nfe_steps: nfe,
          enforce_gender: enforceGender
        }).then(function (nd) {
          toast("Voice engine and hardware acceleration settings saved");
          draw(nd);
        }).catch(fail));
      });

      window.onbeforeunload = function () { return dirty ? "" : undefined; };
      cleanups.push(function () { window.onbeforeunload = null; });
    }
  }

  // ---------- the assistant's identity (app/identity.py) ----------
  /** Who the assistant is, for every business: its name, that it's an AI, who made it, privacy and so on.
   *  Each item: how callers ask it, the answer, and whether the platform answers it or each business fills it in. */
  function viewIdentity(parts, startTab) {
    // three tabs, each with its own address: #/identity, #/identity/facts, #/identity/lead-cleanup
    var TABS = [["identity", "Identity"], ["facts", "Business facts"], ["lead-cleanup", "Lead clean-up"]];
    var dirtyOf = {}, boxes = { identity: h("div", skForm(3)), facts: h("div", skForm(3)), "lead-cleanup": h("div", skForm(1)) };
    var about = { identity: IDN_ABOUT, facts: FACTS_ABOUT, "lead-cleanup": CLEANUP_ABOUT };
    var lead = h("p.muted.small"), tabsBox = h("div"), toClean = null, tab;
    function show(t, quiet) {
      tab = t;
      clear(tabsBox).appendChild(filterTabs(TABS.map(function (x) { return [x[0], x[1], x[0] === "lead-cleanup" && toClean ? toClean : null]; }), t, function (v) { show(v); }));
      TABS.forEach(function (x) { boxes[x[0]].hidden = x[0] !== t; });
      lead.textContent = about[t];
      if (!quiet) history.replaceState(null, "", "#/identity" + (t === "identity" ? "" : "/" + t));
    }
    main.appendChild(h("div", header("Assistant", "What the assistant says about itself, the questions each business answers about itself, and the details it saved wrongly. Each tab is saved on its own."),
      h("div.stack", { style: "margin-bottom:14px" }, tabsBox, lead), boxes.identity, boxes.facts, boxes["lead-cleanup"]));
    var want = startTab || (parts || [])[0];
    show(TABS.some(function (x) { return x[0] === want; }) ? want : "identity", true);
    identityInto(boxes.identity, dirtyOf);
    factsInto(boxes.facts, dirtyOf);
    leadCleanupInto(boxes["lead-cleanup"], function (n) { toClean = n; show(tab, true); });
    window.onbeforeunload = function () { return Object.keys(dirtyOf).some(function (k) { return dirtyOf[k](); }) ? "" : undefined; };
    cleanups.push(function () { window.onbeforeunload = null; });
  }
  var CLEANUP_ABOUT = "Leads saved with words that aren't details, like \u201cLike\u201d as a name or \u201c8\u201d as a phone number. Nothing changes until you apply, and the details from before stay on each lead.";
  var IDN_ABOUT = "How the assistant talks about itself, for every business. These answers come before anything it knows about the business, so it never mixes up who it is with what the business does.";

  function identityInto(box, dirtyOf) {
    api("GET", "/api/platform/identity").then(draw).catch(fail);
    var SAMPLE = { business_name: "Tileford Roofing", assistant_name: "Ava", platform: "Reyoz" };

    function draw(d) {
      clear(box);
      var items = JSON.parse(JSON.stringify(d.items)), dirty = false;
      var save = h("button.btn.primary", { type: "button", disabled: true }, "Save identity");
      var note = h("span.small.muted", d.is_default ? "Using the defaults" : "Last saved " + ago(d.updated_at));
      var list = h("div.idn-list");
      function changed() { dirty = true; save.disabled = false; note.textContent = "Unsaved changes"; }
      function preview(it) {
        var name = (items.filter(function (x) { return x.key === "assistant_name" && x.on; })[0] || {}).source === "business" ? SAMPLE.assistant_name : "";
        var me = (name ? name + ", " : "") + "the virtual assistant for " + SAMPLE.business_name;
        var vals = { me: me, assistant_name: name, business_name: SAMPLE.business_name, platform: SAMPLE.platform,
          value: it.source === "business" ? (it.default || "…their answer…") : "" };
        items.forEach(function (x) { if (x.source === "business" && !(x.key in vals)) vals[x.key] = x.default || ""; });
        return (it.answer || "").replace(/\{([a-z_]+)\}/g, function (m, k) { return k in vals ? vals[k] : m; }).replace(/\s{2,}/g, " ");
      }
      function row(it, n) {
        var pv = h("p.idn-pv");
        function upd() { pv.textContent = "“" + preview(it) + "”"; }
        var asks = h("textarea", { rows: 3, placeholder: "One per line, e.g. What's your name?" });
        asks.value = (it.asks || []).join("\n");
        asks.addEventListener("input", function () { it.asks = asks.value.split("\n").map(function (x) { return x.trim(); }).filter(Boolean); changed(); });
        var ans = h("textarea", { rows: 2 }); ans.value = it.answer || "";
        ans.addEventListener("input", function () { it.answer = ans.value; upd(); changed(); });
        var label = input("text", it.label, { "aria-label": "Name" });
        label.addEventListener("input", function () { it.label = label.value; changed(); });
        var dflt = input("text", it.default || "", { placeholder: "Used until the business fills it in" });
        dflt.addEventListener("input", function () { it.default = dflt.value; upd(); changed(); });
        var hint = input("text", it.hint || "", { placeholder: "Shown to the business, e.g. what to write" });
        hint.addEventListener("input", function () { it.hint = hint.value; changed(); });
        var choices = h("textarea", { rows: 3, placeholder: "Leave empty for a free text box" });
        choices.value = (it.choices || []).join("\n");
        choices.addEventListener("input", function () { it.choices = choices.value.split("\n").map(function (x) { return x.trim(); }).filter(Boolean); changed(); });
        var bizBox = h("div.stack", h("div.grid2.tight", field("Default", dflt), field("Help for the business", hint)),
          field("Choices for a dropdown", choices, "One per line. With choices, the business picks from a list instead of typing."));
        var req = switchEl("Required before a business can publish", it.required, function (e) { it.required = e.target.checked; changed(); });
        var bizOnly = h("div.stack", bizBox, req);
        bizOnly.hidden = it.source !== "business";
        var src = h("div.seg.sm", { role: "group", "aria-label": "Who answers" }, [["platform", "Platform answers"], ["business", "Each business fills it in"]].map(function (o) {
          return h("button", { type: "button", "aria-pressed": String(it.source === o[0]), "data-v": o[0], onclick: function () {
            it.source = o[0]; if (o[0] !== "business") it.required = false;
            src.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.v === it.source)); });
            bizOnly.hidden = it.source !== "business"; upd(); changed();
          } }, o[1]);
        }));
        var on = switchEl("On", it.on !== false, function (e) { it.on = e.target.checked; card.classList.toggle("off", !it.on); changed(); });
        var del = it.custom ? h("button.btn.sm.ghost", { type: "button", onclick: function () {
          ask({ title: "Remove “" + (it.label || "this item") + "”?", tone: "danger", ok: "Remove",
            text: "It's taken out of the list. Nothing changes for businesses until you save." })
            .then(function (ok) { if (ok) { items.splice(items.indexOf(it), 1); changed(); drawList(); } });
        } }, "Remove") : null;
        var card = h("section.card.idn-item" + (it.on === false ? ".off" : ""),
          h("div.spread", h("div.grow", field("What it's about", label)), h("div.row", on, del)),
          h("div.idn-grid",
            field("How callers ask it", asks, "One question per line. Similar wordings are understood too."),
            h("div", field("The assistant's answer", ans, it.source === "business" ? "Put {value} where the business's answer goes." : "Placeholders: {me}, {business_name}, {assistant_name}, {platform}."),
              h("span.small.muted", "Preview for a sample business:"), pv)),
          h("div.field", h("label", null, "Who answers"), src),
          bizOnly);
        upd();
        return card;
      }
      function drawList() { clear(list); items.forEach(function (it, n) { list.appendChild(row(it, n)); }); }
      drawList();
      var add = h("button.btn", { type: "button", onclick: function () {
        items.push({ key: "", label: "New item", asks: [], answer: "", source: "platform", required: false, default: "", hint: "", on: true, custom: true });
        changed(); drawList(); list.lastChild.scrollIntoView({ behavior: "smooth", block: "center" });
      } }, icon("plus", 15), "Add an item");
      var reset = h("button.btn.ghost", { type: "button", onclick: function (e) {
        var nd;
        ask({ title: "Reset to the default identity?", tone: "warn", icon: "refresh", ok: "Reset to defaults",
          text: "Every business goes back to the default identity answers.",
          note: "Your changes on this page are lost.",
          action: function () { return api("POST", "/api/platform/identity/reset").then(function (r) { nd = r; }); }
        }).then(function (ok) { if (ok) { toast("Back to the defaults"); dirty = false; draw(nd); } });
      } }, "Reset to defaults");
      box.appendChild(h("div.notice", icon("alert", 16), h("span", "Callers can always find out they're talking to an AI: “Are you a person or an AI?” can be reworded but not switched off.")));
      box.appendChild(list);
      box.appendChild(h("div.row", add, h("span.grow"), reset));
      box.appendChild(h("div.sticky-save", note, save));
      save.addEventListener("click", function () {
        busy(save, api("PUT", "/api/platform/identity", { items: items }).then(function (nd) {
          toast("Identity saved for every business"); dirty = false; draw(nd);
        }));
      });
      dirtyOf.identity = function () { return dirty; };
    }
  }

  // ---------- business facts (app/business_facts.py) ----------
  var FACTS_ABOUT = "Questions callers ask that the business profile doesn't cover, like “How big is your team?”. Each business answers them once in its dashboard. If a business hasn't answered one, the assistant says so honestly and offers a call back, and never guesses.";

  function factsInto(box, dirtyOf) {
    api("GET", "/api/platform/business-facts").then(draw).catch(fail);

    function draw(d) {
      clear(box);
      var items = JSON.parse(JSON.stringify(d.items)), dirty = false;
      var save = h("button.btn.primary", { type: "button", disabled: true }, "Save topics");
      var note = h("span.small.muted", d.is_default ? "Using the defaults" : "Last saved " + ago(d.updated_at));
      var list = h("div.idn-list");
      function changed() { dirty = true; save.disabled = false; note.textContent = "Unsaved changes"; }
      function lines(ta) { return ta.value.split("\n").map(function (x) { return x.trim(); }).filter(Boolean); }
      function row(it) {
        var pv = h("p.idn-pv");
        function upd() {
          var v = (it.hint || "").replace(/^e\.g\.\s*/i, "") || "…their answer…";
          pv.textContent = "Answered: “" + (it.answer || "{value}").replace(/\{value\}/g, v) + "”   Not answered yet: “" + (it.missing || "") + "”";
        }
        var label = input("text", it.label, { "aria-label": "Topic" });
        label.addEventListener("input", function () { it.label = label.value; changed(); });
        var asks = h("textarea", { rows: 3, placeholder: "One per line, e.g. How big is your team?" });
        asks.value = (it.asks || []).join("\n");
        asks.addEventListener("input", function () { it.asks = lines(asks); changed(); });
        var ans = h("textarea", { rows: 2 }); ans.value = it.answer || "{value}";
        ans.addEventListener("input", function () { it.answer = ans.value; upd(); changed(); });
        var miss = h("textarea", { rows: 2 }); miss.value = it.missing || "";
        miss.addEventListener("input", function () { it.missing = miss.value; upd(); changed(); });
        var hint = input("text", it.hint || "", { placeholder: "e.g. 8 people, including 5 roofers" });
        hint.addEventListener("input", function () { it.hint = hint.value; upd(); changed(); });
        var req = switchEl("Required before a business can publish", it.required, function (e) { it.required = e.target.checked; changed(); });
        var on = switchEl("On", it.on !== false, function (e) { it.on = e.target.checked; card.classList.toggle("off", !it.on); changed(); });
        var del = it.custom ? h("button.btn.sm.ghost", { type: "button", onclick: function () {
          ask({ title: "Remove “" + (it.label || "this topic") + "”?", tone: "danger", ok: "Remove",
            text: "It's taken out of the list. Nothing changes for businesses until you save." })
            .then(function (ok) { if (ok) { items.splice(items.indexOf(it), 1); changed(); drawList(); } });
        } }, "Remove") : null;
        var card = h("section.card.idn-item" + (it.on === false ? ".off" : ""),
          h("div.spread", h("div.grow", field("Topic", label)), h("div.row", on, del)),
          h("div.idn-grid",
            field("How callers ask it", asks, "One question per line. Other wordings with the same meaning are understood too."),
            h("div.stack",
              field("The assistant's answer", ans, "Put {value} where the business's answer goes. Just {value} uses their words as they are."),
              field("If the business hasn't answered", miss, "Said instead, followed by an offer to have the team call back (unless it ends with its own question)."))),
          h("div.grid2.tight", field("Help for the business", hint), h("div.field", h("label", null, " "), req)),
          h("span.small.muted", "Preview:"), pv);
        upd();
        return card;
      }
      function drawList() { clear(list); items.forEach(function (it) { list.appendChild(row(it)); }); }
      drawList();
      var add = h("button.btn", { type: "button", onclick: function () {
        items.push({ key: "", label: "New topic", asks: [], answer: "{value}", missing: "I don't have that to hand, I'm afraid.", hint: "", required: false, on: true, custom: true });
        changed(); drawList(); list.lastChild.scrollIntoView({ behavior: "smooth", block: "center" });
      } }, icon("plus", 15), "Add a topic");
      var reset = h("button.btn.ghost", { type: "button", onclick: function (e) {
        var nd;
        ask({ title: "Reset to the default topics?", tone: "warn", icon: "refresh", ok: "Reset to defaults",
          text: "Every business goes back to the default topics. Your changes on this page are lost.",
          note: "Businesses keep their answers to topics that still exist.",
          action: function () { return api("POST", "/api/platform/business-facts/reset").then(function (r) { nd = r; }); }
        }).then(function (ok) { if (ok) { toast("Back to the defaults"); dirty = false; draw(nd); } });
      } }, "Reset to defaults");
      box.appendChild(list);
      box.appendChild(h("div.row", add, h("span.grow"), reset));
      box.appendChild(h("div.sticky-save", note, save));
      save.addEventListener("click", function () {
        busy(save, api("PUT", "/api/platform/business-facts", { items: items }).then(function (nd) {
          toast("Topics saved for every business"); dirty = false; draw(nd);
        }));
      });
      dirtyOf.facts = function () { return dirty; };
    }
  }

  // ---------- loading skeletons: the screen's layout with shimmer bars (same look as the business dashboard) ----------
  function sk(w, ht, cls) { return h("span.sk" + (cls ? "." + cls : ""), { style: "width:" + w + ";height:" + (ht || 12) + "px" }); }
  function skWrap(el) { el.setAttribute("aria-hidden", "true"); el.classList.add("sk-wrap"); return h("div", { role: "status", "aria-label": "Loading" }, el); }
  function skLines() { return h("div.sk-stack", Array.prototype.slice.call(arguments).map(function (w, i) { return sk(w, i ? 10 : 13); })); }
  function skTable(cols, rows) {
    var head = [], body = [];
    for (var c = 0; c < cols; c++) head.push(h("th", sk(c ? "56px" : "80px", 10)));
    for (var r = 0; r < (rows || 6); r++) {
      var cells = [h("td", skLines(["150px", "120px", "170px", "130px"][r % 4], "90px"))];
      for (var c2 = 1; c2 < cols; c2++) cells.push(h("td", sk(c2 === 1 ? ["80%", "60%", "70%"][r % 3] : "60px", c2 === cols - 1 ? 10 : 14)));
      body.push(h("tr", cells));
    }
    return skWrap(h("div.table-wrap", h("table.dt", h("thead", h("tr", head)), h("tbody", body))));
  }
  function skTabs(n) { var b = []; for (var i = 0; i < n; i++) b.push(h("span.sk-tab", sk(i ? "56px" : "36px", 11))); return skWrap(h("div.ftabs", b)); }
  function skStats(n) {
    var tiles = [];
    for (var i = 0; i < n; i++) tiles.push(h("div.stat", h("div", sk(["58%", "70%", "50%", "64%"][i % 4], 11)), h("div", { style: "margin:12px 0 8px" }, sk(i % 2 ? "40%" : "52%", 26)), sk("72%", 10)));
    return h("div.ov-kpis", tiles);
  }
  function skCard(titleW, lines) {
    var rows = [];
    for (var i = 0; i < (lines || 3); i++) rows.push(h("div.field", sk(["30%", "24%", "36%"][i % 3], 11), h("div", { style: "margin-top:8px" }, sk("100%", 38))));
    return h("section.card.stack", sk(titleW || "40%", 16), rows);
  }
  function skForm(cards) { var c = []; for (var i = 0; i < (cards || 2); i++) c.push(skCard(["38%", "30%", "44%"][i % 3], 3 - (i % 2))); return skWrap(h("div", c)); }
  function skPage() { return skWrap(h("div", skStats(4), h("div.em-split", skCard("45%", 4), skCard("35%", 4)))); }
  function skGrid(n) { var c = []; for (var i = 0; i < n; i++) c.push(skCard(["50%", "40%", "60%"][i % 3], 4)); return skWrap(h("div.pf-plans", c)); }

  // ---------- Email: campaigns, one-off emails, designer, contacts, sent log, inbox (app/mailer.py) ----------
  var EM = "/api/platform/mail";
  var EM_TABS = [["campaigns", "Campaigns"], ["send", "Send email"], ["templates", "Templates"], ["contacts", "Contacts"],
    ["sent", "Sent"], ["inbox", "Inbox"], ["settings", "Settings"]];
  var EM_STATUS = { queued: "info", held: "muted", sending: "info", sent: "ok", delivered: "ok", opened: "ok", clicked: "ok",
    bounced: "bad", complained: "bad", failed: "bad", skipped: "muted", cancelled: "muted", draft: "muted", paused: "warn", done: "ok",
    subscribed: "ok", unsubscribed: "muted", logged: "muted", error: "bad" };
  var EM_STATUS_LABEL = { subscribed: "Opted in", prospect: "Prospect (cold)", complained: "Spam report" };
  function emPill(s) { return h("span.hpill." + (EM_STATUS[s] || "info"), EM_STATUS_LABEL[s] || humanise(s || "")); }
  var EM_CHECK = { valid: ["ok", "Email OK"], risky: ["warn", "Risky"], invalid: ["bad", "Invalid"], unknown: ["muted", "Not checked"] };
  function emCheckPill(c) {
    var k = ((c && c.email_check) || {}).status || "unknown", v = EM_CHECK[k] || EM_CHECK.unknown;
    return h("span.hpill." + v[0], { title: ((c && c.email_check) || {}).reason || "Checked when the contact is added" }, v[1]);
  }
  var LEAD_SOURCES = { google_maps: "Google Maps", website: "Their website", referral: "Referral", social: "Social media", ads: "Their ads (Meta, Google)",
    directory: "Directory (Checkatrade, Yelp…)", event: "Event", "import": "Import", manual: "Added by me", other: "Other" };
  function sourceLabel(v) { return LEAD_SOURCES[v] || v || ""; }
  /** Lead source picker: the presets, or the admin's own words. -> {el, value()} */
  function sourcePicker(cur, emptyLabel) {
    var preset = cur && LEAD_SOURCES[cur] ? cur : (cur ? "__own" : "");
    var sel = select([["", emptyLabel || "Not set"]].concat(Object.keys(LEAD_SOURCES).map(function (k) { return [k, LEAD_SOURCES[k]]; })).concat([["__own", "Something else…"]]), preset);
    var own = input("text", preset === "__own" ? cur : "", { placeholder: "e.g. LinkedIn, trade show", maxlength: 40 });
    own.hidden = preset !== "__own";
    sel.addEventListener("change", function () { own.hidden = sel.value !== "__own"; if (!own.hidden) own.focus(); });
    return { el: h("div.stack", sel, own), value: function () { return sel.value === "__own" ? own.value.trim() : sel.value; } };
  }
  function emDebounce(fn, ms) { var t; return function () { var a = arguments; clearTimeout(t); t = setTimeout(function () { fn.apply(null, a); }, ms || 400); }; }
  function emFrame(html, height) {
    return h("iframe.em-frame", { sandbox: "allow-popups allow-popups-to-escape-sandbox", title: "Email preview", srcdoc: html || "", style: "height:" + (height || 640) + "px" });
  }
  function emSeg(opts, cur, on) {
    var g = h("div.seg", { role: "group" }, opts.map(function (o) {
      return h("button", { type: "button", "aria-pressed": String(o[0] === cur), "data-v": o[0], onclick: function () {
        g.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.v === o[0])); }); on(o[0]);
      } }, o[1]);
    }));
    return g;
  }
  function emUpload(file) {
    return request("POST", EM + "/images", { body: file, headers: { "Content-Type": file.type || "application/octet-stream" } });
  }
  function emPct(n, of) { return of ? Math.round(100 * n / of) + "%" : "–"; }

  function viewEmail(args) {
    var tab = (args && args[0]) || "campaigns";
    if (!EM_TABS.some(function (t) { return t[0] === tab; })) tab = "campaigns";
    var usage = h("div.row.em-usage", sk("120px", 20), sk("120px", 20));
    main.appendChild(header("Email", "Design emails, send campaigns and one-off emails through Brevo or Resend, and see who opened, clicked and replied.", usage));
    var tabs = filterTabs(EM_TABS, tab, function (t) { location.hash = "#/email/" + t; });
    tabs.classList.add("em-tabs");
    var inboxTab = tabs.querySelectorAll("button")[5];
    if (inboxTab) inboxTab.appendChild(h("span.fcount", { id: "em-unread" }));
    main.appendChild(tabs);
    var box = h("div", { "aria-busy": "true" }, tab === "templates" || tab === "send" || (tab === "campaigns" && args && args[1]) ? skPage() : tab === "settings" ? skForm(3) : skTable(6));
    main.appendChild(box);
    api("GET", EM + "/overview").then(function (o) {
      clear(usage);
      ["brevo", "resend"].forEach(function (p) {
        var u = o.usage[p];
        usage.appendChild(h("span.hpill." + (!o.configured[p] ? "muted" : u.today >= u.cap ? "bad" : "info"),
          humanise(p) + (o.configured[p] ? ": " + u.today + " / " + u.cap + " today" : o.keys && o.keys[p] ? ": off" : ": not set up")));
      });
      var un = document.getElementById("em-unread");
      if (un) un.textContent = o.counts.unread ? String(o.counts.unread) : "";
      box.removeAttribute("aria-busy");
      EM_VIEWS[tab](box, o, (args || []).slice(1));
    }).catch(fail);
  }

  /** The From address: one of the saved senders, or any address typed in on the verified domain ("sales" becomes
   *  sales@reyoz.com). A typed one is added to the saved senders (Email → Settings), so it's listed next time. */
  function emSenderSelect(o, value) {
    var opts = o.settings.senders.map(function (s) { return [s, s]; });
    if (value && o.settings.senders.indexOf(value) < 0) opts.unshift([value, value]);
    var s = select(opts, value || o.settings.senders[0]), domains = o.sender_domains || [];
    s.createOption = function (typed) {
      var a = typed.toLowerCase().replace(/\s+/g, "");
      if (a.indexOf("@") < 0) a += "@" + (domains[0] || "");
      var dom = a.split("@")[1];
      if (domains.length && domains.indexOf(dom) < 0) return dom ? { error: "Only addresses on " + domains.join(", ") + " can send" } : null;
      return /^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/.test(a) ? a : null;
    };
    s.createHint = "Or type any address" + (domains.length ? " on " + domains.join(", ") : "");
    s.addEventListener("change", function () {
      var v = s.value;
      if (!v || o.settings.senders.indexOf(v) >= 0) return;
      var all = o.settings.senders.concat([v]);
      api("PUT", EM + "/settings", { senders: all }).then(function (st) {
        o.settings.senders = st.senders || all;
        toast(v + " added to your sender addresses");
      }).catch(function () { /* still usable for this email; the server checks it when sending */ });
    });
    return s;
  }
  function emProviderSeg(o, cur, on) {
    var opts = ["brevo", "resend"].filter(function (p) { return o.configured[p]; }).map(function (p) { return [p, humanise(p)]; });
    if (!opts.length) return h("span.warn-text", "Neither Brevo nor Resend is set up on this server.");
    if (!opts.some(function (x) { return x[0] === cur; })) { cur = opts[0][0]; on(cur); }
    return emSeg(opts, cur, on);
  }
  /** Tracking and delivery options, shared by campaigns and one-off emails. */
  function emTrackingCard(state, disabled) {
    function sw(key, label, help) {
      var el = switchEl(label, state[key] !== false, function (e) { state[key] = e.target.checked; });
      el.querySelector("input").disabled = !!disabled;
      return h("div", el, h("p.small.muted.em-help", help));
    }
    return h("section.card.stack", h("h2", "Tracking and delivery"),
      sw("track_clicks", "Track clicks", "Which links people click, per link. Links go through reyoz.com first, so the site must be awake."),
      sw("track_opens", "Track opens", "A tiny invisible image. Apple Mail and some others load it automatically, so opens are an estimate."),
      sw("utm", "Tag links to reyoz.com for website analytics", "Adds utm_source=email and the campaign name, so visits show where they came from."),
      sw("bulk_headers", "One-click unsubscribe headers", "Needed by Gmail and Yahoo for bulk mail. Turn off for a few personal emails: it helps them reach the Primary tab."));
  }

  // ----- the designer -----
  var EM_BLOCKS = [["heading", "Heading", "A title"], ["text", "Text", "Paragraphs, lists, links"], ["image", "Image", "Upload or link"],
    ["buttons", "Buttons", "1 to 4 in a row"], ["columns", "Image + text", "Side by side"], ["video", "Video", "Picture with play button"],
    ["divider", "Divider", "A line"], ["spacer", "Space", "Empty space"], ["html", "HTML", "Your own code"]];
  var EM_STYLE = { layout: "designed", bg: "#f4f5f7", card: "#ffffff", text: "#3d4657", heading: "#0b1220", accent: "#2563eb", button_text: "#ffffff",
    link: "#2563eb", font: "system", header: "plain", header_bg: "#0a1129", logo_url: "", logo_width: 140, radius: 4 };
  var EM_VARS = [["{{first_name|there}}", "First name"], ["{{name}}", "Full name"], ["{{business|your business}}", "Business"], ["{{email}}", "Email"], ["{{phone}}", "Phone"]];
  function emNewBlock(type) {
    return { heading: { type: "heading", text: "A headline", size: "large", align: "left" },
      text: { type: "text", text: "Hi {{first_name|there}},\n\nWrite your message here. **Bold**, *italic* and [links](https://reyoz.com) work.", align: "left" },
      image: { type: "image", url: "https://reyoz.com/site/og.png", alt: "", link: "", width: 100, caption: "", round: true },
      buttons: { type: "buttons", align: "center", items: [{ label: "Find out more", url: "https://reyoz.com", style: "solid" }] },
      columns: { type: "columns", image: "https://reyoz.com/site/og.png", side: "left", heading: "A short title", text: "A few words beside the picture.", button_label: "", button_url: "" },
      video: { type: "video", url: "https://reyoz.com", thumbnail: "", caption: "Watch the demo", width: 100, round: true },
      divider: { type: "divider", color: "#e6eaf1", thickness: 1 }, spacer: { type: "spacer", height: 24 },
      html: { type: "html", html: "<p style=\"margin:0 0 16px\">Your own HTML</p>" } }[type];
  }
  /** Ready-made designs to start from (they're only starting points: everything can be changed). */
  var EM_STARTERS = [
    { key: "personal", name: "Personal note", desc: "Looks like a normal email. Best for cold outreach and reaching Gmail's Primary tab.",
      t: { subject: "Quick question, {{first_name|there}}", style: { layout: "personal" }, blocks: [{ type: "text", text: "Hi {{first_name|there}},\n\nI came across {{business|your business}} and wondered how you handle calls when you're up a ladder or on a job.\n\nWe built Reyoz, an AI receptionist that answers every call, takes the details and books visits, so no job slips away.\n\nWould a 10-minute look this week be useful?\n\nBest,\nAsjid" }] } },
    { key: "announce", name: "Announcement", desc: "A headline, a picture, a short message and a button.",
      t: { subject: "Something new from Reyoz", blocks: [{ type: "heading", text: "Never miss another call", size: "large", align: "center" }, emNewBlock("image"),
        { type: "text", text: "Hi {{first_name|there}},\n\nReyoz now answers your calls 24/7, takes the caller's details and books the visit for you.", align: "center" },
        { type: "buttons", align: "center", items: [{ label: "Try it free", url: "https://reyoz.com/signup", style: "solid" }] }] } },
    { key: "demo", name: "Video demo", desc: "Show a video: a picture with a play button that opens it.",
      t: { subject: "See Reyoz answer a real call (2 minutes)", blocks: [{ type: "heading", text: "Watch it answer a real call", size: "large", align: "left" },
        { type: "text", text: "Hi {{first_name|there}},\n\nHere's a 2-minute video of Reyoz taking a call for a roofer: the question, the quote request and the booking." },
        { type: "video", url: "https://reyoz.com", caption: "Play the 2-minute demo", width: 100, round: true },
        { type: "buttons", align: "left", items: [{ label: "Book a demo", url: "https://reyoz.com", style: "solid" }, { label: "Pricing", url: "https://reyoz.com/#pricing", style: "outline" }] }] } },
    { key: "news", name: "Newsletter", desc: "Several stories, each with a picture beside the text.",
      t: { subject: "What's new at Reyoz this month", blocks: [{ type: "heading", text: "This month at Reyoz", size: "large", align: "left" },
        { type: "text", text: "Hi {{first_name|there}}, here's what we've been working on." },
        { type: "columns", image: "https://reyoz.com/site/og.png", side: "left", heading: "Your first story", text: "A couple of sentences about it.", button_label: "Read more", button_url: "https://reyoz.com" },
        { type: "divider", color: "#e6eaf1", thickness: 1 },
        { type: "columns", image: "https://reyoz.com/site/og.png", side: "right", heading: "Another story", text: "A couple of sentences about it.", button_label: "Read more", button_url: "https://reyoz.com" }] } },
    { key: "blank", name: "Blank", desc: "Start from a heading, text and a button.",
      t: { subject: "", blocks: [emNewBlock("heading"), emNewBlock("text"), emNewBlock("buttons")] } }];
  function emStarter(key) { var s = EM_STARTERS.filter(function (x) { return x.key === key; })[0] || EM_STARTERS[4]; return JSON.parse(JSON.stringify(s.t)); }

  function emBlockSummary(b) {
    var s = b.type === "buttons" ? (b.items || []).map(function (i) { return i.label; }).join(" · ") : b.type === "columns" ? b.heading :
      b.type === "image" ? (b.alt || b.url) : b.type === "video" ? (b.caption || b.url) : b.type === "html" ? "Custom HTML" : (b.text || "");
    return String(s || "").replace(/\s+/g, " ").slice(0, 60);
  }
  function emColor(value, on, allowEmpty) {
    var c = h("input.em-color", { type: "color", value: value || "#ffffff" });
    var clearBtn = allowEmpty ? h("button.btn.sm.ghost", { type: "button", title: "No colour", onclick: function () { on(""); wrap.classList.add("none"); } }, "None") : null;
    var wrap = h("span.em-colorwrap" + (allowEmpty && !value ? ".none" : ""), c, clearBtn);
    c.oninput = function () { wrap.classList.remove("none"); on(c.value); };
    return wrap;
  }
  function emImageField(label, value, onUrl, help) {
    var inp = input("text", value || "", { placeholder: "https://… or upload" });
    var file = h("input", { type: "file", accept: "image/png,image/jpeg,image/gif,image/webp", hidden: true });
    var up = h("button.btn.sm", { type: "button", onclick: function () { file.click(); } }, icon("plus", 13), "Upload");
    var thumb = h("img.em-thumb", { alt: "", src: value || "", hidden: !value });
    inp.oninput = function () { thumb.hidden = !inp.value; thumb.src = inp.value; onUrl(inp.value.trim()); };
    file.onchange = function () {
      if (!file.files[0]) return;
      busy(up, emUpload(file.files[0]).then(function (d) { inp.value = d.url; thumb.src = d.url; thumb.hidden = false; onUrl(d.url); toast("Image uploaded"); }));
    };
    return h("div.field", h("label", null, label, help ? h("span.help", help) : null), h("div.em-imgrow", thumb, inp, up, file));
  }
  /** "Insert" chips for personal details: click to add at the cursor of `target` (an input or textarea). */
  function emVarChips(target, after) {
    return h("div.em-chips", h("span.small.muted", "Insert:"), EM_VARS.map(function (v) {
      return h("button.em-chip", { type: "button", title: "Adds " + v[0], onmousedown: function (e) { e.preventDefault(); }, onclick: function () {
        var el = typeof target === "function" ? target() : target; if (!el) return;
        var s0 = el.selectionStart != null ? el.selectionStart : el.value.length, s1 = el.selectionEnd != null ? el.selectionEnd : s0;
        var ins = (s0 > 0 && !/\s/.test(el.value.charAt(s0 - 1)) ? " " : "") + v[0];
        el.value = el.value.slice(0, s0) + ins + el.value.slice(s1); el.focus(); el.setSelectionRange(s0 + ins.length, s0 + ins.length);
        el.dispatchEvent(new Event("input")); if (after) after();
      } }, "+ " + v[1]);
    }));
  }
  function emTextTools(ta, after) {
    function wrapSel(before, aft, ph) {
      var s0 = ta.selectionStart, s1 = ta.selectionEnd, sel = ta.value.slice(s0, s1) || ph;
      ta.value = ta.value.slice(0, s0) + before + sel + aft + ta.value.slice(s1); ta.focus();
      ta.setSelectionRange(s0 + before.length, s0 + before.length + sel.length); ta.dispatchEvent(new Event("input")); if (after) after();
    }
    return h("div.em-toolbar",
      h("button.em-tool", { type: "button", title: "Bold", onclick: function () { wrapSel("**", "**", "bold text"); } }, h("b", "B")),
      h("button.em-tool", { type: "button", title: "Italic", onclick: function () { wrapSel("*", "*", "italic text"); } }, h("i", "I")),
      h("button.em-tool", { type: "button", title: "Link", onclick: function () {
        var s0 = ta.selectionStart, s1 = ta.selectionEnd;
        ask({ title: "Add a link", icon: "link", ok: "Add link", input: { label: "Link address", type: "url", value: "https://", placeholder: "https://example.com",
          validate: function (v) { return /^(https?:\/\/[^\s.]+\.[^\s]+|mailto:\S+@\S+|tel:[+\d][\d\s-]+|\{\{[^}]+\}\})$/i.test(v) ? "" : "Enter a full address, like https://example.com"; } } })
          .then(function (u) { if (u) { ta.focus(); ta.setSelectionRange(s0, s1); wrapSel("[", "](" + u + ")", "link text"); } });
      } }, "Link"),
      h("button.em-tool", { type: "button", title: "Bulleted list", onclick: function () { wrapSel("\n- ", "", "item"); } }, "• List"),
      h("span.em-tsep"), emVarChips(ta, after));
  }

  /** The email designer. -> {el, get, load}. opts: {subject: an external subject input, plain: true for a plain message editor,
   *  from: function -> {name, email} for the inbox preview line}. */
  function emEditor(t, o, opts) {
    opts = opts || {};
    t = JSON.parse(JSON.stringify(t || {}));
    t.mode = t.mode || "blocks"; t.blocks = t.blocks || []; t.html = t.html || "";
    t.style = Object.assign({}, EM_STYLE, t.style || {});
    var openIdx = t.blocks.length ? 0 : -1, width = "desk", tab = "content";
    var frameBox = h("div.em-framebox"), errBox = h("p.bad-text.small", { hidden: true });
    var inboxLine = h("div.em-inboxline");
    var subject = opts.subject || input("text", t.subject, { placeholder: "Hi {{first_name|there}}, never miss another call" });
    subject.value = t.subject || "";
    subject.addEventListener("input", function () { t.subject = subject.value; changed(); });
    var pre = input("text", t.preheader, { placeholder: "Optional: the grey line shown after the subject in the inbox" });
    pre.oninput = function () { t.preheader = pre.value; changed(); };
    var refresh = emDebounce(function () {
      api("POST", EM + "/preview", Object.assign({}, t, { name: t.name || "Preview" })).then(function (p) {
        errBox.hidden = true;
        var who = opts.from ? opts.from() : { name: o.settings.from_name, email: o.settings.senders[0] };
        clear(inboxLine).appendChild(h("div.em-il", h("span.em-il-av", (who.name || "R").charAt(0).toUpperCase()),
          h("div.grow", h("div.spread", h("b", who.name || who.email), h("span.small.muted", "now")), h("div.em-il-subj", p.subject),
            h("div.small.muted.em-il-pre", (t.preheader || p.text || "").replace(/\s+/g, " ").slice(0, 110)))));
        clear(frameBox).appendChild(emFrame(p.html, 760));
        frameBox.firstChild.classList.toggle("mobile", width === "mobile");
      }).catch(function (e) { errBox.textContent = e.message; errBox.hidden = false; });
    }, 450);
    function changed() { refresh(); }

    var tabsBox = h("div"), panel = h("div.stack");
    function drawTabs() {
      clear(tabsBox);
      if (opts.plain || t.mode === "html") { tab = "content"; return; }
      tabsBox.appendChild(emSeg([["content", "Content"], ["design", "Design"]], tab, function (v) { tab = v; drawPanel(); }));
    }

    function drawDesign() {
      var st = t.style, personal = st.layout === "personal";
      function col(key, label) { return h("div.em-colfield", h("span.small", label), emColor(st[key], function (v) { st[key] = v; changed(); })); }
      var fonts = select([["system", "Modern (system)"], ["arial", "Arial"], ["helvetica", "Helvetica"], ["verdana", "Verdana"], ["trebuchet", "Trebuchet"], ["georgia", "Georgia (serif)"], ["times", "Times (serif)"]], st.font);
      fonts.onchange = function () { st.font = fonts.value; changed(); };
      var radius = input("range", st.radius, { min: 0, max: 24 }); radius.oninput = function () { st.radius = parseInt(radius.value, 10); changed(); };
      var logoW = input("number", st.logo_width, { min: 40, max: 300 }); logoW.oninput = function () { st.logo_width = parseInt(logoW.value, 10) || 140; changed(); };
      return h("div.stack",
        h("section.card.stack", h("h2", "Style"),
          h("div.em-stylepick", [["designed", "Designed", "Colours, header, buttons. Best for newsletters and announcements."], ["personal", "Personal", "Plain like a normal email. Best for one-to-one and cold emails (more likely Primary tab)."]].map(function (x) {
            return h("button.em-stylecard" + (st.layout === x[0] ? ".on" : ""), { type: "button", onclick: function () { st.layout = x[0]; drawPanel(); changed(); } }, h("b", x[1]), h("span.small.muted", x[2]));
          }))),
        personal ? null : h("section.card.stack", h("h2", "Colours"), h("div.em-colgrid", col("accent", "Buttons"), col("button_text", "Button text"), col("link", "Links"), col("heading", "Headings"),
          col("text", "Text"), col("card", "Email background"), col("bg", "Page background"), col("header_bg", "Header bar"))),
        h("section.card.stack", h("h2", "Text and shape"), h("div.grid2", field("Font", fonts), personal ? null : h("div.field", h("label", null, "Rounded corners"), radius))),
        personal ? null : h("section.card.stack", h("h2", "Header"),
          emSeg([["plain", "Reyoz logo"], ["brand", "Reyoz bar"], ["logo", "Your logo"], ["none", "None"]], st.header, function (v) { st.header = v; drawPanel(); changed(); }),
          st.header === "logo" ? h("div.grid2", emImageField("Logo", st.logo_url, function (u) { st.logo_url = u; changed(); }), field("Logo width (px)", logoW)) : null));
    }

    function blockFields(b, sumEl) {
      var kids = [];
      function upd() { if (sumEl) sumEl.textContent = emBlockSummary(b); changed(); }
      function inp(key, label, ph, help, type) {
        var el = type === "area" ? h("textarea", { rows: 6, placeholder: ph || "" }) : input(type || "text", b[key], { placeholder: ph || "" });
        if (type === "area") el.value = b[key] || "";
        el.oninput = function () { b[key] = type === "number" ? parseInt(el.value, 10) || 0 : el.value; upd(); };
        var f = field(label, el, help); f._el = el; return f;
      }
      function seg(key, label, opts2) { return h("div.field", h("label", null, label), emSeg(opts2, b[key] || opts2[0][0], function (v) { b[key] = v; changed(); })); }
      var alignSeg = seg("align", "Align", [["left", "Left"], ["center", "Centre"], ["right", "Right"]]);
      if (b.type === "heading") { var hf = inp("text", "Text", "A headline"); kids.push(hf, emVarChips(hf._el), h("div.grid2", seg("size", "Size", [["large", "Large"], ["medium", "Medium"], ["small", "Small"]]), alignSeg),
        h("div.em-colfield", h("span.small", "Colour"), emColor(b.color, function (v) { b.color = v; changed(); }, true))); }
      if (b.type === "text") {
        var tf = inp("text", "Text", "", "A blank line starts a new paragraph. Lines starting with - become a list.", "area");
        kids.push(emTextTools(tf._el), tf, h("div.grid2", seg("size", "Size", [["small", "Small"], ["normal", "Normal"], ["large", "Large"]]), alignSeg),
          h("div.em-colfield", h("span.small", "Colour"), emColor(b.color, function (v) { b.color = v; changed(); }, true)));
      }
      if (b.type === "image") kids.push(emImageField("Image", b.url, function (u) { b.url = u; upd(); }),
        h("div.grid2", inp("alt", "Description", "What the picture shows"), inp("link", "Link when clicked", "https:// (optional)")),
        h("div.grid2", inp("caption", "Caption", "Optional"), inp("width", "Width (%)", "100", "10–100", "number")),
        switchEl("Rounded corners", b.round !== false, function (e) { b.round = e.target.checked; changed(); }));
      if (b.type === "video") kids.push(inp("url", "Video address", "https://www.youtube.com/watch?v=… or Vimeo or your site", "Email apps can't play video. We show its picture with a play button that opens it. YouTube and Vimeo pictures are fetched for you."),
        emImageField("Your own picture (optional)", b.thumbnail, function (u) { b.thumbnail = u; changed(); }),
        h("div.grid2", inp("caption", "Caption", "Watch the demo"), inp("width", "Width (%)", "100", "10–100", "number")));
      if (b.type === "buttons") {
        var list = h("div.stack");
        (function drawItems() {
          clear(list);
          b.items.forEach(function (it, i) {
            var lab = input("text", it.label, { placeholder: "Button text" }), url = input("text", it.url, { placeholder: "https://" });
            lab.oninput = function () { it.label = lab.value; upd(); }; url.oninput = function () { it.url = url.value; changed(); };
            list.appendChild(h("div.em-btnrow", lab, url, emSeg([["solid", "Filled"], ["outline", "Outline"]], it.style || "solid", function (v) { it.style = v; changed(); }),
              emColor(it.color, function (v) { it.color = v; changed(); }, true),
              h("button.btn.sm.ghost", { type: "button", "aria-label": "Remove button", disabled: b.items.length < 2, onclick: function () { b.items.splice(i, 1); drawItems(); upd(); } }, icon("x", 13))));
          });
          if (b.items.length < 4) list.appendChild(h("button.btn.sm", { type: "button", onclick: function () { b.items.push({ label: "Button", url: "https://reyoz.com", style: "outline" }); drawItems(); upd(); } }, icon("plus", 13), "Add a button"));
        })();
        kids.push(list, alignSeg);
      }
      if (b.type === "columns") kids.push(emImageField("Picture", b.image, function (u) { b.image = u; changed(); }),
        h("div.grid2", seg("side", "Picture on the", [["left", "Left"], ["right", "Right"]]), inp("link", "Picture link", "https:// (optional)")),
        inp("heading", "Title"), inp("text", "Text", "", "", "area"), h("div.grid2", inp("button_label", "Button text", "Optional"), inp("button_url", "Button link", "https://")));
      if (b.type === "divider") kids.push(h("div.grid2", h("div.em-colfield", h("span.small", "Colour"), emColor(b.color, function (v) { b.color = v || "#e6eaf1"; changed(); })),
        inp("thickness", "Thickness (px)", "1", "", "number")));
      if (b.type === "spacer") kids.push(inp("height", "Height (px)", "24", "4–160", "number"));
      if (b.type === "html") { var xf = inp("html", "HTML", "<p>…</p>", "Inline styles only: email apps ignore <style> and scripts.", "area"); xf._el.classList.add("mono"); kids.push(xf); }
      if (b.type !== "spacer" && b.type !== "divider") {
        kids.push(h("details.em-blockstyle", h("summary.small.muted", "Background and spacing"), h("div.grid2", { style: "margin-top:8px" },
          h("div.em-colfield", h("span.small", "Background"), emColor(b.bg, function (v) { b.bg = v; changed(); }, true)),
          inp("pad", "Inner spacing (px)", "0", "Space inside a coloured background", "number"))));
      }
      return kids;
    }

    function drawContent() {
      var out = [];
      if (!opts.subject) {
        out.push(h("section.card.stack", h("div.field", h("label", null, "Subject"), subject), emVarChips(subject), field("Preview text", pre)));
      }
      if (opts.plain) {
        if (!t.blocks.length || t.blocks[0].type !== "text") t.blocks = [{ type: "text", text: "" }];
        var ta = h("textarea.em-plain", { rows: 16, placeholder: "Hi {{first_name|there}},\n\n…" }); ta.value = t.blocks[0].text || "";
        ta.oninput = function () { t.blocks[0].text = ta.value; changed(); };
        out.push(h("section.card.stack.em-plaincard", emTextTools(ta), ta, h("p.small.muted", "Sent as a plain, personal-looking email: no header, colours or images.")));
        return out;
      }
      if (t.mode === "html") {
        var hta = h("textarea.mono", { rows: 24, placeholder: "<!doctype html><html>…</html>" }); hta.value = t.html;
        hta.oninput = function () { t.html = hta.value; changed(); };
        out.push(h("section.card.stack", h("div.spread", h("h2", "Your own HTML"), h("button.btn.sm.ghost", { type: "button", onclick: function () { t.mode = "blocks"; drawPanel(); changed(); } }, "Back to the designer")),
          hta, h("p.small.muted", "{{first_name}} etc. work here. An unsubscribe line is added unless you include {{unsubscribe_url}}.")));
        return out;
      }
      var n = t.blocks.length;
      t.blocks.forEach(function (b, i) {
        var label = (EM_BLOCKS.filter(function (x) { return x[0] === b.type; })[0] || [0, humanise(b.type)])[1];
        var sum = h("span.small.muted.em-sum", emBlockSummary(b));
        function act(txt, title, fn, dis) { return h("button.em-act", { type: "button", title: title, "aria-label": title, disabled: !!dis, onclick: function (e) { e.preventDefault(); e.stopPropagation(); fn(); } }, txt); }
        var d = h("details.card.em-block", { open: i === openIdx, ontoggle: function () { if (d.open) { openIdx = i; panel.querySelectorAll("details.em-block").forEach(function (x) { if (x !== d) x.open = false; }); } } },
          h("summary", h("span.em-num", String(i + 1)), h("span.em-btype", label), sum, h("span.grow"),
            act("↑", "Move up", function () { t.blocks.splice(i - 1, 0, t.blocks.splice(i, 1)[0]); openIdx = i - 1; drawPanel(); changed(); }, i === 0),
            act("↓", "Move down", function () { t.blocks.splice(i + 1, 0, t.blocks.splice(i, 1)[0]); openIdx = i + 1; drawPanel(); changed(); }, i === n - 1),
            act("⧉", "Duplicate", function () { t.blocks.splice(i + 1, 0, JSON.parse(JSON.stringify(b))); openIdx = i + 1; drawPanel(); changed(); }),
            act("✕", "Remove", function () { t.blocks.splice(i, 1); openIdx = Math.min(i, t.blocks.length - 1); drawPanel(); changed(); })),
          h("div.stack.em-bbody", blockFields(b, sum)));
        out.push(d);
      });
      out.push(h("section.card.em-palette", h("div.spread", h("b", "Add a block"), h("span.small.muted", openIdx >= 0 && n ? "It goes below block " + (openIdx + 1) : "")),
        h("div.em-pgrid", EM_BLOCKS.map(function (bt) {
          return h("button.em-pbtn", { type: "button", onclick: function () {
            var at = openIdx >= 0 && openIdx < t.blocks.length ? openIdx + 1 : t.blocks.length;
            t.blocks.splice(at, 0, emNewBlock(bt[0])); openIdx = at; drawPanel(); changed();
            setTimeout(function () { var el = panel.querySelectorAll("details.em-block")[at]; if (el) el.scrollIntoView({ behavior: "smooth", block: "center" }); }, 30);
          } }, h("b", bt[1]), h("span.small.muted", bt[2]));
        })),
        h("button.btn.sm.ghost", { type: "button", style: "margin-top:10px", onclick: function () {
          confirmBox("Switch to your own HTML?", "The blocks stay saved in this template until you save the HTML version.", "Use HTML").then(function (ok) { if (ok) { t.mode = "html"; drawPanel(); changed(); } });
        } }, "Or paste your own HTML instead")));
      return out;
    }
    function drawPanel() { drawTabs(); clear(panel).appendChild(h("div.stack", tab === "design" ? drawDesign() : drawContent())); }

    var left = h("div.stack.em-left", tabsBox, panel);
    var right = h("div.em-prev", h("div.spread", h("span.small.muted", "Preview for a sample contact"),
      emSeg([["desk", "Desktop"], ["mobile", "Phone"]], width, function (w) { width = w; if (frameBox.firstChild) frameBox.firstChild.classList.toggle("mobile", w === "mobile"); })),
      h("div.card.em-inbox", inboxLine), errBox, frameBox);
    drawPanel();
    refresh();
    return { el: h("div.em-split.em-designer", left, right), get: function () { t.subject = subject.value; return t; }, refresh: refresh,
      load: function (nt) {
        nt = JSON.parse(JSON.stringify(nt)); var keepName = t.name; Object.keys(t).forEach(function (k) { delete t[k]; }); Object.assign(t, nt);
        t.name = nt.name || keepName; t.mode = t.mode || "blocks"; t.blocks = t.blocks || []; t.html = t.html || ""; t.style = Object.assign({}, EM_STYLE, t.style || {});
        if (nt.subject != null) subject.value = nt.subject; t.subject = subject.value; pre.value = t.preheader || ""; openIdx = t.blocks.length ? 0 : -1; tab = "content"; drawPanel(); refresh();
      } };
  }

  function emSendTestDialog(o, getT) {
    var to = input("email", "", { placeholder: "you@example.com" }), prov = o.configured.resend ? "resend" : "brevo", from = emSenderSelect(o);
    dialog("Send a test", [field("Send to", to), field("From", from), h("div.field", h("label", null, "Send through"), emProviderSeg(o, prov, function (p) { prov = p; }))],
      [["Cancel", "", function (c) { c(); }], ["Send test", "primary", function (close, btn) {
        if (!to.value.trim()) return toast("Enter an address", true);
        var t = getT();
        busy(btn, api("POST", EM + "/send", Object.assign({}, t, { name: t.name || "Test", subject: "[Test] " + (t.subject || ""), to: [to.value.trim()], provider: prov, from_email: from.value }))
          .then(function (r) { close(); toast(r.queued ? "Test queued: check the inbox in a minute" : "Not sent: " + (r.skipped[0] || {}).reason); }));
      }]]);
    setTimeout(function () { to.focus(); }, 50);
  }

  /** A small live picture of a saved template. */
  function emThumbOf(tid) {
    var box = h("div.em-thumbwrap", sk("100%", 180));
    api("GET", EM + "/templates/" + tid + "/preview").then(function (p) {
      clear(box).appendChild(h("iframe.em-mini", { sandbox: "", tabindex: "-1", "aria-hidden": "true", srcdoc: p.html, scrolling: "no" }));
    }).catch(function () { clear(box); });
    return box;
  }

  function emTemplates(box, o, rest) {
    clear(box);
    if (rest[0]) return emTemplateEditor(box, o, rest[0]);
    box.appendChild(skGrid(3));
    api("GET", EM + "/templates").then(function (d) {
      clear(box);
      box.appendChild(h("div.spread.em-sechead", h("div", h("h2", "Start from a design"), h("p.small.muted", "Ready-made layouts. Everything can be changed."))));
      box.appendChild(h("div.em-starters", EM_STARTERS.map(function (s) {
        return h("button.em-starter", { type: "button", onclick: function () { location.hash = "#/email/templates/new/" + s.key; } },
          h("span.em-starter-ic", icon(s.key === "personal" ? "mail" : s.key === "blank" ? "plus" : "list", 18)), h("b", s.name), h("span.small.muted", s.desc));
      })));
      box.appendChild(h("div.spread.em-sechead", h("div", h("h2", "Your templates"), h("p.small.muted", d.templates.length ? d.templates.length + " saved" : "None yet"))));
      if (!d.templates.length) return box.appendChild(emptyState("list", "No templates yet", "Pick a design above to make your first one."));
      box.appendChild(h("div.em-gallery", d.templates.map(function (t) {
        function act(label, fn, cls) { return h("button.btn.sm" + (cls ? "." + cls : ""), { type: "button", onclick: function (e) { e.stopPropagation(); fn(e.currentTarget); } }, label); }
        return h("article.card.em-tcard", { tabindex: "0", onclick: function () { location.hash = "#/email/templates/" + t._id; } },
          emThumbOf(t._id), h("div.em-tbody", h("b", t.name), h("div.small.muted.em-ellip", t.subject || "No subject"), h("div.small.muted", "Updated " + ago(t.updated_at))),
          h("div.row.em-tacts", act("Edit", function () { location.hash = "#/email/templates/" + t._id; }, "primary"),
            act("Use in an email", function () { location.hash = "#/email/send/" + t._id; }),
            act("Duplicate", function (b) { busy(b, api("POST", EM + "/templates/" + t._id + "/duplicate").then(function () { toast("Duplicated"); route(); })); }),
            act("Delete", function () {
              confirmBox("Delete “" + t.name + "”?", "Campaigns already sent keep their own copy.", "Delete", true).then(function (ok) {
                if (ok) api("DELETE", EM + "/templates/" + t._id).then(function () { toast("Deleted"); route(); }).catch(fail);
              });
            }, "ghost")));
      })));
    }).catch(fail);
  }

  function emTemplateEditor(box, o, id) {
    box.appendChild(skPage());
    var starter = id === "new" ? (location.hash.split("/")[4] || "blank") : null;
    var load = starter ? Promise.resolve(Object.assign({ name: "" }, emStarter(starter), { mode: "blocks" })) : api("GET", EM + "/templates/" + encodeURIComponent(id));
    load.then(function (t) {
      clear(box);
      var dirty = false, status = h("span.small.muted", t._id ? "Saved" : "Not saved yet");
      var ed = emEditor(t, o);
      var name = input("text", t.name || "", { placeholder: "Name this template, e.g. Roofers launch", "aria-label": "Template name" });
      box.addEventListener("input", function () { if (!dirty) { dirty = true; status.textContent = "Unsaved changes"; } });
      box.addEventListener("click", function (e) { if (e.target.closest(".em-pbtn,.em-act,.seg button,.em-stylecard")) { dirty = true; status.textContent = "Unsaved changes"; } });
      var save = h("button.btn.primary", { type: "button", onclick: function () {
        var cur = Object.assign(ed.get(), { name: name.value.trim() });
        if (!cur.name) { name.focus(); return toast("Give the template a name first", true); }
        busy(save, (t._id ? api("PUT", EM + "/templates/" + t._id, cur) : api("POST", EM + "/templates", cur)).then(function (saved) {
          dirty = false; status.textContent = "Saved"; toast("Template saved");
          if (!t._id) { t._id = saved._id; history.replaceState(null, "", "#/email/templates/" + saved._id); }
        }));
      } }, "Save template");
      box.appendChild(h("div.card.em-topbar", h("a.btn.sm.ghost", { href: "#/email/templates" }, "← Templates"), h("div.grow.em-namewrap", name), status,
        h("button.btn", { type: "button", onclick: function () { emSendTestDialog(o, ed.get); } }, "Send test"), save));
      box.appendChild(ed.el);
      window.onbeforeunload = function () { return dirty ? "" : undefined; };
      cleanups.push(function () { window.onbeforeunload = null; });
    }).catch(fail);
  }

  // ----- contacts & lead pipeline -----
  var STAGE_LABELS = { lead: "New Lead", contacted: "Contacted", demo_sent: "Demo Sent", replied: "Replied", booked: "Booked", won: "Closed Won", lost: "Lost" };
  var STAGE_STYLE = { lead: "info", contacted: "warn", demo_sent: "info", replied: "ok", booked: "ok", won: "ok", lost: "muted" };
  function stagePill(s) { return h("span.hpill." + (STAGE_STYLE[s] || "info"), STAGE_LABELS[s] || humanise(s || "lead")); }

  function emContactDialog(c, after) {
    c = c || { email: "", name: "", business: "", phone: "", details: "", tags: [], notes: "", status: "prospect", lead_source: "",
      website: "", city: "", market: "US", ad_source: "Meta Ads", ad_url: "", ad_offer: "", stage: "lead" };
    var em = input("email", c._id || c.email, { disabled: !!c._id, placeholder: "mike@apexroofing.com" }),
      nm = input("text", c.name || "", { placeholder: "Owner / Decision maker" }),
      bz = input("text", c.business || "", { placeholder: "e.g. Apex Roofing & Exteriors" }),
      ph = input("tel", c.phone || "", { placeholder: "(214) 555-0199 or 07700 900123" }),
      ws = input("url", c.website || "", { placeholder: "https://apexroofing.com" }),
      ct = input("text", c.city || "", { placeholder: "e.g. Dallas, TX or Leeds, UK" }),
      mkt = select([["US", "US Market"], ["UK", "UK Market"]], c.market === "UK" ? "UK" : "US"),
      stg = select([["lead", "New Lead"], ["contacted", "Contacted (Call/Email)"], ["demo_sent", "Demo Sent"],
        ["replied", "Replied / In Talk"], ["booked", "Meeting Booked"], ["won", "Closed Won"], ["lost", "Lost / Disqualified"]], c.stage || "lead"),
      asrc = select([["Meta Ads", "Meta Ads (Facebook/IG)"], ["Google Guaranteed", "Google Guaranteed (LSA)"],
        ["Google Ads", "Google Ads (PPC)"], ["Other", "Other"]], c.ad_source || "Meta Ads"),
      aoff = input("text", c.ad_offer || "", { placeholder: "e.g. Free Inspection / $500 Off / Emergency Repair" }),
      aurl = input("url", c.ad_url || "", { placeholder: "Meta Ad Library link or ad URL" }),
      tg = input("text", (c.tags || []).join(", "), { placeholder: "roofers, dallas, src-meta" }),
      dt = h("textarea", { rows: 2, placeholder: "Business info, crews, reviews (e.g. 84 reviews, 4.8 stars)" }),
      nt = h("textarea", { rows: 3, placeholder: "Call history, notes, owner objections" });
    dt.value = c.details || ""; nt.value = c.notes || "";
    var st = select([["prospect", "Prospect (cold: I found them, e.g. on Google Maps)"], ["subscribed", "Opted in (asked to hear from us)"], ["unsubscribed", "Unsubscribed"]],
      ["prospect", "subscribed", "unsubscribed"].indexOf(c.status) >= 0 ? c.status : "prospect");
    var src = sourcePicker(c.lead_source);
    var locked = c.status === "bounced" || c.status === "complained";

    var MY_KEY = "va_admin_my_phone";
    var callBar = h("div.em-callbar", { hidden: true });
    var activeTab = "details";
    var detailsTabBox = h("div.stack");
    var callsTabBox = h("div.stack", { hidden: true }, h("p.small.muted", "Loading call history\u2026"));
    var callsCount = 0;
    var tabBar = h("div.row", { style: "gap:6px;margin-bottom:4px" });
    var callTimer = null, analysisPoll = null, telMeta = null;
    var callSession = createCallSession(function (upd, ended) {
      drawCallBar(upd);
      if (ended) {
        clearInterval(callTimer); callTimer = null;
        loadContactCalls(true);
      }
    });

    function showModalTab(t) {
      activeTab = t;
      detailsTabBox.hidden = t !== "details";
      callsTabBox.hidden = t !== "calls";
      clear(tabBar);
      [
        ["details", "Details & Pipeline"],
        ["calls", "Calls & AI Strategy" + (callsCount ? " (" + callsCount + ")" : "")]
      ].forEach(function (x) {
        tabBar.appendChild(h("button.btn.sm" + (t === x[0] ? ".primary" : ""), { type: "button", onclick: function () { showModalTab(x[0]); } }, x[1]));
      });
    }

    function appendNotes(callDoc) {
      var block = [];
      if (callDoc.summary) block.push("Summary: " + callDoc.summary);
      if (callDoc.extracted_notes) block.push(callDoc.extracted_notes);
      if (callDoc.strategy) block.push("Next strategy: " + callDoc.strategy);
      if (!block.length) return;
      var stamp = new Date((callDoc.created_at || Date.now() / 1000) * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric" });
      var entry = "[Call " + stamp + "]\n" + block.join("\n");
      nt.value = (nt.value.trim() ? nt.value.trim() + "\n\n" : "") + entry;
      showModalTab("details");
      nt.focus();
      toast("Added call notes to Outreach Notes — click Save to keep");
    }

    function loadContactCalls(switchTab) {
      var emailKey = (c._id || em.value || "").trim().toLowerCase();
      if (!emailKey) {
        clear(callsTabBox).appendChild(h("p.small.muted", "Save this contact's email first, or dial to record and analyze calls."));
        return;
      }
      api("GET", "/api/platform/telephony/calls?contact_email=" + encodeURIComponent(emailKey)).then(function (res) {
        var list = (res && res.calls) || [];
        callsCount = list.length;
        if (switchTab && list.length) showModalTab("calls");
        else showModalTab(activeTab);
        clear(callsTabBox);
        if (!list.length) {
          return callsTabBox.appendChild(h("p.small.muted", "No recorded calls with this contact yet. Click Call at the top-right to dial and auto-extract strategy & notes."));
        }
        var anyProcessing = list.some(function (x) { return x.analysis_status === "processing"; });
        if (anyProcessing) {
          clearTimeout(analysisPoll);
          analysisPoll = setTimeout(function () { loadContactCalls(false); }, 3000);
        }
        list.forEach(function (item) {
          callsTabBox.appendChild(renderCallInsightCard(item, {
            onReload: function () { loadContactCalls(false); },
            onAddNotes: appendNotes,
            onApplyStage: function (stage) {
              stg.value = stage;
              if (stg._rs) stg._rs.sync();
              showModalTab("details");
              toast("Stage updated to " + (STAGE_LABELS[stage] || stage) + " — click Save to keep");
            }
          }));
        });
      }).catch(function () {});
    }

    function drawCallBar(liveCall) {
      callBar.hidden = false;
      clear(callBar);
      if (liveCall && !isCallEnded(liveCall.status)) {
        callBar.classList.add("live");
        var st = callSession.st;
        if (liveCall.status === "connected" && !st.connectedAt) st.connectedAt = Date.now();
        var timerEl = h("b.mono", "0:00");
        var tick = function () {
          if (!st.connectedAt) return;
          timerEl.textContent = fmtDur(Math.floor((Date.now() - st.connectedAt) / 1000));
        };
        tick();
        if (liveCall.status === "connected" && !callTimer) callTimer = setInterval(tick, 500);
        var muteBtn = liveCall.mode === "browser" ? h("button.btn.sm", { type: "button", onclick: function () {
          st.muted = !st.muted;
          muteBtn.textContent = st.muted ? "Unmute" : "Mute";
        } }, st.muted ? "Unmute" : "Mute") : null;
        var hangBtn = h("button.btn.sm.danger", { type: "button", onclick: function () {
          hangBtn.disabled = true;
          clearInterval(callTimer); callTimer = null;
          callSession.hangup().then(function () {
            callBar.classList.remove("live");
            drawCallBar(null);
            loadContactCalls(true);
          }).catch(fail);
        } }, "Hang up");
        var statusTxt = liveCall.status === "connected" ? "Connected" : liveCall.status === "ringing" ? "Ringing\u2026" : humanise(liveCall.status);
        callBar.appendChild(h("div.spread",
          h("div", h("span.status-pill." + (liveCall.status === "connected" ? "ok" : "info"), statusTxt), " ",
            h("span.em-rec-dot", "Recording"), " ", h("span.small.muted", liveCall.from_number + " \u2192 " + liveCall.to_number)),
          h("div.row", liveCall.status === "connected" ? timerEl : null, muteBtn, hangBtn)));
        return;
      }

      callBar.classList.remove("live");
      var toNum = normalizeLeadPhone(ph.value.trim(), mkt.value);
      if (!telMeta) {
        callBar.appendChild(h("span.small.muted", "Loading phone numbers\u2026"));
        api("GET", "/api/platform/twilio").then(function (d) { telMeta = d; drawCallBar(null); }).catch(function () {
          clear(callBar).appendChild(h("span.bad-text.small", "Could not load telephony settings."));
        });
        return;
      }
      if (!telMeta.configured) {
        return callBar.appendChild(h("div.spread",
          h("span.small.muted", "Connect Twilio or SignalWire in Phone calls first."),
          h("button.btn.sm", { type: "button", onclick: function () { callBar.hidden = true; } }, "Close")));
      }
      var nums = telMeta.numbers || [];
      var fromSel = select(nums.map(function (n) { return [n.number, n.number]; }), nums.length ? nums[0].number : "");
      var modeSel = select([["browser", "Browser mic"], ["phone", "Via my phone"]], "browser");
      var myNumIn = input("tel", read(MY_KEY) || "", { placeholder: "Your phone (+1...)", style: "max-width:170px", hidden: true });
      modeSel.addEventListener("change", function () { myNumIn.hidden = modeSel.value !== "phone"; });
      var dialBtn = h("button.btn.sm.primary", { type: "button", onclick: function () {
        var dest = normalizeLeadPhone(ph.value.trim(), mkt.value);
        if (!dest) { ph.focus(); return toast("Enter a valid phone number first", true); }
        var fromNum = fromSel.value;
        if (!fromNum) return toast("No phone numbers found in your account", true);
        if (modeSel.value === "phone") {
          if (!myNumIn.value.trim()) { myNumIn.focus(); return toast("Enter your phone number", true); }
          store(MY_KEY, myNumIn.value.trim());
        }
        dialBtn.disabled = true;
        callSession.cleanup();
        var fromRow = nums.filter(function (n) { return n.number === fromNum; })[0];
        api("POST", "/api/platform/telephony/call", {
          from_number: fromNum,
          provider: fromRow && fromRow.provider ? fromRow.provider : "",
          to_number: dest,
          mode: modeSel.value,
          my_number: myNumIn.value.trim(),
          contact_email: (c._id || em.value || "").trim().toLowerCase(),
          contact_name: nm.value.trim() || c.name || "",
          business: bz.value.trim() || c.business || ""
        }).then(function (live) {
          callSession.st.active = live;
          drawCallBar(live);
          if (modeSel.value === "browser") {
            return callSession.connectAudio(live, true).catch(function (err) {
              fail(err);
              callSession.hangup().catch(function () {});
              drawCallBar(null);
            });
          }
          callSession.startPoll(live);
        }).catch(function (err) {
          dialBtn.disabled = false;
          fail(err);
        });
      } }, icon("phone", 14), " Dial " + (toNum || ""));
      callBar.appendChild(h("div.stack", { style: "gap:8px" },
        h("div.spread",
          h("span.small", h("b", "Call ", toNum || ph.value || "contact"), " · auto-recorded & analyzed"),
          h("button.btn.sm.ghost", { type: "button", onclick: function () { callBar.hidden = true; } }, icon("x", 14))),
        h("div.row", { style: "gap:8px;align-items:center" }, fromSel, modeSel, myNumIn, dialBtn)));
    }

    var headerCallBtn = h("button.btn.primary.sm", { type: "button", onclick: function () {
      if (!ph.value.trim()) { ph.focus(); return toast("Enter a phone number in Phone first", true); }
      if (!callBar.hidden && !(callSession.st.active && !isCallEnded(callSession.st.active.status))) {
        callBar.hidden = true;
      } else {
        drawCallBar(callSession.st.active && !isCallEnded(callSession.st.active.status) ? callSession.st.active : null);
      }
    } }, icon("phone", 15), " Call");

    detailsTabBox.appendChild(h("div.stack",
      h("h4", { style: "margin:0 0 4px" }, "Contact & Business"),
      field("Email", em),
      h("div.grid2", field("Contact Name", nm), field("Phone", ph)),
      h("div.grid2", field("Business Name", bz), field("Website", ws)),
      h("div.grid2", field("City / Metro", ct), field("Market", mkt)),
      h("h4", { style: "margin:10px 0 4px" }, "Ad Intelligence & Pipeline"),
      h("div.grid2", field("Ad Platform", asrc), field("Pipeline Stage", stg)),
      h("div.grid2", field("Ad Offer / Hook", aoff), field("Ad Library / Landing URL", aurl)),
      field("Tags", tg, "Separate with commas. Use for targeting campaigns (e.g. loc-dallas, src-meta)."),
      h("div.grid2", h("div.field", h("label", null, "Where you found them"), src.el),
        locked ? h("p.warn-text", "This address " + (c.status === "complained" ? "reported spam" : c.status) + ", so it's never emailed again.") : field("Email status", st)),
      c._id ? h("p.small.muted", "Email check: ", emCheckPill(c), " ", ((c.email_check || {}).reason || "")) : null,
      field("Business Details / Lead Intel", dt),
      field("Outreach Notes / History", nt)));

    showModalTab("details");
    loadContactCalls(false);

    dialog(c._id ? "Edit contact & lead info" : "Add prospective roofer", [
      callBar,
      tabBar,
      detailsTabBox,
      callsTabBox
    ], [["Cancel", "", function (close) { close(); }],
      ["Save", "primary", function (close, btn) {
        busy(btn, api("PUT", EM + "/contacts", {
          email: em.value, name: nm.value, business: bz.value, phone: ph.value, website: ws.value,
          city: ct.value, market: mkt.value, stage: stg.value, ad_source: asrc.value, ad_offer: aoff.value,
          ad_url: aurl.value, tags: tg.value, details: dt.value, notes: nt.value, lead_source: src.value(),
          status: locked ? c.status : st.value
        }).then(function (saved) {
          close(); var ck = (saved.email_check || {}).status;
          toast(ck === "invalid" ? "Saved, but this address can't receive email: " + saved.email_check.reason : ck === "risky" ? "Saved. The address looks risky: " + saved.email_check.reason : "Saved");
          after();
        }));
      }]], headerCallBtn, function () {
      clearInterval(callTimer); callTimer = null;
      clearTimeout(analysisPoll); analysisPoll = null;
      if (callSession.st.active && !isCallEnded(callSession.st.active.status)) {
        callSession.hangup().catch(function () {});
      } else {
        callSession.cleanup();
      }
    });
  }

  function emContacts(box, o) {
    clear(box);
    var q = "", tag = "", status = "", stage = "", market = "", source = "", check = "", page = 0, PER = 100, list = h("div", skTable(7));
    /** first: a filter or search changed, so start again from page 1 (a save or an import keeps the page you're on) */
    function load(first) {
      if (first === true) page = 0;
      return api("GET", EM + "/contacts?q=" + encodeURIComponent(q) + "&tag=" + encodeURIComponent(tag) + "&status=" + status + "&stage=" + stage + "&market=" + market + "&source=" + encodeURIComponent(source) + "&check=" + check + "&page=" + page).then(function (d) {
        var pages = Math.max(1, Math.ceil(d.total / PER));
        if (d.total && page >= pages) { page = pages - 1; return load(); }   // the last page emptied (e.g. after a filter or delete)
        clear(list);
        if (!srcSel.dataset.loaded) fillSources(d.sources_used);
        checkBtn.hidden = !d.unchecked; checkBtn.textContent = "Check " + d.unchecked + " email" + (d.unchecked === 1 ? "" : "s");
        if (!tagSel.dataset.loaded) fillTags(d.tags);
        if (!d.total) return list.appendChild(emptyState("users", "No contacts", "Add people one by one, or import a list from a spreadsheet."));
        var from = page * PER + 1, to = from + d.contacts.length - 1;
        function go(label, to_, off) {
          return h("button.btn.sm", { type: "button", disabled: off, onclick: function (e) {
            e.currentTarget.disabled = true; page = to_;
            load().then(function () { list.scrollIntoView({ block: "start" }); });
          } }, label);
        }
        var foot = h("div.row.pf-pager", { style: "padding:12px 16px;border-top:1px solid var(--line)" },
          h("span.small.muted", (d.total > PER ? from + "–" + to + " of " : "") + d.total + " contact" + (d.total === 1 ? "" : "s")), h("span.grow"));
        if (pages > 1) [go("First", 0, page === 0), go("Previous", page - 1, page === 0), h("span.small", "Page " + (page + 1) + " of " + pages),
          go("Next", page + 1, page >= pages - 1), go("Last", pages - 1, page >= pages - 1)].forEach(function (x) { foot.appendChild(x); });
        list.appendChild(h("div.card.table-card", table(["Contact", "Business & Market", "Phone", "Source & ads", "Stage", "Tags", "Status", "Last emailed"], d.contacts.map(function (c) {
          var bzEl = h("div", h("b", c.business || "—"));
          if (c.website) bzEl.appendChild(h("div.small", h("a", { href: c.website, target: "_blank", rel: "noopener" }, c.website.replace(/^https?:\/\/(www\.)?/, ""))));
          if (c.city || c.market) bzEl.appendChild(h("div.small.muted", [c.city, c.market].filter(Boolean).join(" · ")));

          var adEl = h("div", c.lead_source ? h("div", h("span.hpill.info", sourceLabel(c.lead_source))) : null, h("span.small", c.ad_source || (c.lead_source ? "" : "—")));
          if (c.ad_offer) adEl.appendChild(h("div.small.muted.clamp1", c.ad_offer));
          if (c.ad_url) adEl.appendChild(h("div.small", h("a", { href: c.ad_url, target: "_blank", rel: "noopener" }, "Ad Library ↗")));

          var phEl = c.phone ? h("div.row", { style: "gap:6px;align-items:center;flex-wrap:nowrap" },
            h("span.mono.small", c.phone),
            h("button.btn.sm", { type: "button", title: "Call this contact", onclick: function (e) {
              e.stopPropagation();
              callLead(c);
            } }, icon("phone", 14), " Call")) : "—";

          return { item: c, cells: [
            h("div", h("b", c.name || c._id), c.name ? h("div.small.muted", c._id) : null, h("div", { style: "margin-top:4px" }, emCheckPill(c))),
            bzEl,
            phEl,
            adEl,
            stagePill(c.stage),
            h("span.small", (c.tags || []).join(", ") || "—"),
            emPill(c.status),
            c.last_sent_at ? ago(c.last_sent_at) : "—"
          ] };
        }), function (c) { emContactDialog(c, load); }), foot));
      }).catch(fail);
    }
    var tagSel = h("select", { "aria-label": "Tag", onchange: function () { tag = tagSel.value; load(true); } }, h("option", { value: "" }, "All tags"));
    function fillTags(tags) { tagSel.dataset.loaded = "1"; clear(tagSel).appendChild(h("option", { value: "" }, "All tags")); tags.forEach(function (t) { tagSel.appendChild(h("option", { value: t }, t)); }); }
    var stgSel = select([["", "All stages"], ["lead", "New Lead"], ["contacted", "Contacted"], ["demo_sent", "Demo Sent"], ["replied", "Replied"], ["booked", "Booked"], ["won", "Closed Won"], ["lost", "Lost"]], "", { onchange: function () { stage = stgSel.value; load(true); } });
    var mktSel = select([["", "All markets"], ["US", "US"], ["UK", "UK"]], "", { onchange: function () { market = mktSel.value; load(true); } });
    var stSel = select([["", "Any status"], ["prospect", "Prospect (cold)"], ["subscribed", "Opted in"], ["unsubscribed", "Unsubscribed"], ["bounced", "Bounced"], ["complained", "Spam report"]], "", { onchange: function () { status = stSel.value; load(true); } });
    var srcSel = h("select", { "aria-label": "Source", onchange: function () { source = srcSel.value; load(true); } }, h("option", { value: "" }, "Any source"));
    function fillSources(used) {
      srcSel.dataset.loaded = "1"; clear(srcSel).appendChild(h("option", { value: "" }, "Any source"));
      var keys = Object.keys(LEAD_SOURCES).concat((used || []).filter(function (u) { return !LEAD_SOURCES[u]; }));
      keys.forEach(function (k) { srcSel.appendChild(h("option", { value: k }, sourceLabel(k))); });
    }
    var ckSel = select([["", "Any email check"], ["valid", "Email OK"], ["risky", "Risky"], ["invalid", "Invalid"], ["unknown", "Not checked"]], "", { onchange: function () { check = ckSel.value; load(true); } });
    var checkBtn = h("button.btn", { type: "button", hidden: true, onclick: function () {
      busy(checkBtn, api("POST", EM + "/contacts/check").then(function (r) { toast("Checking " + r.checking + " addresses in the background. Refresh in a minute."); setTimeout(load, 8000); }));
    } }, "Check emails");
    var importBtn = h("button.btn", { type: "button", onclick: function () {
      var ta = h("textarea.mono", { rows: 10, placeholder: "email, name, business, phone, city, market, website, ad_source, ad_offer, ad_url, stage, tags\nmike@apex.com, Mike, Apex Roofing, (214) 555-0199, Dallas, US, https://apex.com, Meta Ads, Free Drone Inspection, https://fb.com/ads/..., lead, dallas;roofers" });
      var extra = input("text", "", { placeholder: "e.g. meta-nov-2026" });
      var impStatus = "prospect", impSrc = sourcePicker("", "Not set (or use a lead_source column)");
      var impSeg = emSeg([["prospect", "Prospects (I found them)"], ["subscribed", "Opted in (they asked)"]], "prospect", function (v) { impStatus = v; });
      var file = h("input", { type: "file", accept: ".csv,text/csv,text/plain", onchange: function () { var f = file.files[0]; if (f) f.text().then(function (x) { ta.value = x.replace(/^\ufeff/, ""); }); } });
      var skipDup = true;
      dialog("Import prospective roofers", [h("p.small.muted", "Paste CSV rows or choose a CSV file (the Lead Finder extension's \"For Reyoz\" file works as it is). Supported columns (any order): email, name, business, phone, website, city, market (US/UK), ad_source, ad_offer, ad_url, stage, lead_source, tags, details, notes. Existing contacts are updated."),
        file, ta, h("div.grid2", h("div.field", h("label", null, "These contacts are"), impSeg), h("div.field", h("label", null, "Where you found them"), impSrc.el)),
        switchEl("Skip a business that's already here under another email (same website, email domain or phone)", true, function (e) { skipDup = e.target.checked; }),
        h("p.small.muted", "Every address is checked in the background after the import (can it receive email?). Campaigns skip invalid ones."),
        field("Add these tags to everyone", extra)], [["Cancel", "", function (c) { c(); }], ["Import", "primary", function (close, btn) {
          busy(btn, api("POST", EM + "/contacts/import", { csv: ta.value, tags: extra.value, status: impStatus, lead_source: impSrc.value(), skip_duplicates: skipDup }).then(function (r) {
            close(); toast(r.added + " added, " + r.updated + " updated" + (r.duplicate_count ? ", " + r.duplicate_count + " duplicates skipped" : "") + (r.invalid_count ? ", " + r.invalid_count + " without a valid email skipped" : "")); tagSel.dataset.loaded = ""; load();
            if (r.duplicate_count) dialog("Duplicates skipped", [h("p.small.muted", "These businesses are already in your contacts under another email, so they weren't added again."),
              h("ul", r.duplicates.map(function (d) { return h("li", null, (d.business ? d.business + " · " : "") + d.email + " → same " + (d.by === "phone" ? "phone" : "website") + " as " + d.same_as); })),
              r.duplicate_count > r.duplicates.length ? h("p.small.muted", "and " + (r.duplicate_count - r.duplicates.length) + " more") : null], [["OK", "primary", function (c) { c(); }]]);
          }));
        }]]);
    } }, "Import CSV");
    box.appendChild(h("div.row.em-filters", searchBox("Search email, name, business, city or website", emDebounce(function (v) { q = v; load(true); }, 300)), stgSel, mktSel, tagSel, stSel, srcSel, ckSel, h("span.grow"), checkBtn, importBtn,
      h("button.btn.primary", { type: "button", onclick: function () { emContactDialog(null, function () { load(true); }); } }, icon("plus", 15), "Add contact")));
    box.appendChild(list);
    load();
  }

  // ----- campaigns -----
  function emCampaigns(box, o, rest) {
    if (rest[0]) return emCampaign(box, o, rest[0]);
    api("GET", EM + "/campaigns").then(function (d) {
      clear(box);
      box.appendChild(h("div.spread.em-sechead", h("div", h("h2", "Campaigns"), h("p.small.muted", "Send one email to many contacts, a set number per day, and see what happened.")),
        h("a.btn.primary", { href: "#/email/campaigns/new" }, icon("plus", 15), "New campaign")));
      if (!d.campaigns.length) return box.appendChild(emptyState("list", "No campaigns yet", "Create one in four steps: who it's from, who gets it, which email, and a final check."));
      box.appendChild(h("div.em-ccards", d.campaigns.map(function (c) {
        var s = c.stats, total = c.total || 0, pct = total ? Math.round(100 * s.sent / total) : 0;
        function m(label, v) { return h("div.em-cm", h("b", v), h("span.small.muted", label)); }
        return h("article.card.em-ccard", { tabindex: "0", onclick: function () { location.hash = "#/email/campaigns/" + c._id; } },
          h("div.spread", h("b.em-ellip", c.name), emPill(c.status)),
          h("div.small.muted", humanise(c.provider) + " · " + (c.from_email || "") + " · " + ago(c.created_at)),
          c.status === "draft" ? h("p.small.muted", "Not sent yet. Open it to finish setting it up.") : h("div",
            h("div.em-progress", h("span", { style: "width:" + pct + "%" })), h("div.small.muted", s.sent + " of " + total + " sent" + (s.waiting ? " · " + s.waiting + " waiting" : ""))),
          c.status === "draft" ? null : h("div.em-cmetrics", m("Opened", emPct(s.opened, s.sent)), m("Clicked", emPct(s.clicked, s.sent)), m("Replied", String(s.replied)), m("Unsubscribed", String(s.unsubscribed || 0))));
      })));
    }).catch(fail);
  }

  var EM_STEPS = [["setup", "Setup", "Who it's from"], ["audience", "Audience", "Who gets it"], ["content", "Content", "Which email"], ["review", "Review", "Check and send"]];
  function emCampaign(box, o, cid) {
    var isNew = cid === "new";
    Promise.all([isNew ? Promise.resolve({ name: "", provider: o.configured.resend ? "resend" : "brevo", from_email: o.settings.senders[0], from_name: o.settings.from_name,
      reply_to: o.settings.reply_to, audience: { tags: [], match: "any" }, daily_limit: 30, status: "draft", track_opens: true, track_clicks: true, utm: true, bulk_headers: true }) : api("GET", EM + "/campaigns/" + cid),
      api("GET", EM + "/templates"), api("GET", EM + "/contacts?page=0")]).then(function (r) {
      clear(box);
      var c = r[0], tpls = r[1].templates, allTags = r[2].tags;
      if (c.status !== "draft") return emCampaignReport(box, o, c);
      var step = 0, count = null;
      var tr = { track_opens: c.track_opens !== false, track_clicks: c.track_clicks !== false, utm: c.utm !== false, bulk_headers: c.bulk_headers !== false };
      // a draft set to a service that's since been switched off moves to the one that's on
      var prov0 = c.status === "draft" && !o.configured[c.provider] && (o.configured.resend || o.configured.brevo) ? (o.configured.resend ? "resend" : "brevo") : c.provider;
      var st = { provider: prov0, from_email: c.from_email, from_name: c.from_name, reply_to: c.reply_to || "", tags: (c.audience.tags || []).slice(),
        match: c.audience.match || "any", who: c.audience.who || "", sources: (c.audience.sources || []).slice(),
        template_id: c.template_id || "", daily_limit: c.daily_limit || 30 };
      var name = input("text", c.name, { placeholder: "Name this campaign, e.g. Roofers in Leeds, November", "aria-label": "Campaign name" });
      function body() { return Object.assign({ name: name.value.trim(), template_id: st.template_id, provider: st.provider, from_email: st.from_email, from_name: st.from_name,
        reply_to: st.reply_to, audience: { tags: st.tags, match: st.match, who: st.who, sources: st.sources }, daily_limit: st.daily_limit }, tr); }
      function save(quiet) {
        if (!name.value.trim()) { name.focus(); return Promise.reject(new Error("Give the campaign a name first")); }
        return (cid === "new" ? api("POST", EM + "/campaigns", body()) : api("PUT", EM + "/campaigns/" + cid, body())).then(function (s) {
          if (cid === "new") { cid = s._id; history.replaceState(null, "", "#/email/campaigns/" + cid); }
          if (!quiet) toast("Draft saved"); return s;
        });
      }
      function updCount(then) {
        api("GET", EM + "/audience?tags=" + encodeURIComponent(st.tags.join(",")) + "&match=" + st.match + "&who=" + st.who
          + "&sources=" + encodeURIComponent(st.sources.join(","))).then(function (x) { count = x.count; if (then) then(); });
      }
      var done = { setup: function () { return !!(name.value.trim() && st.from_email); }, audience: function () { return count > 0; }, content: function () { return !!st.template_id; }, review: function () { return false; } };
      var stepper = h("div.em-stepper"), stepBody = h("div"), saveBtn = h("button.btn", { type: "button", onclick: function () { busy(saveBtn, save()); } }, "Save draft");
      box.appendChild(h("div.card.em-topbar", h("a.btn.sm.ghost", { href: "#/email/campaigns" }, "← Campaigns"), h("div.grow.em-namewrap", name), emPill("draft"), saveBtn));
      box.appendChild(stepper);
      box.appendChild(stepBody);
      var nav = h("div.row");
      box.appendChild(h("div.sticky-save", h("span.small.muted", "Step " + 1 + " of 4"), nav));
      function drawStepper() {
        clear(stepper).appendChild(h("div.em-steps", EM_STEPS.map(function (s, i) {
          var ok = done[s[0]]();
          return h("button.em-step" + (i === step ? ".on" : "") + (ok ? ".ok" : ""), { type: "button", onclick: function () { step = i; draw(); } },
            h("span.em-stepn", ok && i !== step ? "✓" : String(i + 1)), h("span", h("b", s[1]), h("span.small.muted", s[2])));
        })));
      }
      function draw() {
        drawStepper();
        box.querySelector(".sticky-save > span").textContent = "Step " + (step + 1) + " of 4: " + EM_STEPS[step][1];
        clear(nav);
        if (step > 0) nav.appendChild(h("button.btn", { type: "button", onclick: function () { step--; draw(); } }, "Back"));
        if (step < 3) nav.appendChild(h("button.btn.primary", { type: "button", onclick: function () { step++; draw(); save(true).catch(function () {}); } }, "Next: " + EM_STEPS[step + 1][1]));
        clear(stepBody).appendChild([stepSetup, stepAudience, stepContent, stepReview][step]());
      }
      function stepSetup() {
        var from = emSenderSelect(o, st.from_email); from.onchange = function () { st.from_email = from.value; };
        var fromName = input("text", st.from_name); fromName.oninput = function () { st.from_name = fromName.value; };
        var reply = input("email", st.reply_to, { placeholder: "e.g. hello@reyoz.com" }); reply.oninput = function () { st.reply_to = reply.value; };
        var provs = h("div.em-provs", ["brevo", "resend"].map(function (p) {
          var u = o.usage[p], okp = o.configured[p];
          return h("button.em-prov" + (st.provider === p ? ".on" : ""), { type: "button", disabled: !okp, onclick: function () { st.provider = p; provs.querySelectorAll(".em-prov").forEach(function (b) { b.classList.toggle("on", b.dataset.p === p); }); }, "data-p": p },
            h("b", humanise(p)), h("span.small.muted", okp ? u.today + " of " + u.cap + " used today" : o.keys && o.keys[p] ? "Switched off in Settings" : "Not set up"));
        }));
        return h("div.em-split", h("section.card.stack", h("h2", "Who it's from"),
          h("div.grid2", field("From name", fromName, "A person's name (\"Asjid from Reyoz\") gets more replies."), field("From address", from)),
          field("Replies go to", reply, "Replies land in your Gmail through your address forwarding.")),
          h("section.card.stack", h("h2", "Send through"), provs, h("p.small.muted", "Each service has its own free daily allowance. Opens and clicks are tracked the same way for both.")));
      }
      function stepAudience() {
        var cnt = h("div.em-count"), chips = h("div.em-tagchips");
        function show() { cnt.textContent = count == null ? "Counting…" : count + " contact" + (count === 1 ? "" : "s"); drawStepper(); }
        function recount() { count = null; show(); updCount(show); }
        var whoSeg = emSeg([["", "Opted in and prospects"], ["subscribed", "Opted in only"], ["prospect", "Prospects only (cold)"]], st.who, function (v) { st.who = v; recount(); });
        var srcChips = h("div.em-tagchips");
        function drawSrc() {
          clear(srcChips);
          Object.keys(LEAD_SOURCES).forEach(function (k) {
            var on = st.sources.indexOf(k) >= 0;
            srcChips.appendChild(h("button.em-tagchip" + (on ? ".on" : ""), { type: "button", onclick: function () {
              if (on) st.sources.splice(st.sources.indexOf(k), 1); else st.sources.push(k); drawSrc(); recount();
            } }, (on ? "✓ " : "") + LEAD_SOURCES[k]));
          });
        }
        drawSrc();
        function drawChips() {
          clear(chips);
          if (!allTags.length) chips.appendChild(h("p.small.muted", "Your contacts have no tags yet. ", h("a", { href: "#/email/contacts" }, "Add tags in Contacts"), " to send to a group, or send to everyone."));
          allTags.forEach(function (tg) {
            var on = st.tags.indexOf(tg) >= 0;
            chips.appendChild(h("button.em-tagchip" + (on ? ".on" : ""), { type: "button", onclick: function () {
              if (on) st.tags.splice(st.tags.indexOf(tg), 1); else st.tags.push(tg); drawChips(); count = null; show(); updCount(show);
            } }, (on ? "✓ " : "") + tg));
          });
        }
        drawChips(); show(); updCount(show);
        return h("div.em-split", h("section.card.stack", h("h2", "Who gets it"),
          h("div.field", h("label", null, "Contacts"), whoSeg),
          st.who === "prospect" || !st.who ? h("p.small.muted", "Cold prospects: keep the daily limit low (20–50) and use the Personal style, so it reads like a one-to-one email.") : null,
          h("div.field", h("label", null, "Found via", h("span.help", "Optional. None picked: any source.")), srcChips),
          h("label", null, "Tags"), h("p.small.muted", "Optional. With no tags picked, it goes to everyone above."), chips,
          st.tags.length > 1 ? h("div.field", h("label", null, "Contacts with"), emSeg([["any", "Any of these tags"], ["all", "All of these tags"]], st.match, function (m) { st.match = m; count = null; show(); updCount(show); })) : null),
          h("section.card.stack.em-countcard", h("span.small.muted", "This campaign goes to"), cnt, h("p.small.muted", "Unsubscribed, bounced, spam-reporting and invalid addresses are always left out.")));
      }
      function stepContent() {
        var prevBox = h("div");
        function showPrev() { clear(prevBox); if (st.template_id) prevBox.appendChild(h("div.em-bigthumb", emThumbOf(st.template_id))); else prevBox.appendChild(h("p.small.muted", "Pick a template to see it here.")); }
        var grid = h("div.em-pickgrid", tpls.map(function (t) {
          return h("button.em-pick" + (st.template_id === t._id ? ".on" : ""), { type: "button", "data-id": t._id, onclick: function () {
            st.template_id = t._id; grid.querySelectorAll(".em-pick").forEach(function (b) { b.classList.toggle("on", b.dataset.id === t._id); }); showPrev(); drawStepper();
          } }, emThumbOf(t._id), h("b.em-ellip", t.name), h("span.small.muted.em-ellip", t.subject || "No subject"));
        }));
        showPrev();
        return h("div.em-split", h("section.card.stack", h("div.spread", h("h2", "Which email"), h("a.btn.sm", { href: "#/email/templates/new/blank" }, icon("plus", 13), "New template")),
          tpls.length ? grid : h("p.small.muted", "No templates yet. Make one first, then come back."), h("p.small.muted", "The campaign keeps a copy of the template as it is when you start sending.")),
          h("section.card.stack", h("h2", "Preview"), prevBox));
      }
      function stepReview() {
        var lim = input("number", st.daily_limit, { min: 1 }); lim.oninput = function () { st.daily_limit = parseInt(lim.value, 10) || 1; est(); };
        var estEl = h("span.small.muted");
        function est() { estEl.textContent = count ? "About " + Math.max(1, Math.ceil(count / (st.daily_limit || 1))) + " day" + (Math.ceil(count / (st.daily_limit || 1)) > 1 ? "s" : "") + " to send to everyone." : ""; }
        est();
        var tpl = tpls.filter(function (t) { return t._id === st.template_id; })[0];
        function row(k, v, okk, goto) { return h("div.em-revrow", h("span.small.muted", k), h("b", v), okk ? h("span.hpill.ok", "OK") : h("button.btn.sm", { type: "button", onclick: function () { step = goto; draw(); } }, "Fix")); }
        var ready = done.setup() && done.audience() && done.content();
        var start = h("button.btn.primary", { type: "button", disabled: !ready, onclick: function () {
          busy(start, save(true).then(function (s) {
            return confirmBox("Start “" + s.name + "”?", "It goes to " + s.audience_count + " contacts through " + humanise(s.provider) + ", up to " + s.daily_limit + " a day. It can be paused but not undone.", "Start sending")
              .then(function (ok) { if (ok) return api("POST", EM + "/campaigns/" + cid + "/start").then(function () { toast("Sending started"); route(); }); });
          }));
        } }, "Start sending");
        var test = h("button.btn", { type: "button", disabled: !st.template_id, onclick: function () {
          ask({ title: "Send a test email", icon: "mail", ok: "Send test", text: "A copy of this campaign goes to one address, so you can check how it looks.",
            input: { label: "Send it to", type: "email", value: (me && me.email) || "", placeholder: "you@example.com",
              validate: function (v) { return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v) ? "" : "Enter a valid email address"; } },
            action: function (to) { return save(true).then(function () { return api("POST", EM + "/campaigns/" + cid + "/test", { to: to }); }); }
          }).then(function (to) { if (to) toast("Test queued: check " + to + " in a minute"); });
        } }, "Send a test");
        return h("div.em-split", h("div.stack", h("section.card.stack", h("h2", "Check everything"),
          row("From", (st.from_name || "") + " <" + st.from_email + "> via " + humanise(st.provider), done.setup(), 0),
          row("To", count == null ? "…" : count + " contacts" + (st.tags.length ? " tagged " + st.tags.join(st.match === "all" ? " + " : " or ") : " (everyone)"), done.audience(), 1),
          row("Email", tpl ? tpl.name + ": " + (tpl.subject || "") : "Not chosen", done.content(), 2)),
          h("section.card.stack", h("h2", "Speed"), field("Most emails per day", lim, "Start at 20–50 on a new domain and raise slowly."), estEl),
          ready ? null : h("p.warn-text", "Finish the steps marked Fix first, then Start sending.")),
          emTrackingCard(tr), (function () { nav.appendChild(test); nav.appendChild(start); return null; })());
      }
      updCount(function () { drawStepper(); });
      draw();
    }).catch(fail);
  }

  function emCampaignReport(box, o, c) {
    var acts = h("div.row");
    function act(label, cls, fn) { var b = h("button.btn" + (cls ? "." + cls : ""), { type: "button", onclick: function () { busy(b, fn()); } }, label); acts.appendChild(b); }
    if (c.status === "sending" || c.status === "paused") {
      act(c.status === "sending" ? "Pause" : "Resume", "", function () { return api("POST", EM + "/campaigns/" + c._id + "/" + (c.status === "sending" ? "pause" : "resume")).then(route); });
      act("Cancel campaign", "danger", function () { return confirmBox("Cancel this campaign?", "Emails not yet sent won't go out. What's been sent stays in the record.", "Cancel campaign", true).then(function (ok) { if (ok) return api("POST", EM + "/campaigns/" + c._id + "/cancel").then(route); }); });
    }
    box.appendChild(h("div.card.em-topbar", h("a.btn.sm.ghost", { href: "#/email/campaigns" }, "← Campaigns"), h("div.grow", h("b", c.name),
      h("div.small.muted", humanise(c.provider) + " · from " + c.from_email + " · started " + (c.started_at ? when(c.started_at) : "—"))), emPill(c.status), acts));
    if (c.status === "sending" || c.status === "paused") {
      var lim = input("number", c.daily_limit, { min: 1, style: "max-width:110px" });
      var saveLim = h("button.btn.sm", { type: "button", onclick: function () { busy(saveLim, api("PUT", EM + "/campaigns/" + c._id, { daily_limit: parseInt(lim.value, 10) || 1 }).then(function () { toast("Daily limit updated"); })); } }, "Save");
      box.appendChild(h("div.card.row.em-limrow", h("span", "Sending up to"), lim, h("span", "emails a day"), saveLim));
    }
    box.appendChild(h("div", emReport(c)));
    if (c.template_id) box.appendChild(h("details.card.em-design", h("summary", h("b", "The email"), h("span.small.muted", "Template as it looks now")), h("div.em-bigthumb", { style: "padding:0 16px 16px" }, emThumbOf(c.template_id))));
    var msgs = h("div"); box.appendChild(h("h3", "Every email in this campaign")); box.appendChild(msgs); emMessageList(msgs, { campaign_id: c._id });
  }

  function emReport(c) {
    var s = c.stats, sent = s.sent || 0, rep = c.report || { links: [], timeline: [] };
    var kpis = [["Sent", sent + " / " + c.total, null], ["Waiting", s.waiting, null], ["Delivered", s.delivered, emPct(s.delivered, sent)], ["Opened", s.opened, emPct(s.opened, sent)],
      ["Clicked", s.clicked, emPct(s.clicked, sent)], ["Replied", s.replied, emPct(s.replied, sent)], ["Unsubscribed", s.unsubscribed || 0, emPct(s.unsubscribed || 0, sent)],
      ["Bounced", s.bounced, emPct(s.bounced, sent)], ["Spam reports", s.complained, emPct(s.complained, sent)], ["Failed", s.failed, null]];
    var out = [h("div.em-kpis", kpis.map(function (k) { return h("div.card.em-kpi", h("span.small.muted", k[0]), h("b", String(k[1])), k[2] ? h("span.small.muted", k[2] + " of sent") : null); }))];
    if (s.complained && sent && s.complained / sent > 0.003) out.push(h("p.bad-text", "Spam reports are above 0.3%: Gmail starts sending your mail to spam above this. Pause and check who you're emailing."));
    if (rep.timeline.length) {
      var max = Math.max.apply(null, rep.timeline.map(function (d) { return d.sent || 1; }));
      out.push(h("section.card", h("h2", "Day by day"), h("div.em-days", rep.timeline.map(function (d) {
        return h("div.em-day", { title: d.day + ": " + d.sent + " sent, " + d.opened + " opened, " + d.clicked + " clicked, " + d.replied + " replied" },
          h("div.em-bars", [["sent", d.sent], ["opened", d.opened], ["clicked", d.clicked]].map(function (x) { return h("span.em-bar." + x[0], { style: "height:" + Math.max(2, 100 * x[1] / max) + "%" }); })),
          h("span.small.muted", d.day.slice(5)));
      })), h("div.row.small.muted", h("span.em-key.sent", "Sent"), h("span.em-key.opened", "Opened"), h("span.em-key.clicked", "Clicked"))));
    }
    if (rep.links.length) out.push(h("section.card.table-card", h("h2", { style: "padding:14px 16px 0" }, "Links clicked"), table(["Link", "Clicks", "People"], rep.links.map(function (l) {
      return { item: l, cells: [h("span.small.mono", l.url.length > 80 ? l.url.slice(0, 80) + "…" : l.url), l.clicks, l.people] };
    }))));
    return out;
  }
  // ----- compose a one-off email -----
  function emSend(box, o, rest) {
    api("GET", EM + "/templates").then(function (d) {
      clear(box);
      var mode = rest[0] ? "designed" : "plain";
      var to = input("text", "", { placeholder: "sam@acme.co.uk, jo@example.com" });
      var from = emSenderSelect(o, o.settings.senders.indexOf("hello@reyoz.com") >= 0 ? "hello@reyoz.com" : null);
      var fromName = input("text", o.settings.from_name, { placeholder: "e.g. Asjid from Reyoz" });
      var subject = input("text", "", { placeholder: "Subject" });
      var prov = o.configured.resend ? "resend" : "brevo", reply = input("email", o.settings.reply_to || "", { placeholder: "Optional" }), unsub = true;
      var tr = { track_opens: false, track_clicks: false, utm: true, bulk_headers: false };
      var edBox = h("div"), ed = null, modeBox = h("div"), optSum = h("span.small.muted");
      function sumOpts() { optSum.textContent = "Via " + humanise(prov) + " · " + (tr.track_opens || tr.track_clicks ? "tracking on" : "tracking off") + " · " + (unsub ? "unsubscribe link" : "no unsubscribe link"); }
      function makeEditor(m, content) {
        mode = m;
        if (m === "plain") { tr.track_opens = tr.track_clicks = false; tr.bulk_headers = false; } else { tr.track_opens = tr.track_clicks = true; tr.bulk_headers = true; }
        var text = content || (ed ? (ed.get().blocks.filter(function (b) { return b.type === "text"; })[0] || {}).text : "") || "Hi {{first_name|there}},\n\n";
        var start = m === "plain" ? { name: "One-off", mode: "blocks", style: { layout: "personal" }, blocks: [{ type: "text", text: text }] }
          : { name: "One-off", mode: "blocks", blocks: [emNewBlock("heading"), { type: "text", text: text }, emNewBlock("buttons")] };
        start.subject = subject.value;
        ed = emEditor(start, o, { subject: subject, plain: m === "plain", from: function () { return { name: fromName.value, email: from.value }; } });
        clear(edBox).appendChild(ed.el);
        clear(modeBox).appendChild(emSeg([["plain", "Plain message"], ["designed", "Designed email"]], m, function (v) { if (v !== mode) makeEditor(v); }));
        sumOpts();
      }
      function useTemplate() {
        if (!d.templates.length) return toast("No templates yet: make one under Templates", true);
        var dl = dialog("Use a template", h("div.em-pickgrid.em-pickdlg", d.templates.map(function (t) {
          return h("button.em-pick", { type: "button", onclick: function () {
            dl.close();
            api("GET", EM + "/templates/" + t._id).then(function (full) {
              if (mode !== "designed") makeEditor("designed");
              subject.value = full.subject || subject.value; ed.load(Object.assign(full, { name: "One-off" })); toast("“" + t.name + "” loaded: change anything for this email");
            }).catch(fail);
          } }, emThumbOf(t._id), h("b.em-ellip", t.name));
        })), [["Cancel", "", function (c) { c(); }]]);
      }
      var optsBox = h("details.card.em-design", h("summary", h("b", "Delivery options"), optSum), h("div.stack", { style: "margin-top:12px" },
        h("div.grid2", h("div.field", h("label", null, "Send through"), emProviderSeg(o, prov, function (p) { prov = p; sumOpts(); })), field("Replies go to", reply)),
        switchEl("Unsubscribe link at the bottom (keep on for marketing and cold emails)", unsub, function (e) { unsub = e.target.checked; sumOpts(); })));
      optsBox.addEventListener("toggle", function () {
        if (optsBox.open && !optsBox.dataset.t) { optsBox.dataset.t = "1"; var tc = emTrackingCard(tr); tc.classList.remove("card"); tc.addEventListener("change", sumOpts); optsBox.querySelector(".stack").appendChild(tc); }
      });
      function row(label, el, extra) { return h("div.em-crow", h("label.em-clabel", label), h("div.em-cfield", el), extra || null); }
      box.appendChild(h("section.card.em-compose",
        h("div.spread.em-chead", h("b", "New email"), h("div.row", modeBox, h("button.btn.sm", { type: "button", onclick: useTemplate }, "Use a template"))),
        row("To", to), row("From", h("div.em-fromrow", fromName, from)), row("Subject", subject), h("div.em-crow.em-cchips", h("span"), emVarChips(subject))));
      box.appendChild(optsBox);
      box.appendChild(edBox);
      if (rest[0]) api("GET", EM + "/templates/" + rest[0]).then(function (full) { makeEditor("designed"); subject.value = full.subject || ""; ed.load(Object.assign(full, { name: "One-off" })); }).catch(function (e) { fail(e); makeEditor("plain"); });
      else makeEditor("plain");
      var testBtn = h("button.btn", { type: "button", onclick: function () { emSendTestDialog(o, ed.get); } }, "Send test");
      var send = h("button.btn.primary", { type: "button", onclick: function () {
        var list = to.value.split(/[\s,;]+/).filter(Boolean);
        if (!list.length) { to.focus(); return toast("Add at least one address", true); }
        if (!subject.value.trim()) { subject.focus(); return toast("Add a subject", true); }
        busy(send, api("POST", EM + "/send", Object.assign({}, ed.get(), tr, { to: list, provider: prov, from_email: from.value, from_name: fromName.value, reply_to: reply.value,
          unsubscribe: unsub })).then(function (r) {
          toast(r.queued + " queued" + (r.skipped.length ? ", " + r.skipped.length + " skipped (" + r.skipped.map(function (x) { return x.email + ": " + x.reason; }).join("; ") + ")" : ""));
          location.hash = "#/email/sent";
        }));
      } }, "Send");
      box.appendChild(h("div.sticky-save", optSum.cloneNode(true), h("div.row", testBtn, send)));
      var footSum = box.querySelector(".sticky-save > span");
      var origSum = sumOpts; sumOpts = function () { origSum(); if (footSum) footSum.textContent = optSum.textContent; };
      sumOpts();
    }).catch(fail);
  }

  // ----- sent log -----
  function emMessageDrawer(mid) {
    api("GET", EM + "/messages/" + mid).then(function (m) {
      var resendBtn = h("button.btn.sm", { type: "button", onclick: function () { busy(resendBtn, api("POST", EM + "/messages/" + mid + "/resend").then(function () { toast("Queued again"); })); } }, "Send again");
      var d = drawer(m.subject || "(no subject)", m.to, resendBtn);
      d.body.appendChild(section("Details", h("div.stack.small", h("div", emPill(m.status), " via ", humanise(m.provider), " · from ", m.from_email),
        h("div", "Created ", when(m.created_at), m.sent_at ? " · sent " + when(m.sent_at) : ""),
        m.opened_at ? h("div", "Opened ", when(m.opened_at), m.opens > 1 ? " (" + m.opens + " times)" : "") : null,
        m.clicked_at ? h("div", "Clicked ", when(m.clicked_at), m.clicks > 1 ? " (" + m.clicks + " clicks)" : "") : null,
        m.replied_at ? h("div", "Replied ", when(m.replied_at)) : null, m.unsubscribed_at ? h("div.warn-text", "Unsubscribed ", when(m.unsubscribed_at)) : null,
        m.error ? h("div.bad-text", m.error) : null, m.deferred ? h("div.warn-text", "Waiting: " + m.deferred) : null)));
      if ((m.click_log || []).length) d.body.appendChild(section("Clicks", h("div.stack.small", m.click_log.slice().reverse().map(function (c) { return h("div", when(c.at), " · ", h("span.mono", c.url.length > 60 ? c.url.slice(0, 60) + "…" : c.url)); }))));
      if ((m.events || []).length) d.body.appendChild(section("Events", h("div.stack.small", m.events.map(function (e) { return h("div", humanise(e.type), " · ", when(e.at)); }))));
      d.body.appendChild(section("Email", emFrame(m.html, 560)));
    }).catch(fail);
  }
  function emMessageList(box, filt) {
    var status = "", q = "", list = h("div", skTable(6)), page = 0;
    function load() {
      var qs = "campaign_id=" + encodeURIComponent(filt.campaign_id || "") + "&status=" + status + "&q=" + encodeURIComponent(q) + "&page=" + page;
      api("GET", EM + "/messages?" + qs).then(function (d) {
        clear(list);
        if (!d.total) return list.appendChild(emptyState("list", "Nothing sent yet", "Campaign emails and one-off emails appear here with opens, clicks and replies."));
        list.appendChild(h("div.card.table-card", table(["To", "Subject", "Campaign", "Status", "Opens", "Clicks", "When"], d.messages.map(function (m) {
          return { item: m, cells: [h("b", m.to), h("span.small", m.subject || "—"), m.campaign_name || (m.campaign_id ? "—" : "One-off"),
            h("span", emPill(m.status), m.replied_at ? h("span.hpill.ok", " Replied") : null, m.unsubscribed_at ? h("span.hpill.muted", " Unsubscribed") : null),
            m.opens || 0, m.clicks || 0, ago(m.sent_at || m.created_at)] };
        }), function (m) { emMessageDrawer(m._id); })));
        if (d.total > 100) list.appendChild(h("div.row", h("button.btn.sm", { type: "button", disabled: page === 0, onclick: function () { page--; load(); } }, "Newer"),
          h("span.small.muted", "Page " + (page + 1) + " of " + Math.ceil(d.total / 100)), h("button.btn.sm", { type: "button", disabled: (page + 1) * 100 >= d.total, onclick: function () { page++; load(); } }, "Older")));
      }).catch(fail);
    }
    var st = select([["", "Any status"]].concat(["queued", "sent", "delivered", "opened", "clicked", "bounced", "complained", "failed", "skipped", "cancelled"].map(function (s) { return [s, humanise(s)]; })), "",
      { onchange: function () { status = st.value; page = 0; load(); } });
    box.appendChild(h("div.row.em-filters", searchBox("Search by recipient", emDebounce(function (v) { q = v; page = 0; load(); }, 300)), st));
    box.appendChild(list);
    load();
  }
  function emSent(box, o, rest) {
    clear(box);
    var which = rest[0] === "app" ? "app" : "mine", area = h("div");
    box.appendChild(h("div", { style: "margin-bottom:12px" }, emSeg([["mine", "Campaigns and one-off emails"], ["app", "App emails (codes, lead alerts)"]], which, function (w) { location.hash = "#/email/sent" + (w === "app" ? "/app" : ""); })));
    box.appendChild(area);
    if (which === "mine") return emMessageList(area, {});
    area.appendChild(skTable(6));
    api("GET", EM + "/system").then(function (d) {
      clear(area);
      if (!d.total) return area.appendChild(emptyState("list", "No app emails yet", "Sign-up codes, password resets and lead alerts the app sends appear here."));
      area.appendChild(h("p.small.muted", "Codes and reset links are hidden."));
      area.appendChild(h("div.card.table-card", table(["To", "Subject", "Kind", "Status", "Via", "When"], d.emails.map(function (e) {
        return { item: e, cells: [h("b", e.to || "—"), h("span.small", e.subject), humanise(e.kind || "alert"), emPill(e.status), e.via ? humanise(e.via) : "—", ago(e.sent_at || e.at)] };
      }), function (e) { dialog(e.subject, [h("p.small.muted", "To " + (e.to || "—") + " · " + when(e.at) + (e.error ? " · " + e.error : "")), h("pre.em-pre", e.body || "")]); })));
    }).catch(fail);
  }

  // ----- inbox (coming soon: received mail goes to Gmail) -----
  function emInbox(box, o) {
    clear(box);
    box.appendChild(h("section.card.em-soon", h("span.em-soon-ic", icon("mail", 26)), h("h2", "Inbox is coming soon"),
      h("p.muted", "Mail sent to your @reyoz.com addresses (hello@, support@, news@ and the rest) arrives in your Gmail, including replies to your campaigns. Read and answer it there for now."),
      h("p.small.muted", "Replies to campaign emails are still counted here under Campaigns when the Cloudflare email copy is switched on later."),
      h("a.btn.primary", { href: "https://mail.google.com/", target: "_blank", rel: "noopener" }, "Open Gmail")));
  }

  // ----- settings -----
  function emSettings(box, o) {
    clear(box);
    var s = o.settings;
    var fromName = input("text", s.from_name), senders = h("textarea", { rows: 4 }), reply = input("email", s.reply_to || ""), footer = h("textarea", { rows: 3 });
    senders.value = s.senders.join("\n"); footer.value = s.footer;
    var capB = input("number", s.caps.brevo, { min: 0 }), capR = input("number", s.caps.resend, { min: 0 });
    var off = (s.off || []).slice(), keys = o.keys || o.configured;
    function useSwitch(p) {
      var el = switchEl("Send through " + humanise(p), keys[p] && off.indexOf(p) < 0, function (e) {
        off = off.filter(function (x) { return x !== p; }).concat(e.target.checked ? [] : [p]);
      });
      if (!keys[p]) { el.querySelector("input").disabled = true; el.title = "Its API key isn't on the server"; }
      return el;
    }
    var save = h("button.btn.primary", { type: "button", onclick: function () {
      busy(save, api("PUT", EM + "/settings", { from_name: fromName.value, senders: senders.value.split(/[\s,]+/).filter(Boolean), reply_to: reply.value, footer: footer.value,
        caps: { brevo: parseInt(capB.value, 10) || 0, resend: parseInt(capR.value, 10) || 0 }, off: off }).then(function () { toast("Saved"); route(); }));
    } }, "Save settings");
    function status(ok, yes, no, tone) { return h("span.hpill." + (ok ? "ok" : tone || "warn"), ok ? yes : no); }
    box.appendChild(h("div.em-split",
      h("div.stack", h("section.card.stack", h("h2", "Sending"), field("From name", fromName, "A person's name (\"Asjid from Reyoz\") feels personal and gets more replies."),
        field("From addresses", senders, "One per line, on " + o.sender_domains.join(", ") + ". Both services can send from any address on it."),
        field("Default reply-to", reply, "Where replies go if a campaign doesn't set one, e.g. hello@reyoz.com (lands in your Gmail)."),
        field("Footer", footer, "Shown at the bottom of every email that has an unsubscribe link.")),
        h("section.card.stack", h("h2", "Daily limits for campaigns and one-off emails"),
          h("p.small.muted", "Counted together with the app's own emails (sign-up codes, lead alerts). Keep these under the free allowance so the app always has room: Brevo allows " + o.usage.brevo.free + " a day, Resend " + o.usage.resend.free + "."),
          h("div.grid2", field("Brevo per day", capB, "Sent today: " + o.usage.brevo.today), field("Resend per day", capR, "Sent today: " + o.usage.resend.today)))),
      h("div.stack", h("section.card.stack", h("h2", "Services"),
        h("p.small.muted", "Switch one off (say, while its account is suspended) and everything goes through the other: campaigns, one-off emails and the app's own emails (sign-in codes, alerts). Emails already queued for it are sent by the other one. Its key stays on the server, so switching it back on is instant."),
        useSwitch("brevo"), useSwitch("resend")),
        h("section.card.stack", h("h2", "Connections"),
        h("div.spread", h("span", "Brevo API key"), status(keys.brevo, "Set", "Missing")),
        h("div.spread", h("span", "Resend API key"), status(keys.resend, "Set", "Missing")),
        h("div.spread", h("a", { href: "#/storage" }, "Image storage"), status(o.storage !== "disk", o.storage === "s3" ? "Amazon S3" : "Cloudflare R2", "On this server", "muted")),
        h("div.spread", h("span", "Delivery events from Resend"), status(o.webhooks_ready.resend, "Ready", "Set RESEND_WEBHOOK_SECRET")),
        h("div.spread", h("span", "Delivery events from Brevo"), status(o.webhooks_ready.brevo, "Ready", "Set BREVO_WEBHOOK_TOKEN")),
        h("div.spread", h("span", "Copies of received mail (optional)"), status(o.webhooks_ready.inbound, "Ready", "Not used: mail goes to Gmail", "muted")),
        h("p.small.muted", "Opens and clicks are tracked by Reyoz itself, whichever service sends.")),
        h("section.card.stack", h("h2", "Addresses to paste elsewhere"),
          h("div.field", h("label", null, "Resend › Webhooks › Endpoint"), h("div.row", h("code.small", o.webhooks.resend), copyBtn(function () { return o.webhooks.resend; }))),
          h("div.field", h("label", null, "Brevo › Transactional › Settings › Webhook"), h("div.row", h("code.small", o.webhooks.brevo), copyBtn(function () { return o.webhooks.brevo; }))),
          h("p.small.muted", "Step-by-step setup: docs/email-routing.md in the code.")))));
    box.appendChild(h("div.sticky-save", h("span.small.muted", "Applies to new emails."), save));
  }

  var EM_VIEWS = { campaigns: emCampaigns, send: emSend, templates: emTemplates, contacts: emContacts, sent: emSent, inbox: emInbox, settings: emSettings };

  // ---------- audit ----------
  function viewAudit() {
    var PER = 50, box = h("div", skTable(5)), foot = h("div.row.pf-pager", { style: "padding:12px 16px;border-top:1px solid var(--line)" });
    foot.hidden = true;
    main.appendChild(h("div", header("Audit log", "Every change made here, newest first."), h("div.card.table-card", box, foot)));
    load(1);
    function load(page) {
      return api("GET", "/api/platform/audit?limit=" + PER + "&page=" + page).then(function (d) {
        clear(box); clear(foot);
        if (!d.entries.length) { foot.hidden = true; return box.appendChild(emptyState("list", "Nothing yet", "Changes made in the platform admin appear here.")); }
        box.appendChild(table(["When", "Who", "What", "Target", "Details"], d.entries.map(function (e) {
          var det = JSON.stringify(e.details || {});
          return { item: e, cells: [h("span.nowrap", { title: when(e.at) }, ago(e.at)), h("span.small", e.email || e.user_id), humanise(e.action.replace(/\./g, " ")),
            h("span.mono.small", e.target || ""), h("span.small.muted.pf-det", det.length > 140 ? det.slice(0, 140) + "…" : det)] };
        })));
        var from = (d.page - 1) * d.limit + 1, to = from + d.entries.length - 1;
        function go(label, to_, off) {
          return h("button.btn.sm", { type: "button", disabled: off, onclick: function (e) {
            e.currentTarget.disabled = true;
            load(to_).then(function () { window.scrollTo(0, 0); });
          } }, label);
        }
        foot.hidden = false;
        foot.appendChild(h("span.small.muted", from + "–" + to + " of " + d.total));
        foot.appendChild(h("span.grow"));
        if (d.pages > 1) {
          foot.appendChild(go("First", 1, d.page <= 1));
          foot.appendChild(go("Previous", d.page - 1, d.page <= 1));
          foot.appendChild(h("span.small", "Page " + d.page + " of " + d.pages));
          foot.appendChild(go("Next", d.page + 1, d.page >= d.pages));
          foot.appendChild(go("Last", d.pages, d.page >= d.pages));
        }
      }).catch(fail);
    }
  }

  // Pages kept in their own files (campaigns.js, campaign-dialer.js) build with these helpers and add their routes
  // here; those scripts load right after this one, before boot() has answered and routed.
  window.ReyozPlatform = {
    h: h, api: api, request: request, toast: toast, fail: fail, busy: busy, clear: clear, header: header, field: field,
    input: input, select: select, switchEl: switchEl, icon: icon, dialog: dialog, emptyState: emptyState, table: table,
    filterTabs: filterTabs, kpi: kpi, ago: ago, when: when, humanise: humanise, skForm: skForm, skTable: skTable,
    createCallSession: createCallSession, isCallEnded: isCallEnded, fmtDur: fmtDur,
    renderCallInsightCard: renderCallInsightCard, routes: routes, cleanups: cleanups, main: main
  };

  boot();
})();
