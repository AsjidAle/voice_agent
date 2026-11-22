/* Platform admin (the SaaS operator): a small hash-routed single-page app. No build step, no dependencies.
   Looks like the owner dashboard: it uses /admin/app.css and adds only what's missing in app.css. */
(function () {
  "use strict";

  var TOKEN_KEY = "va_platform_token";
  var main = document.getElementById("main");
  var me = null;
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
  function api(method, path, body) {
    var headers = {};
    if (token) headers.Authorization = "Bearer " + token;
    if (body !== undefined) headers["Content-Type"] = "application/json";
    return fetch(path, { method: method, headers: headers, body: body === undefined ? undefined : JSON.stringify(body) })
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (data) {
          if (r.status === 401 && token && path.indexOf("/api/auth/login") !== 0) { logout(); throw new Error("Please log in again"); }
          if (!r.ok) { var e = new Error(errText(data.detail) || "Request failed (" + r.status + ")"); e.status = r.status; throw e; }
          return data;
        });
      });
  }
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
      if (!shown.length) { menu.appendChild(h("div.rs-empty", q ? "No options" : "Nothing left to choose")); return; }
      if (focused >= shown.length) focused = shown.length - 1;
      shown.forEach(function (o, i) {
        menu.appendChild(h("div.rs-opt", { role: "option", id: menu.id + "-" + i,
          class: "rs-opt" + (i === focused ? " focused" : "") + (o.selected ? " selected" : "") + (o.disabled ? " off" : ""),
          "aria-selected": String(o.selected), "aria-disabled": o.disabled ? "true" : null,
          onmousedown: function (e) { e.preventDefault(); choose(i); },
          onmousemove: function () { if (focused !== i) { focused = i; mark(); } } }, o.textContent));
      });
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
    home: "M3 10.5 12 3l9 7.5M5 9v11h5v-6h4v6h5V9",
    org: "M4 21V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v16M16 9h2a2 2 0 0 1 2 2v10M3 21h18M8 7h4M8 11h4M8 15h4",
    users: "M16 19v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1M9.5 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M21 19v-1a4 4 0 0 0-3-3.9M15.5 3.1a3.5 3.5 0 0 1 0 6.8",
    layers: "M12 3 3 8l9 5 9-5zM3 13l9 5 9-5M3 17.5l9 5 9-5",
    tag: "M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9zM7.5 7.5h.01",
    gift: "M4 11h16v10H4zM3 7h18v4H3zM12 7v14M12 7S10.5 3 8 3a2 2 0 0 0 0 4M12 7s1.5-4 4-4a2 2 0 0 1 0 4",
    card: "M3 6h18v12H3zM3 10h18M7 15h3",
    list: "M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01",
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
    return h("div.ftabs", { role: "tablist" }, items.map(function (it) {
      return h("button", { type: "button", role: "tab", "aria-selected": String(it[0] === current), onclick: function () { onpick(it[0]); } },
        it[1], it[2] != null ? h("span.fcount", String(it[2])) : null);
    }));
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
  function section(title, kids) { return h("section.dr-section", h("h3", title), kids); }

  /** Modal dialog. buttons: [[label, "primary"|"danger"|"", fn(close)]]. */
  function dialog(title, content, buttons) {
    var dlg = document.getElementById("dialog"), body = clear(document.getElementById("dialog-body"));
    function close() { if (dlg.open) dlg.close(); }
    body.appendChild(h("h2", { id: "dialog-title", style: "margin-top:0" }, title));
    body.appendChild(h("div.stack", content));
    body.appendChild(h("div.row.end", { style: "margin-top:16px" }, (buttons || [["OK", "primary", close]]).map(function (b) {
      return h("button.btn" + (b[1] ? "." + b[1] : ""), { type: "button", onclick: function (e) { b[2](close, e.currentTarget); } }, b[0]);
    })));
    dlg.showModal ? dlg.showModal() : dlg.setAttribute("open", "");
    return { close: close, body: body };
  }
  function confirmBox(title, text, okLabel, danger) {
    return new Promise(function (resolve) {
      dialog(title, h("p", text), [["Cancel", "", function (c) { c(); resolve(false); }],
        [okLabel || "OK", danger ? "danger" : "primary", function (c) { c(); resolve(true); }]]);
    });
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
  function showTempPassword(email, temp) {
    if (!temp) return toast(email + " already has an account; they'll see it when they log in");
    dialog("Share this one-time password", [h("p", "Send these to " + email + ". They'll choose their own password when they log in at /admin/."),
      h("div.token.mono", temp), h("div.row", copyBtn(function () { return "Email: " + email + "\nOne-time password: " + temp; }, "Copy both"))]);
  }

  // ---------- routing ----------
  var routes = { overview: viewOverview, orgs: viewOrgs, users: viewUsers, plans: viewPlans, coupons: viewCoupons,
    referrals: viewReferrals, billing: viewBilling, audit: viewAudit, system: viewSystem, questions: viewQuestions, identity: viewIdentity, facts: viewFacts };
  function route() {
    cleanups.splice(0).forEach(function (f) { try { f(); } catch (e) { /* ignore */ } });
    var parts = location.hash.replace(/^#\/?/, "").split("/");
    var name = parts[0] || "overview";
    var signedIn = !!(token && me);
    document.getElementById("top").hidden = !signedIn;
    document.getElementById("nav").hidden = !signedIn;
    document.body.classList.toggle("pf-out", !signedIn);
    clear(main);
    if (!signedIn) return token ? null : viewLogin();
    if (me.must_change_password) return viewChangePassword();
    document.querySelectorAll("#nav .side-scroll a").forEach(function (a) {
      if (a.getAttribute("href") === "#/" + name) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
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
    api("GET", "/api/platform/me").then(function (u) { setMe(u); route(); loadProvider(); })
      .catch(function (e) { if (e.status === 403) { toast("This account isn't a platform admin", true); } logout(); });
  }
  function logout() { token = null; me = null; store(TOKEN_KEY, null); route(); }
  function loadProvider() {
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
        token = r.token; store(TOKEN_KEY, token); setMe(r.user); loadProvider();
        if (!location.hash || location.hash === "#/") location.hash = "#/overview"; else route();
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
    var box = h("div", h("p.muted", "Loading…"));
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
    var box = h("div", h("p.muted", "Loading…"));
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
    var tabsBox = h("div"), tableBox = h("div"), timer;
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
            h("div", h("b", o.name || "Unnamed", o.suspended ? h("span.status-pill.bad.pf-ml", "Suspended") : null),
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
    dialog("New organisation", [field("Business name", name), field("Website", site, "Optional. Leave it blank and we won't read anything yet."),
      field("Region", region), field("Owner's email", email, "They get a one-time password if they're new."), field("Owner's name", owner), field("Plan", planSel)],
    [["Cancel", "", function (c) { c(); }], ["Create", "primary", function (c, btn) {
      busy(btn, api("POST", "/api/platform/orgs", { name: name.value, website: site.value || null, region: region.value, owner_email: email.value,
        owner_name: owner.value, plan_id: planSel.value || null }).then(function (r) {
        c(); toast("Created " + r.org.name);
        showTempPassword(r.owner.email, r.owner.temp_password);
        location.hash = "#/orgs/" + r.org.id;
      }));
    }]]);
    name.focus();
  }

  function openOrg(id, reload) {
    var d = drawer("Organisation", null);
    d.body.appendChild(h("p.muted", "Loading…"));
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

      body.appendChild(section("Plan", planEditor(x, act)));
      body.appendChild(section("Features and limits for this organisation", overridesEditor(x, act)));
      body.appendChild(section("Chat widget", widgetEditor(x, act)));
      body.appendChild(section("People", membersEditor(x, act)));
      body.appendChild(section("Credit", creditEditor(x, act)));
      body.appendChild(section("Referrals", referralBox(x, refresh)));
      body.appendChild(section("Billing history", x.events.length ? h("ul.pf-events", x.events.map(function (e) {
        return h("li", h("b", humanise(e.type.replace(/\./g, " "))), h("span.muted.small", " · " + (e.provider || "—") + " · " + when(e.at)));
      })) : h("p.muted.small", "Nothing yet.")));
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
    var text = input("text", f.text || "", { maxlength: 80, placeholder: "e.g. Hartley Roofing · Est. 1998" });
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
    return h("div.stack",
      h("p.muted.small", "Only you can change these. The business sees the result on its website but can't edit it."),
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
    var email = input("email", "", { placeholder: "name@business.co.uk", "aria-label": "Email" });
    var role = select([["rep", "Rep"], ["manager", "Manager"], ["owner", "Owner"]], "rep", { "aria-label": "Role" });
    var add = h("form.pf-add", { onsubmit: function (e) {
      e.preventDefault();
      act(add.querySelector("button"), "POST", "/api/platform/orgs/" + id + "/members", { email: email.value, role: role.value }, function (r) {
        showTempPassword(r.email, r.temp_password);
      });
    } }, email, h("div.pf-role", role), h("button.btn.sm", { type: "submit" }, "Add"));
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
    var q = "", rows = [], tableBox = h("div"), timer;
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
      }
      function patch(body) {
        api("PATCH", "/api/platform/users/" + u.id, body).then(function (u2) { toast("Saved"); render(u2); load(); }).catch(function (e) { fail(e); render(u); });
      }
      render(u);
    }
    load();
  }

  // ---------- plans ----------
  function viewPlans() {
    var grid = h("div.pf-plans");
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
        grid.appendChild(h("p.muted.small", "New businesses don't get a free trial: they set up and test for free, and pay to go live. "
          + (d.intro_offer ? "At checkout they get " + d.intro_offer.charAt(0).toLowerCase() + d.intro_offer.slice(1) + " (monthly plans)." : "")));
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
        var d = drawer(p ? "Edit " + p.name : "New plan", p ? "Changes apply to everyone on it straight away." : null);
        d.body.appendChild(h("div.stack", { style: "padding-top:16px" }, f.el,
          h("div.checks", h("label", hl, "Highlight it (\"most popular\")"), h("label", cs, "Contact sales instead of a price")),
          h("div.pf-grid2", field("Order", sort, "Lower comes first")),
          h("details.pf-details", h("summary", "Payment provider price ids"),
            h("p.muted.small", "Optional. Without them a matching price is created at Stripe or Paddle the first time someone buys."),
            h("div.pf-grid2", field("Stripe monthly", sm), field("Stripe yearly", sy), field("Paddle monthly", pm), field("Paddle yearly", py), field("Polar monthly product", om), field("Polar yearly product", oy))),
          switchEl("Available to buy", active.checked, function (e) { active.checked = e.target.checked; }),
          h("div.row.end",
            p ? h("button.btn.danger", { type: "button", onclick: function (e) {
              var btn = e.currentTarget;
              confirmBox(p.in_use ? "Archive " + p.name + "?" : "Delete " + p.name + "?", p.in_use ? "It's in use, so it's archived: nobody new can choose it and current organisations keep it." : "Nobody uses it, so it's deleted.", p.in_use ? "Archive" : "Delete", true)
                .then(function (ok) { if (ok) busy(btn, api("DELETE", "/api/platform/plans/" + p.id).then(function (r) { toast(r.archived ? "Archived" : "Deleted"); d.close(); load(); })); });
            } }, p.in_use ? "Archive" : "Delete") : null,
            h("button.btn.primary", { type: "button", onclick: function (e) {
              var body = Object.assign(f.value(), { highlighted: hl.checked, contact_sales: cs.checked, active: active.checked, sort: parseInt(sort.value, 10) || 0,
                provider_price_ids: { stripe: { month: sm.value, year: sy.value }, paddle: { month: pm.value, year: py.value }, polar: { month: om.value, year: oy.value } } });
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
    var q = "", tab = "active", rows = [], tabsBox = h("div"), tableBox = h("div");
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
    var progBox = h("div"), ovBox = h("div"), listBox = h("div"), tabsBox = h("div"), tab = "", data = { referrals: [], overrides: [] };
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
  function viewBilling() {
    var box = h("div", h("p.muted", "Loading…"));
    main.appendChild(h("div", header("Billing settings", "Which payment provider takes the money. Secret keys stay on the server (environment variables), never here."), box));
    api("GET", "/api/platform/billing/provider").then(function (s) {
      clear(box);
      provCard.s = s;
      function yes(v) { return v ? h("span.status-pill.ok", "Set") : h("span.status-pill.bad", "Missing"); }
      var P = s.providers;
      box.appendChild(h("div.pf-providers",
        provCard("manual", "Manual (no payments)", s.active, true, [h("p.small.muted", "Plans activate as soon as they're chosen. For testing, and for enterprise customers you invoice yourself.")]),
        provCard("stripe", "Stripe", s.active, P.stripe.configured, [
          h("dl.dgrid", h("div", h("dt", "STRIPE_SECRET_KEY"), h("dd", yes(P.stripe.secret_key), P.stripe.test_keys ? h("span.status-pill.warn.pf-ml", "Test keys") : null)),
            h("div", h("dt", "STRIPE_WEBHOOK_SECRET"), h("dd", yes(P.stripe.webhook_secret)))),
          webhookBox(s.webhook_urls.stripe, "In Stripe: Developers > Webhooks > Add endpoint. Events: checkout.session.completed, customer.subscription.created, customer.subscription.updated, customer.subscription.deleted, invoice.paid, invoice.payment_failed. Copy the signing secret (whsec_...) into STRIPE_WEBHOOK_SECRET.")]),
        provCard("paddle", "Paddle", s.active, P.paddle.configured, [
          h("dl.dgrid", h("div", h("dt", "PADDLE_API_KEY"), h("dd", yes(P.paddle.api_key))), h("div", h("dt", "PADDLE_WEBHOOK_SECRET"), h("dd", yes(P.paddle.webhook_secret))), h("div", h("dt", "PADDLE_CLIENT_TOKEN"), h("dd", yes(P.paddle.client_token))),
            h("div", h("dt", "PADDLE_ENV"), h("dd", humanise(P.paddle.env)))),
          webhookBox(s.webhook_urls.paddle, "In Paddle: Developer tools > Notifications > New destination. Events: subscription.* and transaction.completed, transaction.payment_failed. Copy the secret key into PADDLE_WEBHOOK_SECRET. In Checkout > Checkout configuration set the default payment link to " + (P.paddle.pay_page || "/pay") + " (live: the domain must be approved first). Full steps: docs/billing.md.")]),
        provCard("polar", "Polar", s.active, P.polar.configured, [
          h("dl.dgrid", h("div", h("dt", "POLAR_ACCESS_TOKEN"), h("dd", yes(P.polar.access_token))), h("div", h("dt", "POLAR_WEBHOOK_SECRET"), h("dd", yes(P.polar.webhook_secret))),
            h("div", h("dt", "POLAR_ENV"), h("dd", humanise(P.polar.env)))),
          webhookBox(s.webhook_urls.polar, "In Polar: Settings > Webhooks > Add endpoint. Format: Raw. Events: every subscription.* event and order.paid. Copy the secret (whsec_...) into POLAR_WEBHOOK_SECRET. Full steps: docs/payment-failover/README.md.")])));
      box.insertBefore(h("section.card",
        h("h2", { style: "margin-top:0" }, "Payment provider for new sign-ups"),
        h("p.small.muted", "New checkouts and trials go through the provider you pick. Businesses already paying stay on theirs, so their invoices, cancellations and webhooks keep working. If a provider stops working for you, switch here first, then Retire it below to move its paying businesses over."),
        h("div.pf-switch", { role: "radiogroup", "aria-label": "Payment provider" }, [["paddle", "Paddle"], ["polar", "Polar"], ["stripe", "Stripe"], ["manual", "Manual (no payments)"]].map(function (o) {
          var ready = o[0] === "manual" || P[o[0]].configured;
          return h("label.pf-opt" + (s.active === o[0] ? ".on" : "") + (ready ? "" : ".off"),
            h("input", { type: "radio", name: "pf-provider", checked: s.active === o[0], disabled: !ready, onchange: function () {
              if (!confirm("Switch new sign-ups and checkouts to " + o[1] + "? Existing subscriptions are not moved.")) { viewBilling2(); return; }
              api("PUT", "/api/platform/billing/provider", { active: o[0] }).then(function () { toast("New checkouts now use " + o[1]); viewBilling2(); }).catch(fail);
            } }),
            h("span", h("b", o[1]), h("small.muted", ready ? (s.active === o[0] ? "In use" : "Ready") : "Add its keys on the server first")));
        }))), box.firstChild);
    }).catch(fail);
    function provCard(key, title, active, configured, kids) {
      var S = provCard.s || {}, retired = (S.retired || []).indexOf(key) !== -1, subs = (S.subscribers || {})[key] || 0;
      var pill = retired ? h("span.status-pill.bad", "Retired")
        : key === active ? h("span.status-pill." + (configured ? "ok" : "bad"), configured ? "Active" : "Active, not set up")
        : h("span.status-pill.muted", configured ? "Ready" : "Not set up");
      var foot = key === "manual" ? null : h("div.spread", { style: "margin-top:12px;gap:10px;flex-wrap:wrap" },
        h("span.small.muted", subs + " paying business" + (subs === 1 ? "" : "es") + " on " + title),
        key === active ? null : h("button.btn.sm" + (retired ? "" : ".danger"), { type: "button", onclick: function (e) {
          var msg = retired ? "Bring " + title + " back? Businesses still on it keep paying there as normal."
            : "Retire " + title + "? Use this if the account is restricted or down. The " + subs + " business" + (subs === 1 ? "" : "es") +
              " paying through it will be asked to re-enter their card with " + (S.active || "the active provider") +
              " (no charge until their paid period ends), and their " + title + " subscription is then cancelled.";
          if (!confirm(msg)) return;
          busy(e.currentTarget, api("PUT", "/api/platform/billing/retired", { provider: key, retired: !retired })
            .then(function () { toast(retired ? title + " is back" : title + " retired"); viewBilling2(); }));
        } }, retired ? "Bring back" : "Retire"));
      return h("section.card.pf-prov" + (key === active ? ".on" : ""), h("div.spread", h("h2", { style: "margin:0" }, title), pill), kids, foot);
    }
    function webhookBox(url, help) {
      return h("div.field", { style: "margin-top:12px" }, h("label", "Webhook URL"), h("div.row", h("code.pf-url", url), copyBtn(function () { return url; })), h("p.small.muted", { style: "margin-top:6px" }, help));
    }
  }

  // ---------- questions (app/questions.py) ----------
  /** Which details every business's assistant must collect, and which facts every business must fill in. */
  function viewQuestions() {
    var box = h("div", h("p.muted", "Loading…"));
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

  // ---------- the assistant's identity (app/identity.py) ----------
  /** Who the assistant is, for every business: its name, that it's an AI, who made it, privacy and so on.
   *  Each item: how callers ask it, the answer, and whether the platform answers it or each business fills it in. */
  function viewIdentity() {
    var box = h("div", h("p.muted", "Loading…"));
    main.appendChild(h("div", header("Assistant identity", "How the assistant talks about itself, for every business. These answers come before anything it knows about the business, so it never mixes up who it is with what the business does."), box));
    api("GET", "/api/platform/identity").then(draw).catch(fail);
    var SAMPLE = { business_name: "Hartley Roofing", assistant_name: "Ava", platform: "Reyoz" };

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
          if (!confirm("Remove “" + (it.label || "this item") + "”?")) return;
          items.splice(items.indexOf(it), 1); changed(); drawList();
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
        if (!confirm("Go back to the default identity for every business? Your changes here are lost.")) return;
        busy(e.currentTarget, api("POST", "/api/platform/identity/reset").then(function (nd) { toast("Back to the defaults"); dirty = false; draw(nd); }));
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
      window.onbeforeunload = function () { return dirty ? "" : undefined; };
      cleanups.push(function () { window.onbeforeunload = null; });
    }
  }

  // ---------- business facts (app/business_facts.py) ----------
  function viewFacts() {
    var box = h("div", h("p.muted", "Loading…"));
    main.appendChild(h("div", header("Business facts", "Questions callers ask that the business profile doesn't cover, like “How big is your team?”. Each business answers them once in its dashboard. If a business hasn't answered one, the assistant says so honestly and offers a call back, and never guesses."), box));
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
          if (!confirm("Remove “" + (it.label || "this topic") + "”?")) return;
          items.splice(items.indexOf(it), 1); changed(); drawList();
        } }, "Remove") : null;
        var card = h("section.card.idn-item" + (it.on === false ? ".off" : ""),
          h("div.spread", h("div.grow", field("Topic", label)), h("div.row", on, del)),
          h("div.idn-grid",
            field("How callers ask it", asks, "One question per line. Other wordings with the same meaning are understood too."),
            h("div.stack",
              field("The assistant's answer", ans, "Put {value} where the business's answer goes. Just {value} uses their words as they are."),
              field("If the business hasn't answered", miss, "Said instead, followed by an offer to have the team call back."))),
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
        if (!confirm("Go back to the default topics for every business? Your changes here are lost. Businesses keep their answers to topics that still exist.")) return;
        busy(e.currentTarget, api("POST", "/api/platform/business-facts/reset").then(function (nd) { toast("Back to the defaults"); dirty = false; draw(nd); }));
      } }, "Reset to defaults");
      box.appendChild(list);
      box.appendChild(h("div.row", add, h("span.grow"), reset));
      box.appendChild(h("div.sticky-save", note, save));
      save.addEventListener("click", function () {
        busy(save, api("PUT", "/api/platform/business-facts", { items: items }).then(function (nd) {
          toast("Topics saved for every business"); dirty = false; draw(nd);
        }));
      });
      window.onbeforeunload = function () { return dirty ? "" : undefined; };
      cleanups.push(function () { window.onbeforeunload = null; });
    }
  }

  // ---------- audit ----------
  function viewAudit() {
    var box = h("div");
    main.appendChild(h("div", header("Audit log", "Every change made here, newest first."), h("div.card.table-card", box)));
    api("GET", "/api/platform/audit?limit=300").then(function (d) {
      if (!d.entries.length) return box.appendChild(emptyState("list", "Nothing yet", "Changes made in the platform admin appear here."));
      box.appendChild(table(["When", "Who", "What", "Target", "Details"], d.entries.map(function (e) {
        var det = JSON.stringify(e.details || {});
        return { item: e, cells: [h("span.nowrap", { title: when(e.at) }, ago(e.at)), h("span.small", e.email || e.user_id), humanise(e.action.replace(/\./g, " ")),
          h("span.mono.small", e.target || ""), h("span.small.muted.pf-det", det.length > 140 ? det.slice(0, 140) + "…" : det)] };
      })));
    }).catch(fail);
  }

  boot();
})();
