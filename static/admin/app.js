/* Owner dashboard: a small hash-routed single-page app. No build step, no dependencies. */
(function () {
  "use strict";

  var TOKEN_KEY = "va_admin_token";
  var main = document.getElementById("main");
  var me = null;          // GET /api/admin/me
  var timers = [];        // cleared on every route change

  // ---------- utilities ----------
  /** The Reyoz mark (static/site/reyoz-mark.svg): white ring and live dot on .logo's gradient tile. */
  var LOGO_SVG = '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false"><path fill="none" stroke="#fff" stroke-width="5.5" stroke-linecap="round" d="M47.45 27.86A16 16 0 1 1 36.14 16.55"/><circle cx="32" cy="32" r="5" fill="#fff"/><circle cx="43.31" cy="20.69" r="4.5" fill="#4ADE80"/></svg>';
  function logoMark() { var s = h("span.logo", { "aria-hidden": "true" }); s.innerHTML = LOGO_SVG; return s; }

  function store(key, value) {
    try { value == null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch (e) { /* ignore */ }
  }
  function read(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }
  // A platform admin "viewing as" a business: the session lives only in this tab (sessionStorage), never replacing
  // the person's own login. It arrives as /dashboard#imp=<token> and the token is removed from the address at once.
  var IMP_KEY = "va_imp_token";
  function sread(key) { try { return sessionStorage.getItem(key); } catch (e) { return null; } }
  function sstore(key, value) { try { value == null ? sessionStorage.removeItem(key) : sessionStorage.setItem(key, value); } catch (e) { /* ignore */ } }
  (function () {
    var m = location.hash.match(/^#imp=(us_[\w-]+)/);
    if (m) { sstore(IMP_KEY, m[1]); history.replaceState(null, "", location.pathname + "#/overview"); }
  })();
  var token = sread(IMP_KEY) || read(TOKEN_KEY);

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
  function humanise(key) { var s = String(key).replace(/_/g, " "); return s.charAt(0).toUpperCase() + s.slice(1); }
  function when(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    return isNaN(d) ? "" : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
  }

  var toastTimer;
  function toast(msg, bad) {
    var t = document.getElementById("toast");
    t.textContent = msg; t.className = "toast show" + (bad ? " bad" : "");
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.className = "toast"; }, 3500);
  }

  function errText(detail) {
    if (Array.isArray(detail)) return detail.map(function (d) { return (d.loc || []).slice(-1)[0] + ": " + d.msg; }).join("; ");
    return detail || "";
  }

  /** Every call to our API, in one place. The dashboard APIs answer {success, message, data} (app/api/base.py): this
   *  returns the data, or throws an Error carrying the server's message, the HTTP status and any field errors.
   *  opts: {json} sends JSON, {body} sends a FormData or file as it is, {headers} adds headers. */
  function request(method, path, opts) {
    opts = opts || {};
    var headers = Object.assign({}, opts.headers || {}), body = opts.body;
    if (token) headers.Authorization = "Bearer " + token;
    if (opts.json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.json); }
    return fetch(path, { method: method, headers: headers, body: body }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (res) {
        var msg = errMessage(res);
        if (r.status === 401 && token && path.indexOf("/api/admin") === 0) {
          if (document.body.classList.contains("signed-out")) { token = null; store(TOKEN_KEY, null); }   // trying a key on the login page
          else logout();
          var e401 = new Error("Please log in again"); e401.status = 401; throw e401;
        }
        if (r.status === 403 && msg === "email_unverified") {   // new sign-up: show "Confirm your email"
          refreshMe().catch(function () {});
          var ev = new Error("Confirm your email first"); ev.status = 403; ev.quiet = true; throw ev;
        }
        if (!r.ok || res.success === false) {
          var e = new Error(msg || "Request failed (" + r.status + ")"); e.status = r.status; e.errors = res.errors; throw e;
        }
        return res && res.success === true && "data" in res ? res.data : res;
      });
    });
  }
  // the error's words: the shared shape's message, or FastAPI's detail from the APIs outside it (widget, webhooks)
  function errMessage(res) {
    var msg = !res ? "" : res.success === false && typeof res.message === "string" ? res.message : errText(res.detail);
    return String(msg || "").replace(/^request:\s*value error,\s*/i, "");
  }
  function api(method, path, body, extraHeaders) { return request(method, path, { json: body, headers: extraHeaders }); }
  function apiForm(method, path, form) { return request(method, path, { body: form }); }
  function upload(path, file) { var fd = new FormData(); fd.append("file", file); return request("POST", path, { body: fd }); }
  function fail(e) { if (!e || !e.quiet) toast((e && e.message) || "Something went wrong", true); }
  function unverified() { return !!(me && me.user && me.user.email_verified === false); }

  /** Run an async action from a button: disables it while the request is in flight. */
  function busy(btn, promise) {
    btn.disabled = true;
    return promise.catch(fail).then(function (v) { btn.disabled = false; return v; });
  }

  function copyBtn(getText) {
    return h("button.btn.sm", { type: "button", onclick: function (e) {
      var b = e.currentTarget, text = getText();
      (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject())
        .then(function () { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy"; }, 1500); })
        .catch(function () { toast("Select the text and copy it manually", true); });
    } }, "Copy");
  }

  function switchEl(label, checked, onchange) {
    return h("label.switch", h("input", { type: "checkbox", role: "switch", checked: !!checked, onchange: onchange }), label);
  }

  var LOCK = '<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M5 7V5a3 3 0 0 1 6 0v2h1v7H4V7h1zm1.5 0h3V5a1.5 1.5 0 0 0-3 0v2z"/></svg>';

  // ---------- Select (react-select style) ----------
  // Every <select> in the dashboard is upgraded on insertion: a selection-only, keyboard-friendly control
  // in the style of react-select. The native <select> stays in the DOM, hidden, as the source of
  // truth: code keeps reading and setting .value and listening for "change" as before.
  var NATIVE_VALUE = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");
  var openSelect = null;

  function enhanceSelect(sel) {
    if (sel._rs || sel.closest(".rs-skip")) return;
    var multi = sel.multiple, focused = -1, shown = [], query = "";
    var input = h("input.rs-input", { type: "text", autocomplete: "off", spellcheck: false, "aria-autocomplete": "list",
      role: "combobox", "aria-expanded": "false", "aria-haspopup": "listbox" });
    // This input is only the focus target for the custom listbox. It must never accept arbitrary text:
    // every dropdown value comes from one of the native <option> elements.
    input.readOnly = true;
    input.setAttribute("aria-autocomplete", "none");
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
        if (single) shownValue.appendChild(h("span.rs-single", optMark(single), single.textContent));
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
          onmousemove: function () { if (focused !== i) { focused = i; mark(); } } }, optMark(o), h("span.rs-label", o.textContent)));
      });
      mark();
    }
    /** An option's coloured dot (data-tone: ok, warn, bad, info, violet, orange, muted) or icon (data-icon). */
    function optMark(o) {
      var tone = o.getAttribute("data-tone"), ic = o.getAttribute("data-icon");
      return tone ? h("span.rs-dot." + tone, { "aria-hidden": "true" }) : ic ? h("span.rs-ico", { "aria-hidden": "true" }, icon(ic, 15)) : null;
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
      var up = window.innerHeight - r.bottom < Math.min(280, menu.scrollHeight + 12) && r.top > window.innerHeight - r.bottom;
      wrap.classList.toggle("up", up);
      if (wrap.closest(".table-wrap")) {   // a scrolling table would cut the list off: float it above the page instead
        Object.assign(menu.style, { position: "fixed", left: r.left + "px", right: "auto", width: Math.max(r.width, 160) + "px",
          top: up ? "auto" : r.bottom + 6 + "px", bottom: up ? window.innerHeight - r.top + 6 + "px" : "auto" });
        window.addEventListener("scroll", onOutsideScroll, true);
      }
    }
    function onOutsideScroll(e) { if (!menu.contains(e.target)) close(); }
    function shownIndexOfSelected() {
      shown = opts().filter(function (o) { return !(o.value === "" && clearable()); });
      return shown.findIndex(function (o) { return o.selected; });
    }
    function close() {
      if (menu.hidden) return;
      menu.hidden = true; wrap.classList.remove("open", "up"); input.setAttribute("aria-expanded", "false");
      menu.removeAttribute("style"); window.removeEventListener("scroll", onOutsideScroll, true);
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

  // ---------- routing ----------
  var routes = {
    start: viewStart, overview: viewOverview, progress: viewProgress, profile: viewProfile, answers: viewAnswers,
    unanswered: function () { location.replace("#/overview"); }, leads: viewLeads, conversations: viewConversations,
    forwarding: viewForwarding, widget: viewWidget, test: viewTest, calendar: viewCalendar, calls: viewCalls,
    install: function () { location.replace("#/widget/install"); }, branding: function () { location.replace("#/widget/branding"); },
    security: function () { location.replace("#/widget/security"); },
    voice: function () { location.replace("#/assistant/voice"); },
    settings: viewSettings, phone: viewPhone, team: viewTeam, billing: viewBilling, referrals: viewReferrals,
    questions: function () { location.replace("#/answers/questions"); },
    assistant: viewAssistant, facts: function () { location.replace("#/profile/facts"); },
    identity: function () { location.replace("#/assistant/identity"); }
  };

  // Addresses: /login and /signup when signed out, /dashboard#/... when signed in (old /admin/ links redirect)
  var AUTH_PATHS = { "/login": "login", "/signup": "signup", "/reset": "reset" };
  // the plan and billing period picked on the pricing page (/signup?plan=pro&interval=year), kept through sign-up
  // and email confirmation so the Plans screen opens on that choice
  (function () {
    try {
      var q = new URLSearchParams(location.search), plan = q.get("plan");
      if (plan && /^[\w-]{1,40}$/.test(plan)) sessionStorage.setItem("va_plan_pick", JSON.stringify({ plan: plan, interval: q.get("interval") === "year" ? "year" : "month" }));
    } catch (e) { /* storage blocked: the Plans screen just starts on monthly */ }
  })();
  function planPick(clear) {
    try {
      var v = JSON.parse(sessionStorage.getItem("va_plan_pick") || "null");
      if (clear) sessionStorage.removeItem("va_plan_pick");
      return v;
    } catch (e) { return null; }
  }
  function pagePath() { return location.pathname.replace(/\/+$/, "") || "/"; }
  function openDashboard(hash) { location.href = "/dashboard" + (hash || "#/overview"); }
  function route() {
    var path = pagePath();
    if (path.indexOf("/admin") === 0) {
      location.replace((token ? "/dashboard" : (/^#\/start/.test(location.hash) ? "/signup" : "/login")) + location.search
        + (token && !/^#\/start/.test(location.hash) ? location.hash : ""));
      return;
    }
    // Signed in, but who as isn't known yet (first load, or a saved login on /login): draw nothing but a
    // loader until /api/admin/me answers, so the dashboard never flashes up before "Confirm your email",
    // and a stale saved login never bounces /login to the dashboard and back.
    if (token && !me && path !== "/reset") { bootScreen(); return; }
    if (token && AUTH_PATHS[path] && path !== "/reset") { openDashboard(unverified() ? "#/start/verify" : undefined); return; }
    if (!token && !AUTH_PATHS[path]) {
      if (location.hash && !/^#\/start/.test(location.hash)) store("va_after_login", location.hash);   // come back here after logging in
      location.replace("/login" + location.search); return;
    }
    timers.forEach(clearInterval); timers = [];
    cleanups.splice(0).forEach(function (f) { try { f(); } catch (e) { /* ignore */ } });
    var parts = location.hash.replace(/^#\/?/, "").split("/");
    var name = parts[0] || (token ? "overview" : "start");
    if (!token || path === "/reset") { name = "start"; parts = ["start", AUTH_PATHS[path]]; }
    else if (unverified()) { name = "start"; parts = ["start", "verify"]; }
    else if (name === "start" && parts[1] !== "setup") { location.replace("#/overview"); return; }   // setup is the verified user's onboarding step
    var out = !token || name === "start";
    document.body.classList.toggle("signed-out", out);
    document.getElementById("top").hidden = out;
    document.getElementById("nav").hidden = out;
    document.querySelectorAll("#nav a").forEach(function (a) {
      if (a.getAttribute("href") === "#/" + name) {
        a.setAttribute("aria-current", "page");
        if (!phone.matches) a.scrollIntoView({ block: "nearest", inline: "nearest" });
      } else a.removeAttribute("aria-current");
    });
    clear(main);
    if (OWNER_ONLY[name] && me && me.role && me.role !== "owner") {
      main.appendChild(h("div", header(OWNER_ONLY[name]), h("div.card", emptyState("lock", "Only the owner can see this",
        "Ask the business owner if you need something changed here."))));
    } else (routes[name] || viewOverview)(parts.slice(1));
    main.focus({ preventScroll: true });
  }
  var OWNER_ONLY = { phone: "Phone number", team: "Team", billing: "Plan & billing", referrals: "Refer a business" };
  window.addEventListener("hashchange", route);
  var lastWaiting = null;
  setInterval(function () {
    if (!token || document.hidden) return;
    refreshMe().then(function (d) {
      var n = ((d && d.counts) || {}).handover_waiting || 0;
      if (lastWaiting !== null && n > lastWaiting) toast("A customer wants to talk to a person. Open Conversations to take over.");
      lastWaiting = n;
      document.title = (n ? "(" + n + ") " : "") + (me && me.display_name ? me.display_name + " · " : "") + "Reyoz";
    }).catch(function () {});
  }, 20000);
  function go(name) { if (location.hash === "#/" + name) route(); else location.hash = "#/" + name; }

  function refreshMe() {
    if (!token) return Promise.resolve(null);
    return api("GET", "/api/admin/me").then(function (data) {
      var hadMe = !!me, wasUnverified = unverified();
      me = data;
      impersonationBar(data);
      if (hadMe && unverified() !== wasUnverified) setTimeout(route);   // show or leave "Confirm your email"
      // a required password change survives a reload (not while a platform admin is viewing as them)
      var u = data.user;
      if (u && u.must_change_password && !data.impersonated_by && !document.getElementById("dialog").open) {
        store("va_force_pw", null); changePasswordDialog(u.password_reason || "temporary");
      }
      document.getElementById("biz-name").textContent = data.display_name || data.name || "Your business";
      var bizName = data.display_name || data.name || "Your business";
      document.getElementById("side-name").textContent = bizName;
      document.getElementById("acct-name").textContent = bizName;
      document.getElementById("acct-menu-name").textContent = bizName;
      document.getElementById("acct-av").textContent = bizName.trim().charAt(0).toUpperCase() || "Y";
      document.getElementById("acct-sub").textContent = data.kb_version ? "Live" : "Draft";
      document.getElementById("acct-menu-site").textContent = (data.user ? data.user.email + " · " : "") + humanise(data.role || "owner");
      document.querySelectorAll("#acct-menu [data-owner], #nav [data-owner-nav]").forEach(function (el) { el.hidden = data.role !== "owner"; });
      document.getElementById("pw-btn").hidden = !data.user;
      var orgsBox = clear(document.getElementById("acct-orgs"));
      if ((data.invites || []).length) {
        orgsBox.appendChild(h("div.acct-orgs-h", "Invitations"));
        data.invites.forEach(function (inv) {
          orgsBox.appendChild(h("button", { type: "button", role: "menuitem", onclick: function () { answerInvite(inv, true); } },
            h("span.acct-av.sm", (inv.name || "?").charAt(0).toUpperCase()), h("span.lbl", inv.name + " · " + humanise(inv.role))));
        });
        orgsBox.appendChild(h("hr"));
        data.invites.forEach(function (inv) {
          if (seenInvites[inv.id]) return;
          seenInvites[inv.id] = true;
          setTimeout(function () { answerInvite(inv, true); }, 600);
        });
      }
      if ((data.orgs || []).length > 1) {
        orgsBox.appendChild(h("div.acct-orgs-h", "Switch business"));
        data.orgs.forEach(function (o) {
          orgsBox.appendChild(h("button", { type: "button", role: "menuitem", class: o.tenant_id === data._id ? "on" : "", onclick: function () {
            if (o.tenant_id === data._id) return;
            api("POST", "/api/auth/switch", { tenant_id: o.tenant_id }).then(function () { return refreshMe(); })
              .then(function () { toast("Switched to " + o.name); go("overview"); }).catch(fail);
          } }, h("span.acct-av.sm", o.name.charAt(0).toUpperCase()), h("span.lbl", o.name), o.tenant_id === data._id ? icon("check", 14) : null));
        });
        orgsBox.appendChild(h("hr"));
      }
      document.body.setAttribute("data-role", data.role || "owner");
      document.querySelectorAll("[data-count]").forEach(function (el) {
        var n = (data.counts || {})[el.getAttribute("data-count")];
        el.textContent = n ? String(n) : "";
      });
      return data;
    });
  }

  var seenInvites = {};
  /** An invitation to join a business: accept (join and open it), decline, or decide later. -> Promise<joined?> */
  function answerInvite(inv, inDashboard) {
    var by = inv.invited_by ? inv.invited_by + " invited you" : "You've been invited";
    return ask({ title: "Join " + inv.name + "?", icon: "users", ok: "Accept", cancel: "Not now",
      text: by + " to join " + inv.name + " as " + humanise(inv.role) + ".",
      note: "Only accept if you know this business. You can also decline it from the account menu.",
      action: function () { return api("POST", "/api/auth/invites/" + encodeURIComponent(inv.id) + "/accept"); }
    }).then(function (ok) {
      if (ok && inDashboard) { toast("You've joined " + inv.name); return refreshMe().then(function () { go("overview"); return true; }); }
      if (!ok && inDashboard) {
        return ask({ title: "Decline the invitation?", ok: "Decline", cancel: "Keep it for later",
          text: "From " + inv.name + ". They can invite you again." }).then(function (no) {
          if (!no) return false;
          return api("POST", "/api/auth/invites/" + encodeURIComponent(inv.id) + "/decline").then(function () { toast("Declined"); return refreshMe(); }).then(function () { return false; });
        });
      }
      return !!ok;
    });
  }
  function login(newToken) {
    token = newToken; store(TOKEN_KEY, token);
    return refreshMe();
  }
  function logout() {
    if (token && token.indexOf("us_") === 0) api("POST", "/api/auth/logout").catch(function () {});
    if (sread(IMP_KEY)) {   // stop viewing as: back to the platform admin, the real login untouched
      sstore(IMP_KEY, null); token = null; me = null; location.href = "/platform/#/orgs"; return;
    }
    token = null; me = null; store(TOKEN_KEY, null); location.href = "/login";
  }
  function impersonationBar(data) {
    var bar = document.getElementById("imp-bar");
    if (!data.impersonated_by) { if (bar) bar.remove(); document.body.classList.remove("imp"); return; }
    if (bar) bar.remove();
    var who = (data.user && data.user.email) || "the business";
    document.body.appendChild(h("div.imp-bar", { id: "imp-bar", role: "status" },
      icon("users", 16),
      h("span", "Viewing as ", h("b", who), " at ", h("b", data.display_name || data.name || "this business"),
        ". You're signed in as ", data.impersonated_by, "; anything you change is real."),
      h("button.btn.sm", { type: "button", onclick: logout }, "Stop viewing")));
    document.body.classList.add("imp");
  }
  document.getElementById("logout-btn").addEventListener("click", logout);
  document.getElementById("pw-btn").addEventListener("click", function () {   // the form lives in Settings
    go("settings");
    var tries = 0, t = setInterval(function () {
      var el = document.getElementById("pw-cur-s");
      if (el || ++tries > 20) { clearInterval(t); if (el) { el.scrollIntoView({ block: "center" }); el.focus(); } }
    }, 100);
  });

  var inTab = false;   // a screen shown as a tab of another (Your assistant): the page already has the title
  function header(title, sub, actions) {
    return h("div.spread", { style: "margin-bottom:14px" },
      h("div", inTab ? null : h("h1", title), sub ? h("p.muted", sub) : null), actions ? h("div.row", actions) : null);
  }

  /** Your assistant: Name, Voice & tone, and Identity on one continuous screen. */
  function viewAssistant() {
    main.appendChild(h("div.asst-head",
      h("h1", "Your assistant"), h("p.muted", "Who your assistant is, and how it sounds and words things.")));
    main.classList.add("asst-page");
    cleanups.push(function () { main.classList.remove("asst-page"); });
    inTab = true;
    try { viewAssistantCombined(); } finally { inTab = false; }
  }

  /** Website widget: putting it on the website (Install), how it looks (Branding) and where and how much it can be
   *  used (Security, owner only), as three tabs of one screen. */
  var WIDGET_TABS = [["install", "Install", viewInstall], ["branding", "Branding", viewBranding], ["security", "Security", viewSecurity]];
  function viewWidget(args) {
    var owner = !me || !me.role || me.role === "owner";
    var tabs = WIDGET_TABS.filter(function (t) { return owner || t[0] !== "security"; });
    var want = (args || [])[0], tab = WIDGET_TABS.filter(function (t) { return t[0] === want; })[0] || tabs[0];
    main.appendChild(h("div.asst-head",
      h("h1", "Website widget"), h("p.muted", "Put the chat on your website, make it look like your business, and choose where and how much it can be used.")));
    main.appendChild(h("div.ftabs.asst-tabs", { role: "tablist", "aria-label": "Website widget" }, tabs.map(function (t) {
      return h("button", { type: "button", role: "tab", "aria-selected": String(t === tab),
        onclick: function () { if (t !== tab) location.hash = "#/widget/" + t[0]; } }, t[1]);
    })));
    main.classList.add("asst-page", "widget-page");
    cleanups.push(function () { main.classList.remove("asst-page", "widget-page"); });
    if (tabs.indexOf(tab) === -1) {
      main.appendChild(h("div.card", emptyState("lock", "Only the owner can see this", "Ask the business owner if you need something changed here.")));
      return;
    }
    inTab = true;
    try { tab[2](); } finally { inTab = false; }
  }

  // ---------- Start: log in / create an account ----------
  var REF_KEY = "va_ref";
  (function keepReferral() {   // ?ref=CODE survives until sign-up
    var m = /[?&]ref=([A-Za-z0-9_-]{3,40})/.exec(location.search);
    if (m) store(REF_KEY, m[1].toUpperCase());
  })();

  function viewStart(args) {
    var mode = args && (args[0] === "signup" || args[0] === "reset" || args[0] === "verify" || args[0] === "setup") ? args[0] : "login";
    var card = h("div.auth-card");
    var switchTimer;
    var ref = read(REF_KEY), auth = h("div.auth");
    main.appendChild(auth);
    auth.appendChild(h("section.auth-brand",
        h("div.auth-logo", logoMark(), h("b", "Reyoz")),
        h("p.auth-kicker", "The AI receptionist for busy businesses"),
        h("h1", "You're with a customer. ", h("span", "We'll answer the phone.")),
        h("p", "It answers customers' questions from your own website, takes leads and books appointments around the clock, and puts emergencies straight through to you."),
        h("ul.auth-points",
          ["Answers only from facts you approve", "Chat, voice and live calls on your website", "Leads and bookings sent to you instantly"].map(function (t) {
            return h("li", icon("check", 16), t);
          }))));
    var resizer = h("div.auth-resizer", { role: "separator", tabindex: "0", "aria-label": "Resize sign-in panel", "aria-orientation": "vertical", title: "Drag to resize" });
    var authMain = h("section.auth-main", card, h("nav.auth-legal", { "aria-label": "Legal" },
        h("a", { href: "/legal/terms" }, "Terms"), h("a", { href: "/legal/privacy" }, "Privacy"), h("a", { href: "/legal/cookies" }, "Cookies"),
        h("a", { href: "/legal" }, "All policies")));
    auth.append(resizer, authMain);
    function resizeAuth(clientX) {
      var rect = auth.getBoundingClientRect(), minForm = 420;
      if (rect.width < 980 || !rect.width) return;
      var left = Math.max(rect.width * .42, Math.min(rect.width * .58, clientX - rect.left));
      left = Math.min(left, rect.width - minForm - 10);
      auth.style.gridTemplateColumns = left + "px 10px " + (rect.width - left - 10) + "px";
    }
    var dragging = false;
    resizer.addEventListener("pointerdown", function (e) {
      if (auth.getBoundingClientRect().width < 980) return;
      dragging = true; resizer.setPointerCapture(e.pointerId); auth.classList.add("auth-resizing"); e.preventDefault();
    });
    resizer.addEventListener("pointermove", function (e) { if (dragging) resizeAuth(e.clientX); });
    resizer.addEventListener("pointerup", function (e) { dragging = false; auth.classList.remove("auth-resizing"); try { resizer.releasePointerCapture(e.pointerId); } catch (_) {} });
    resizer.addEventListener("keydown", function (e) {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      var rect = auth.getBoundingClientRect(); if (rect.width < 980) return;
      resizeAuth(rect.left + auth.children[0].getBoundingClientRect().width + (e.key === "ArrowRight" ? 24 : -24)); e.preventDefault();
    });
    function tabs() {
      return h("div.ftabs.auth-tabs", { role: "tablist" }, [["login", "Log in"], ["signup", "Create account"]].map(function (t) {
        return h("button", { type: "button", role: "tab", "aria-selected": String(mode === t[0]), onclick: function () {
          if (mode === t[0]) return;
          mode = t[0]; history.replaceState(null, "", "/" + mode + location.search); document.title = (mode === "signup" ? "Create your account" : "Log in") + " · Reyoz"; draw(true);
        } }, t[1]);
      }));
    }
    function field(id, label, input, help) { return h("div.field", h("label", { for: id }, label, help ? h("span.help", help) : null), input); }
    /** Inline error shown inside the form, just above its button; cleared as soon as they type. */
    function formError(form) {
      var el = h("div.form-error", { role: "alert", hidden: true });
      form.addEventListener("input", function () { el.hidden = true; form.querySelectorAll("[aria-invalid]").forEach(function (i) { i.removeAttribute("aria-invalid"); }); });
      return { el: el, show: function (msg, inputs) {
        clear(el).appendChild(icon("alert", 16)); el.appendChild(h("span", msg)); el.hidden = false;
        (inputs || []).forEach(function (i) { i.setAttribute("aria-invalid", "true"); });
      } };
    }
    function draw(animate) {
      if (animate) {
        clearTimeout(switchTimer);
        card.classList.add("auth-card-switching");
        switchTimer = setTimeout(function () { draw(); }, 140);
        return;
      }
      clear(card);
      card.classList.remove("auth-card-switching");
      card.classList.toggle("setup-card", mode === "setup" || mode === "verify");
      if (mode === "forgot") return drawForgot();
      if (mode === "reset") return drawReset();
      if (mode === "verify") return drawVerify();
      if (mode === "setup") return drawSetup();
      card.appendChild(tabs());
      (mode === "login" ? drawLogin : drawSignup)();
    }
    function drawLogin() {
      var email = h("input", { id: "l-email", type: "email", autocomplete: "username", required: true, placeholder: "you@yourcompany.co.uk" });
      var pw = h("input", { id: "l-pw", type: "password", autocomplete: "current-password", required: true });
      var btn = h("button.btn.primary.block", { type: "submit" }, "Log in");
      var form = h("form.stack", { onsubmit: function (e) {
        e.preventDefault();
        busy(btn, api("POST", "/api/auth/login", { email: email.value, password: pw.value }).then(function (r) {
          store("va_seen_login", "1");
          if (!r.orgs.length) {
            if (!(r.invites || []).length) { err.show("Your account isn't part of a business yet. Ask the owner to add you."); return; }
            token = r.token;      // just for answering the invitation; stored only once they've joined
            return answerInvite(r.invites[0], false).then(function (joined) {
              if (!joined) { token = null; err.show("You haven't joined a business yet. Log in again when you're ready to accept the invitation."); return; }
              return login(r.token).then(function () { openDashboard("#/overview"); });
            });
          }
          return login(r.token).then(function () {
            var back = read("va_after_login"); store("va_after_login", null);
            openDashboard(unverified() ? "#/start/verify" : back || "#/overview");
          });
        }).catch(function (x) { err.show(x.status === 401 ? "That email or password isn't right. Check them and try again." : x.message, x.status === 401 ? [email, pw] : []); pw.select(); }));
      } });
      var err = formError(form);
      card.appendChild(form);
      form.append(
        h("h2", "Welcome back"),
        field("l-email", "Email", email), field("l-pw", "Password", withPasswordToggle(pw)),
        h("button.link-btn.forgot-link", { type: "button", onclick: function () { forgotEmail = email.value; mode = "forgot"; draw(); } }, "Forgot your password?"),
        err.el, btn);
      email.focus();
    }
    function drawSetup() {
      function setupProgress(active) {
        return h("div.setup-progress", { "aria-label": "Setup progress" },
          h("div.setup-progress-head", h("span", "Quick setup"), h("span", "Step " + active + " of 2")),
          h("div.setup-progress-track", h("i", { style: "width:" + (active === 1 ? "50%" : "100%") })),
          h("div.setup-progress-labels",
            h("span" + (active === 1 ? ".active" : ".done"), active === 2 ? "Website added" : "Website"),
            h("span" + (active === 2 ? ".active" : ""), "Business details")));
      }
      function websiteStep() {
        var site = h("input", { type: "text", id: "o-site", inputmode: "url", placeholder: "yourbusiness.com", autocomplete: "url", value: (me && me.website) || "", required: true,
          oninput: function (e) { e.target.value = e.target.value.replace(/[<>"'`;:]/g, ""); } });
        var btn = h("button.btn.primary.block", { type: "submit" }, "Read my website");
        var form = h("form.stack", { onsubmit: function (e) {
          e.preventDefault();
          var website = site.value.trim();
          if (/[<>"'`;:]/.test(website)) { err.show("Enter a website address without quotes, colons, semicolons, or angle brackets.", [site]); return; }
          busy(btn, api("PATCH", "/api/admin/settings", { website: website }).then(function () {
            clear(card); detailsStep();
          }).catch(function (x) { err.show(x.message, /website|address/i.test(x.message) ? [site] : []); }));
        } });
        var err = formError(form);
        form.append(setupProgress(1), h("div.step-kicker", "STEP 1"), h("h2", "Connect your website"),
          h("p.auth-form-intro", "We’ll use your website to learn your services, opening hours, and the questions customers ask."),
          h("div.setup-callout", icon("globe", 17), h("div", h("b", "Your website is your knowledge base"), h("span", "You can review everything before your receptionist goes live."))),
          field("o-site", "Website address", site), err.el, btn);
        card.appendChild(form); site.focus();
      }
      function detailsStep() {
        var you = h("input", { type: "text", id: "o-you", autocomplete: "name", placeholder: "Your name", required: true });
        var biz = h("input", { type: "text", id: "o-name", placeholder: "e.g. Tileford Roofing", required: true });
        var btn = h("button.btn.primary.block", { type: "submit" }, "Open my dashboard");
        var back = h("button.link-btn.setup-back", { type: "button", onclick: function () { clear(card); websiteStep(); } }, "← Back to website");
        var form = h("form.stack", { onsubmit: function (e) {
          e.preventDefault();
          busy(btn, api("PATCH", "/api/admin/settings", { owner_name: you.value, name: biz.value }).then(function () {
            toast("Your website is being read in the background.");
            openDashboard("#/progress");
          }).catch(function (x) { err.show(x.message); }));
        } });
        var err = formError(form);
        form.append(setupProgress(2), h("div.step-kicker", "STEP 2"), h("h2", "Tell us about your business"),
          h("p.auth-form-intro", "These details personalize your dashboard and help your receptionist introduce your business naturally."),
          field("o-you", "Your name", you), field("o-name", "Business name", biz), err.el,
          h("div.setup-actions", back, btn));
        card.appendChild(form); you.focus();
      }
      clear(card);
      websiteStep();
    }
    var forgotEmail = "";
    function backToLogin() {
      return h("button.link-btn", { type: "button", onclick: function () {
        mode = "login"; history.replaceState(null, "", "/login"); document.title = "Log in · Reyoz"; draw();
      } }, "← Back to log in");
    }
    function drawForgot() {
      var email = h("input", { id: "f-email", type: "email", autocomplete: "username", required: true, value: forgotEmail });
      var btn = h("button.btn.primary.block", { type: "submit" }, "Email me a reset link");
      var form = h("form.stack", { onsubmit: function (e) {
        e.preventDefault();
        busy(btn, api("POST", "/api/auth/forgot", { email: email.value }).then(function () {
          clear(card).appendChild(h("div.stack",
            h("div.auth-done", icon("check", 22)),
            h("h2", "Check your email"),
            h("p", "If there's an account for ", h("b", email.value), ", we've sent it a link to choose a new password. It works once, for 1 hour."),
            h("p.small.muted", "Nothing after a few minutes? Check your spam folder, or try again."),
            backToLogin()));
        }).catch(function (x) { err.show(x.message, [email]); }));
      } },
        h("h2", "Forgot your password?"),
        h("p.muted", "Enter the email you log in with and we'll send you a link to choose a new one."),
        field("f-email", "Email", email));
      var err = formError(form);
      form.append(err.el, btn, backToLogin());
      card.appendChild(form);
      email.focus();
    }
    /** Six code boxes drawn over one real input (so paste, SMS/email autofill and screen readers just work).
     *  When all six are in, the boxes swirl into an orbit, fold into a ring that counts up while the code
     *  is checked, then burst into a tick. A wrong code drops them back into a row, red, with a shake. */
    function otpBoxes(input, n, onFull) {
      var cells = [], k;
      for (k = 0; k < n; k++) cells.push(h("span.otp-cell", { style: "--i:" + k + ";--a:" + (k * 360 / n) + "deg;--t:" + (k % 2 ? 14 : -11) + "deg" }, h("b")));
      var num = h("b", "0"), burst = h("div.otp-burst");
      var ring = h("div.otp-ring", { html: '<i class="otp-comet"></i><svg viewBox="0 0 100 100" aria-hidden="true"><defs>' +
        '<linearGradient id="otp-grad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#9cc1ff"/><stop offset="1" stop-color="#2563eb"/></linearGradient></defs>' +
        '<circle class="otp-track" cx="50" cy="50" r="42"/><circle class="otp-arc" cx="50" cy="50" r="42" pathLength="100"/></svg>' },
        h("span.otp-pct", num, h("small", "%")));
      var arc = ring.querySelector(".otp-arc");
      var status = h("p.otp-status", { "aria-live": "polite" });
      var el = h("div.otp", { "data-state": "idle", style: "--mid:" + (n - 1) / 2 },
        h("div.otp-stage", input, h("div.otp-orbit", cells), ring, burst, h("div.otp-tick", icon("check", 34))), status);
      var raf = null, shown = 0, target = 0;
      function state(s) { if (s) el.dataset.state = s; return el.dataset.state; }
      function wait(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
      function caretEnd() { var l = input.value.length; try { input.setSelectionRange(l, l); } catch (e) { /* not focusable yet */ } }
      function paint() {
        var v = input.value, focused = document.activeElement === input && state() === "idle";
        cells.forEach(function (c, i) {
          var d = v.charAt(i), b = c.firstChild;
          if (b.textContent !== d) { b.textContent = d; if (d) { c.classList.remove("pop"); void c.offsetWidth; c.classList.add("pop"); } }
          c.classList.toggle("on", !!d);
          c.classList.toggle("cur", focused && i === Math.min(v.length, n - 1));
        });
      }
      function count() {   // eases toward the target; holds just short of 100 until the server answers
        shown += (target - shown) * (target === 100 ? .22 : .04);
        if (Math.abs(target - shown) < .4) shown = target;
        num.textContent = Math.round(shown);
        arc.style.strokeDashoffset = 100 - shown;
        raf = shown === target ? null : requestAnimationFrame(count);
      }
      function countTo(t) { target = t; if (!raf) raf = requestAnimationFrame(count); }
      function sparkle() {
        var cols = ["#4ade80", "#3b82f6", "#7fb0ff", "#22d3ee", "#ffffff"];
        clear(burst);
        for (var j = 0; j < 24; j++) {
          var a = Math.random() * Math.PI * 2, r = 64 + Math.random() * 74, s = 4 + Math.random() * 7;
          burst.appendChild(h("i", { style: "--x:" + (Math.cos(a) * r).toFixed(1) + "px;--y:" + (Math.sin(a) * r).toFixed(1) + "px;--s:" + s.toFixed(1) +
            "px;--c:" + cols[j % cols.length] + ";--d:" + (Math.random() * .18).toFixed(2) + "s" }));
        }
      }
      function fail() {
        if (raf) cancelAnimationFrame(raf);
        raf = null; shown = target = 0; arc.style.strokeDashoffset = 100; num.textContent = "0";
        status.textContent = ""; state("idle"); el.classList.add("bad");
        setTimeout(function () {
          el.classList.remove("bad"); input.readOnly = false; input.value = ""; paint(); input.focus();
        }, 1100);
      }
      input.addEventListener("input", function () {
        var v = input.value.replace(/[^\d]/g, "").slice(0, n);
        if (v !== input.value) input.value = v;
        caretEnd(); paint();
        if (v.length === n && state() === "idle") setTimeout(function () { if (input.value.length === n && state() === "idle") onFull(); }, 220);
      });
      ["focus", "blur"].forEach(function (t) { input.addEventListener(t, paint); });
      ["click", "keyup", "select"].forEach(function (t) { input.addEventListener(t, caretEnd); });
      return {
        el: el,
        idle: function () { return state() === "idle"; },
        /** Plays swirl → counting ring → tick around the request; resolves/rejects like the request does. */
        verify: function (req) {
          var res = req.then(function (v) { return { ok: true, v: v }; }, function (x) { return { ok: false, x: x }; });
          input.readOnly = true; input.blur(); state("orbit"); paint(); status.textContent = "Checking your code…";
          return wait(1100).then(function () {
            state("count"); countTo(93);
            return Promise.all([res, wait(1000)]);
          }).then(function (all) {
            var r = all[0];
            if (!r.ok) { fail(); throw r.x; }
            countTo(100);
            return wait(420).then(function () {
              state("done"); status.textContent = ""; sparkle();
              return wait(1100);
            }).then(function () { return r.v; });
          });
        }
      };
    }
    function drawVerify() {
      var email = (me && me.user && me.user.email) || "your email";
      var code = h("input.otp-input", { id: "v-code", type: "text", inputmode: "numeric", pattern: "[0-9]*", autocomplete: "one-time-code",
        required: true, "aria-label": "6-digit code from the email" });
      var btn = h("button.btn.primary.block", { type: "submit" }, "Confirm email");
      var boxes = otpBoxes(code, 6, function () { form.requestSubmit ? form.requestSubmit(btn) : btn.click(); });
      var resend = h("button.link-btn", { type: "button", onclick: function () {
        resend.disabled = true;
        api("POST", "/api/auth/verify-email/resend").then(function () { toast("New code sent to " + email); })
          .catch(function (x) { err.show(x.message); }).then(function () { setTimeout(function () { resend.disabled = false; }, 30000); });
      } }, "Send a new code");
      var form = h("form.stack.verify", { onsubmit: function (e) {
        e.preventDefault();
        if (!boxes.idle()) return;
        if (code.value.length !== 6) { err.show("Enter all 6 digits from the email.", [code]); code.focus(); return; }
        busy(btn, boxes.verify(api("POST", "/api/auth/verify-email", { code: code.value })).then(function () {
          me.user.email_verified = true; toast("Email confirmed");
          if (location.pathname.indexOf("/dashboard") !== 0) openDashboard("#/start/setup");
          else if (!location.hash || /^#\/start\/verify/.test(location.hash)) location.replace("#/start/setup");
          else route();
        }).catch(function (x) { err.show(x.message, [code]); }));
      } },
        h("h2", "Confirm your email"),
        h("p.muted", "We've sent a 6-digit code to ", h("b", email), ". Enter it to finish creating your account."),
        boxes.el);
      var err = formError(form);
      form.append(err.el, btn,
        h("p.small.muted.center", "Didn't get it? Check your spam folder, or ", resend, "."),
        h("p.small.muted.center", "Wrong email? ", h("button.link-btn", { type: "button", onclick: logout }, "Log out"), " and sign up again."));
      card.appendChild(form);
      code.focus();
    }
    function drawReset() {
      var tok = location.hash.replace(/^#/, "");
      if (tok.length < 20) {
        card.appendChild(h("div.stack", h("h2", "This link isn't complete"),
          h("p.muted", "Open the link from your email again, or ask for a new one."),
          h("button.btn.primary.block", { type: "button", onclick: function () { mode = "forgot"; history.replaceState(null, "", "/login"); draw(); } }, "Send me a new link"),
          backToLogin()));
        return;
      }
      var pw = h("input", { id: "r-pw", type: "password", autocomplete: "new-password", required: true, minlength: 10 });
      var pwHint = passwordStrengthHint(pw);
      var again = h("input", { id: "r-pw2", type: "password", autocomplete: "new-password", required: true, minlength: 10 });
      var btn = h("button.btn.primary.block", { type: "submit" }, "Save new password and log in");
      var form = h("form.stack", { onsubmit: function (e) {
        e.preventDefault();
        if (pw.value !== again.value) { err.show("The two passwords don't match.", [again]); again.select(); return; }
        busy(btn, api("POST", "/api/auth/reset", { token: tok, password: pw.value }).then(function (r) {
          history.replaceState(null, "", "/reset");      // drop the used token from the address bar
          store("va_seen_login", "1");
          return login(r.token).then(function () { toast("Password changed"); openDashboard("#/overview"); });
        }).catch(function (x) {
          if (x.status === 400) {
            clear(card).appendChild(h("div.stack", h("h2", "This link has expired"),
              h("p.muted", x.message),
              h("button.btn.primary.block", { type: "button", onclick: function () { mode = "forgot"; history.replaceState(null, "", "/login"); draw(); } }, "Send me a new link"),
              backToLogin()));
          } else err.show(x.message, /password/i.test(x.message) ? [pw] : []);
        }));
      } },
        h("h2", "Choose a new password"),
        h("p.muted", "You'll be logged out on your other devices."),
        h("div.field",
          h("label", { for: "r-pw" }, "New password", h("span.help", "At least 10 characters.")),
          withPasswordToggle(pw), pwHint),
        field("r-pw2", "New password again", withPasswordToggle(again)));
      var err = formError(form);
      form.append(err.el, btn, backToLogin());
      card.appendChild(form);
      pw.focus();
    }
    function drawSignup() {
      var email = h("input", { type: "email", id: "s-email", autocomplete: "email", required: true });
      var pw = h("input", { type: "password", id: "s-pw", autocomplete: "new-password", required: true, minlength: 10 });
      var pwHint = passwordStrengthHint(pw);
      var confirmPw = h("input", { type: "password", id: "s-confirm-pw", autocomplete: "new-password", required: true, minlength: 10 });
      var boot = h("input", { type: "password", id: "s-boot", autocomplete: "off" });
      var bootWrap = h("div", { hidden: true }, field("s-boot", "Setup code", withPasswordToggle(boot), "Ask whoever runs this server for it."));
      var agree = h("input", { type: "checkbox", id: "s-agree", required: true });
      var btn = h("button.btn.primary.block", { type: "submit" }, "Create account");
      var form = h("form.stack", { onsubmit: function (e) {
        e.preventDefault();
        if (pw.value !== confirmPw.value) { err.show("The two passwords don't match.", [confirmPw]); confirmPw.focus(); return; }
        if (!agree.checked) { err.show("Tick the box to agree to the Terms and Privacy Policy.", [agree]); agree.focus(); return; }
        var headers = boot.value ? { "X-Bootstrap-Token": boot.value } : {};
        busy(btn, api("POST", "/api/tenants", { email: email.value, password: pw.value, confirm_password: confirmPw.value, ref: read(REF_KEY), accept_terms: agree.checked }, headers)
          .then(function (res) {
            store(REF_KEY, null); store("va_seen_login", "1");
            return login(res.session || res.admin_token).then(function (m) {
              openDashboard(m && m.user && m.user.email_verified === false ? "#/start/verify" : "#/overview");
            });
          })
          .catch(function (x) {
            if (x.status === 401) { bootWrap.hidden = false; boot.focus(); err.show("Enter the setup code to create a business on this server.", [boot]); return; }
            err.show(x.message, x.status === 409 ? [email] : /match/i.test(x.message) ? [confirmPw] : /password/i.test(x.message) ? [pw] : []);
          }));
      } },
        h("h2", "Create your account"),
        ref ? h("div.ref-note", icon("spark", 15), h("span", "You were referred by another business: your discount is applied when you subscribe.")) : null,
        field("s-email", "Email", email),
        h("div.field",
          h("label", { for: "s-pw" }, "Password"),
          withPasswordToggle(pw), pwHint),
        field("s-confirm-pw", "Confirm password", withPasswordToggle(confirmPw), "Enter the same password again."),
        h("label.inline.legal-note", { for: "s-agree" }, agree, h("span.small", "I agree to the ", h("a", { href: "/legal/terms", target: "_blank" }, "Terms"),
          " and ", h("a", { href: "/legal/privacy", target: "_blank" }, "Privacy Policy"), ".")),
        bootWrap, btn);
      var err = formError(form);
      form.insertBefore(err.el, btn);
      card.appendChild(form);
      email.focus();
    }
    draw();
  }

  /** forced: false (the person chose to), "temporary" (logged in with a one-time password) or
   *  "leaked" (their password has since appeared in a data breach): forced ones can't be dismissed. */
  function changePasswordDialog(forced) {
    var body = clear(document.getElementById("dialog-body")), dlg = document.getElementById("dialog");
    var leaked = forced === "leaked";
    var done = false;
    // Esc or a click outside can't skip a required change: the browser may close the dialog anyway, so reopen it
    dlg.oncancel = forced ? function (e) { e.preventDefault(); } : null;
    dlg.onclose = forced ? function () { if (!done) setTimeout(function () { if (!dlg.open) { dlg.showModal(); nw.focus(); } }); } : null;
    var cur = h("input", { type: "password", id: "pw-cur", autocomplete: "current-password" });
    var nw = h("input", { type: "password", id: "pw-new", autocomplete: "new-password", minlength: 10, required: true });
    var pwHint = passwordStrengthHint(nw);
    var btn = h("button.btn.primary", { type: "submit" }, "Save password");
    body.appendChild(h("form.stack", { onsubmit: function (e) {
      e.preventDefault();
      busy(btn, api("POST", "/api/auth/password", { current: cur.value, new: nw.value }).then(function () { done = true; dlg.oncancel = dlg.onclose = null; toast("Password changed"); dlg.close(); }));
    } },
      h("h2", { id: "dialog-title", style: "margin-top:0" }, leaked ? "Time for a new password" : forced ? "Choose your own password" : "Change password"),
      leaked ? h("p.muted", "Your password has appeared in a data breach on another website, so attackers may try it here. "
        + "Choose a new one to keep using your account.")
        : forced ? h("p.muted", "You logged in with a one-time password. Pick a new one to keep using your account.") : null,
      forced ? null : h("div.field", h("label", { for: "pw-cur" }, "Current password"), withPasswordToggle(cur)),
      h("div.field", h("label", { for: "pw-new" }, "New password", h("span.help", "At least 10 characters, and not one that has leaked online.")), withPasswordToggle(nw), pwHint),
      h("div.row.end", forced ? null : h("button.btn.ghost", { type: "button", onclick: function () { dlg.close(); } }, "Cancel"), btn)));
    if (!dlg.open) dlg.showModal();
    (forced ? nw : cur).focus();
  }

  function passwordStrengthHint(input) {
    var hint = h("p.small.pw-strength", { role: "status", "aria-live": "polite" });
    function update() {
      var entered = !!input.value;
      var left = Math.max(0, 10 - input.value.length);
      hint.hidden = !entered;
      hint.textContent = entered && left ? "Weak password. Use at least 10 characters." : entered ? "Use a mix of letters, numbers, and symbols for a stronger password." : "";
      hint.classList.toggle("bad-text", !!left);
      hint.classList.toggle("ok-text", entered && !left);
    }
    input.addEventListener("input", update); hint.hidden = true; return hint;
  }

  // ---------- Progress ----------
  var STAGES = [
    ["crawling", "Visiting your website pages"],
    ["reading", "Reading each page"],
    ["facts", "Finding your business details"],
    ["indexing", "Making it searchable"],
    ["answers", "Writing starter answers"],
    ["checking", "Checking what it can answer"]
  ];

  /** " (12 of 37 found)" while visiting pages (the total grows as links turn up), " (3 of 10)" for the other steps. */
  function progressCount(p) {
    p = p || {};
    if (p.stage === "crawling") {
      if (!p.total) return p.done ? " (" + p.done + " so far)" : " (looking for pages…)";
      return " (" + p.done + " of " + p.total + " found)";
    }
    return p.total ? " (" + p.done + " of " + p.total + ")" : "";
  }

  function viewProgress() {
    var box = h("div");
    main.appendChild(h("div", header("Website reading", "We read your website to learn your services, area, hours and prices. "
      + "It usually takes a few minutes; you can leave this page and come back."), box));
    var again = h("button.btn", { type: "button", onclick: function (e) {
      busy(e.currentTarget, api("POST", "/api/admin/recrawl").then(function (r) {
        toast(r.message || "Reading your website again"); poll();
      }));
    } }, "Read my website again");

    function poll() {
      api("GET", "/api/admin/jobs").then(function (data) { renderProgress(box, data, again); }).catch(fail);
    }
    poll();
    timers.push(setInterval(poll, 2000));
  }

  function renderProgress(box, data, again, opts) {
    opts = opts || {};
    var prevDetails = box.querySelector("details.web-details");
    if (prevDetails) box._webDetailsOpen = prevDetails.open;
    clear(box);
    var job = (data.jobs || []).filter(function (j) { return j.kind === "crawl"; })[0];
    var site = me && me.website;
    var p = (job && job.progress) || {};
    var idx = STAGES.findIndex(function (s) { return s[0] === p.stage; });
    var finished = Boolean(job && job.status === "done");
    var failed = Boolean(job && job.status === "error");
    var running = Boolean(job && (job.status === "running" || job.status === "queued"));
    var canResume = Boolean(failed && data && data.can_resume);

    function stageLabel(st) {
      var match = STAGES.filter(function (x) { return x[0] === st; })[0];
      return match ? match[1] : st;
    }

    var badge = null;
    if (!site) badge = h("span.badge", "Not added");
    else if (!job) badge = h("span.badge.warn", "Not read yet");
    else if (finished) badge = h("span.badge.ok", icon("check", 12), "Up to date");
    else if (failed) badge = h("span.badge.bad", icon("alert", 12), "Needs attention");
    else badge = h("span.badge.info", job.status === "queued" ? "Queued" : "Reading website");

    if (again) {
      again.textContent = canResume ? "Resume reading website" : "Read my website again";
      again.disabled = running;
    }

    var domainText = site ? site.replace(/^https?:\/\//, "") : "";
    var head = opts.title ? h("div.web-head",
      h("div.web-id",
        h("span.web-ic", icon("globe", 18)),
        h("div.web-title-wrap",
          h("h2", "Your website"),
          site ? h("a.web-domain", { href: site, target: "_blank", rel: "noopener noreferrer", title: site }, domainText)
            : h("span.small.muted", "No website added yet"))),
      h("div.web-actions",
        badge,
        job && (finished || failed) ? again : null)) : null;

    if (!site) {
      box.appendChild(h("section.card.web-card.stack", head,
        h("p.muted.small", { style: "margin:0" }, "Add your website and we'll read it to fill in your services, area, hours and prices for you."),
        h("div.row", h("a.btn.primary.sm", { href: "#/profile" }, "Add my website"), h("a.btn.sm", { href: "#/profile" }, "Fill in my profile by hand"))));
      return;
    }

    var c = data.counts || {};
    var stats = h("div.stats",
      [["pages", "Pages read"], ["chunks", "Passages"], ["facts", "Facts found"], ["answers", "Answers ready"]].map(function (s) {
        return h("div.stat", h("b", String(c[s[0]] || 0)), h("span.muted.small", s[1]));
      }));

    if (!job) {
      var startBtn = h("button.btn.primary.sm", { type: "button", onclick: function (e) {
        if (startBtn.disabled) return;
        busy(e.currentTarget, api("POST", "/api/admin/crawl").then(function (r) { toast(r.message || "Started"); if (opts.onStart) opts.onStart(); }));
      } }, "Read my website");
      box.appendChild(h("section.card.web-card.stack", head,
        h("p.muted.small", { style: "margin:0" }, "We haven't read your website yet. Reading it takes a few minutes and fills in your profile and starter answers."),
        h("div.row", startBtn, h("a.btn.sm", { href: "#/profile" }, "Fill in my profile by hand"))));
      return;
    }

    var restartBtn = canResume ? h("button.btn.sm.ghost", { type: "button", onclick: function (e) {
      busy(e.currentTarget, api("POST", "/api/admin/recrawl?fresh=true").then(function () {
        toast("Restarting from first step");
        if (opts.onStart) opts.onStart();
      }).catch(fail));
    } }, "Restart from first step") : null;

    var steps = h("ol.steps", STAGES.map(function (s, i) {
      var cls = finished || i < idx ? "done" : i === idx ? (failed ? "err" : "now") : "";
      var label = s[1];
      if (i === idx && !finished && !failed) label += progressCount(p);
      return h("li", { class: cls }, h("span.ic", { "aria-hidden": "true" }, cls === "done" ? "✓" : cls === "err" ? "!" : ""), label);
    }));
    var pct = finished ? 100 : Math.round(((Math.max(idx, 0) + (p.total ? p.done / p.total : 0)) / STAGES.length) * 100);

    if (finished && opts.compact) {
      var readAt = job.finished_at ? h("span.muted.small", { title: when(job.finished_at) }, "Last read " + ago(job.finished_at)) : null;
      var details = h("details.web-details", { open: Boolean(box._webDetailsOpen), ontoggle: function () { box._webDetailsOpen = details.open; } },
        h("summary", "View reading details"),
        h("div.web-details-body", steps, stats));
      box.appendChild(h("section.card.web-card.stack", head,
        h("div.web-meta",
          readAt,
          h("span.muted.small", "Your website was read and used to prefill your profile and starter answers.")),
        h("div.row",
          h("a.btn.primary.sm", { href: "#/profile" }, "Check your business profile"),
          h("a.btn.sm", { href: "#/answers" }, "Review answers")),
        details));
    } else if (failed) {
      box.appendChild(h("section.card.web-card.stack", head,
        h("div.alert.bad", { role: "alert" },
          h("b", "We couldn't read your website."), " ", job.message || "",
          canResume
            ? h("p.small", { style: "margin:6px 0 0" }, "Click \"Resume reading website\" to continue from the failed step (" + stageLabel(data.resume_stage) + "), or restart from the beginning.")
            : h("p.small", { style: "margin:6px 0 0" }, "Check the address opens in your browser, then try again. You can also fill in your profile by hand.")),
        steps,
        h("div.row", opts.title ? null : again, restartBtn, h("a.btn.sm", { href: "#/profile" }, "Fill in my profile by hand"))));
    } else {
      var stageDesc = idx >= 0 ? (STAGES[idx][1] + progressCount(p)) : (job.status === "queued" ? "Waiting in queue…" : "Starting…");
      box.appendChild(h("section.card.web-card.stack", head,
        h("div.web-progress-head",
          h("span.small", h("b", stageDesc)),
          job.resumed_from ? h("span.muted.small", "Resumed from " + stageLabel(job.resumed_from)) : null),
        h("div.bar", { role: "progressbar", "aria-valuenow": pct, "aria-valuemin": 0, "aria-valuemax": 100 }, h("i", { style: "width:" + pct + "%" })),
        job.message ? h("p.muted.small", { style: "margin:0" }, job.message) : null,
        steps,
        !opts.compact ? stats : null,
        finished ? h("div.row", h("a.btn.primary", { href: "#/profile" }, "Check your business profile"),
          h("a.btn", { href: "#/answers" }, "Review answers"), opts.title ? null : again) : null));
    }

    if (finished || failed) {
      if (opts.onEnd) opts.onEnd(); else { timers.forEach(clearInterval); timers = []; }
      refreshMe().catch(function () {});
    }
  }

  // ---------- Icons (stroke, 24px grid) ----------
  var ICONS = {
    mail: "M4 6.5A1.5 1.5 0 0 1 5.5 5h13A1.5 1.5 0 0 1 20 6.5v11a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5zM4.5 6.5l7.5 6 7.5-6",
    pin: "M12 21s-6.5-5.7-6.5-11a6.5 6.5 0 0 1 13 0c0 5.3-6.5 11-6.5 11zM12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
    hash: "M5 9h14M5 15h14M10 3 8 21M16 3l-2 18",
    up: "M6 15l6-6 6 6",
    down: "M6 9l6 6 6-6",
    home: "M3 10.5 12 3l9 7.5M5 9v11h5v-6h4v6h5V9",
    lead: "M16 19v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1M9.5 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M19 8v6M22 11h-6",
    phone: "M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2",
    chat: "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12",
    help: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01",
    list: "M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01",
    profile: "M4 5h16v14H4zM8 10h.01M11 10h5M8 14h.01M11 14h5",
    book: "M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5zM4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5",
    wave: "M3 12h2M7 8v8M11 4v16M15 7v10M19 10v4M21 12h0",
    play: "M6 4l14 8-14 8z",
    cal: "M4 6h16v15H4zM4 10h16M8 3v5M16 3v5",
    fwd: "M15 5l6 6-6 6M21 11H9a6 6 0 0 0-6 6v2",
    code: "M8 7l-5 5 5 5M16 7l5 5-5 5",
    brush: "M12 21a9 9 0 1 1 0-18c5 0 9 3.6 9 8 0 2.5-2 4-4.5 4H15a2 2 0 0 0-1.5 3.3A1.6 1.6 0 0 1 12 21M7.5 11h.01M10.5 7h.01M15 7.5h.01",
    globe: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18",
    shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",
    gear: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1",
    check: "M5 12.5l4.5 4.5L19 7.5",
    alert: "M12 9v4M12 17h.01M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0",
    arrow: "M9 6l6 6-6 6",
    clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M12 7v5l3 2",
    x: "M6 6l12 12M18 6 6 18",
    card: "M3 6h18v12H3zM3 10h18M7 15h4",
    users: "M16 19v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1M9 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M22 19v-1a4 4 0 0 0-3-3.9M16 3.1a3.5 3.5 0 0 1 0 6.8",
    person: "M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8",
    gift: "M4 11h16v10H4zM2 7h20v4H2zM12 7v14M12 7S10.5 3 8 3a2 2 0 0 0 0 4M12 7s1.5-4 4-4a2 2 0 0 1 0 4",
    lock: "M6 11h12v10H6zM8 11V7a4 4 0 0 1 8 0v4",
    switch: "M7 7h13l-3-3M17 17H4l3 3",
    search: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16M21 21l-4.3-4.3",
    download: "M12 4v11M7 10l5 5 5-5M5 20h14",
    back: "M15 18l-6-6 6-6",
    refresh: "M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7",
    volume: "M11 5 6 9H3v6h3l5 4zM15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13",
    edit: "M4 20h4L18.5 9.5a2.1 2.1 0 0 0-3-3L5 17zM13.5 6.5l3 3",
    plus: "M12 5v14M5 12h14",
    copy: "M9 9h11v11H9zM5 15H4V4h11v1",
    logout: "M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l5-5-5-5M15 12H4",
    collapse: "M11 17l-5-5 5-5M18 17l-5-5 5-5",
    spark: "M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M5.6 18.4l2.8-2.8M15.6 8.4l2.8-2.8",
    trash: "M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14M10 11v5M14 11v5",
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
      onmousedown: function (e) {
        e.preventDefault();
      },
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

    function resetState() {
      if (show) {
        show = false;
        input.type = "password";
        toggle.setAttribute("aria-label", "Show password");
        toggle.setAttribute("title", "Show password");
        clear(toggle).appendChild(icon("eye", 16));
      }
    }

    setTimeout(function () {
      var form = input.form || wrap.closest("form");
      if (form) form.addEventListener("reset", resetState);
    }, 0);

    return wrap;
  }
  document.querySelectorAll("#nav [data-ic]").forEach(function (a) {
    a.insertBefore(icon(a.getAttribute("data-ic")), a.firstChild);
    if (!a.closest(".acct-menu")) a.setAttribute("data-tip", a.querySelector(".lbl").textContent);   // tooltip in the collapsed rail
  });

  // ---------- Sidebar: full on desktop, icon rail when collapsed or mid-width, drawer on phones ----------
  var NAV_MINI_KEY = "va_nav_mini";
  var nav = document.getElementById("nav"), navToggle = document.getElementById("nav-toggle");
  var backdrop = document.getElementById("nav-backdrop"), collapseBtn = document.getElementById("nav-collapse");
  var phone = window.matchMedia("(max-width: 768px)");

  function applyMini() {
    var pref = read(NAV_MINI_KEY);
    var mini = !phone.matches && (pref ? pref === "1" : window.innerWidth < 1100);
    document.body.classList.toggle("nav-mini", mini);
    collapseBtn.setAttribute("aria-label", mini ? "Expand menu" : "Collapse menu");
    collapseBtn.title = (mini ? "Expand menu" : "Collapse menu") + " ( [ )";
  }
  function setDrawer(open) {
    document.body.classList.toggle("nav-open", open);
    backdrop.hidden = !open;
    navToggle.setAttribute("aria-expanded", String(open));
    navToggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    if (open) {
      var current = nav.querySelector('[aria-current="page"]') || nav.querySelector("a");
      current.focus({ preventScroll: true });
    }
  }
  navToggle.addEventListener("click", function () { setDrawer(!document.body.classList.contains("nav-open")); });
  backdrop.addEventListener("click", function () { setDrawer(false); navToggle.focus(); });
  document.getElementById("nav-close").addEventListener("click", function () { setDrawer(false); navToggle.focus(); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && document.body.classList.contains("nav-open")) { setDrawer(false); navToggle.focus(); }
  });
  nav.addEventListener("click", function (e) { if (e.target.closest("a") && phone.matches) setDrawer(false); });
  function toggleMini() { store(NAV_MINI_KEY, document.body.classList.contains("nav-mini") ? "0" : "1"); applyMini(); }
  collapseBtn.addEventListener("click", toggleMini);
  document.addEventListener("keydown", function (e) {   // "[" toggles the sidebar, as in Linear or Notion
    var t = e.target, typing = t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName);
    if (e.key === "[" && !typing && !e.metaKey && !e.ctrlKey && !e.altKey && !phone.matches && token) toggleMini();
  });

  // account card and its menu
  var acctBtn = document.getElementById("acct-btn"), acctMenu = document.getElementById("acct-menu");
  function setAcct(open) {
    acctMenu.hidden = !open;
    acctBtn.setAttribute("aria-expanded", String(open));
    if (open) acctMenu.querySelector("[role=menuitem]").focus();
  }
  acctBtn.addEventListener("click", function (e) { e.stopPropagation(); setAcct(acctMenu.hidden); });
  acctMenu.addEventListener("click", function (e) { if (e.target.closest("[role=menuitem]")) setAcct(false); });
  document.addEventListener("click", function (e) { if (!acctMenu.hidden && !acctMenu.contains(e.target)) setAcct(false); });
  acctMenu.addEventListener("keydown", function (e) {
    var items = Array.prototype.slice.call(acctMenu.querySelectorAll("[role=menuitem]")), i = items.indexOf(document.activeElement);
    if (e.key === "Escape") { e.stopPropagation(); setAcct(false); acctBtn.focus(); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); items[(i + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length].focus();
    }
  });
  function placeTip(e) {   // the rail's tooltips are position:fixed, so give them this item's height
    var el = e.target.closest && e.target.closest("[data-tip]");
    if (el) { var r = el.getBoundingClientRect(); el.style.setProperty("--y", (r.top + r.height / 2) + "px"); }
  }
  nav.addEventListener("mouseover", placeTip);
  nav.addEventListener("focusin", placeTip);
  phone.addEventListener("change", function () { setDrawer(false); applyMini(); });
  window.addEventListener("resize", function () { if (!read(NAV_MINI_KEY)) applyMini(); });
  applyMini();

  // ---------- Overview (dashboard home) ----------
  var OV_DAYS_KEY = "va_ov_days";

  function viewOverview() {
    var days = read(OV_DAYS_KEY) === "30" ? 30 : 7;
    var body = skFill(h("div.ov"), skOverview());
    var seg = h("div.seg", { role: "group", "aria-label": "Period" }, [7, 30].map(function (d) {
      return h("button", { type: "button", "aria-pressed": String(d === days), onclick: function () {
        days = d; store(OV_DAYS_KEY, String(d));
        seg.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.textContent === "Last " + d + " days")); });
        load();
      } }, "Last " + d + " days");
    }));
    var hour = new Date().getHours();
    var hello = (hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening");
    main.appendChild(h("div",
      h("div.ov-head",
        h("div", h("h1", hello), h("p.muted", "Here's how your receptionist is doing for " + ((me && me.display_name) || "your business") + ".")),
        h("div.row", seg, h("a.btn", { href: "#/test" }, icon("play", 15), "Try it"))),
      body));

    var inflight = false;
    function load() {
      if (inflight || !main.contains(body)) return; inflight = true;
      api("GET", "/api/admin/overview?days=" + days + "&tz=" + encodeURIComponent(localZone())).then(function (d) {
        if (main.contains(body)) renderOverview(body, d);
      }).catch(fail).then(function () { inflight = false; });
    }
    load();
    timers.push(setInterval(function () { if (!document.hidden && main.contains(body)) load(); }, 15000));
  }

  function fmtDelta(k) {
    if (k.previous == null) return null;
    var a = k.value || 0, b = k.previous || 0;
    if (!a && !b) return h("span.delta.flat", "No change");
    if (!b) return h("span.delta.up", "▲ from 0");
    var pct = Math.round(((a - b) / b) * 100);
    return h("span.delta." + (pct > 0 ? "up" : pct < 0 ? "down" : "flat"),
      (pct > 0 ? "▲ " : pct < 0 ? "▼ " : "") + Math.abs(pct) + "%");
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

  /** "Changes not published" banner, once the assistant is live and the profile or answers changed since. */
  function publishBanner(after) {
    if (!me || !me.kb_version || me.unpublished_changes === false) return null;
    var btn = h("button.btn.primary", { type: "button", onclick: function () { publish(btn, false, after); } }, "Publish changes");
    return h("section.card.banner.pub-banner",
      h("div.banner-ic", icon("spark", 20)),
      h("div.grow", h("b", "You have changes that aren't live yet"),
        h("p.muted.small", "You've changed your business profile or answers since you last published. Publish to put them live in chat and on calls.")),
      btn);
  }

  function renderOverview(box, d) {
    clear(box);
    var k = d.kpis, prevLabel = "vs previous " + d.days + " days";

    if (me && me.billing_status === "pending") {
      box.appendChild(h("a.card.banner.link.trial-banner", { href: "#/billing/start" },
        h("div.banner-ic", icon("card", 20)),
        h("div.grow", h("b", "Your assistant isn't live on your website yet"),
          h("p.muted.small", "Set it up and test it here for free. Choose a plan when you're ready to put it live.")),
        icon("arrow")));
    }
    var pb = publishBanner(function () { route(); });
    if (pb) box.appendChild(pb);

    // setup checklist, until everything is done
    var list = d.checklist || [], done = list.filter(function (c) { return c.done; }).length;
    function pubBtn(cls, text) {
      var b = h("button." + cls, { type: "button", onclick: function () { publish(b, false, function () { route(); }); } }, text || "Publish your assistant");
      return b;
    }
    if (done < list.length) {
      var next = list.filter(function (c) { return !c.done; })[0];
      box.appendChild(h("section.card.setup", { "aria-labelledby": "setup-h" },
        h("div.setup-head",
          ring(done / list.length, done + "/" + list.length),
          h("div.grow", h("h2", { id: "setup-h" }, "Finish setting up"),
            h("p.muted.small", done === 0 ? "A few steps and your assistant is ready for customers."
              : (list.length - done) + " step" + (list.length - done > 1 ? "s" : "") + " left. Next: " + next.label.toLowerCase() + ".")),
          next.key === "publish" ? pubBtn("btn.primary") : h("a.btn.primary", { href: next.href }, next.label)),
        h("ol.setup-list", list.map(function (c) {
          if (c.key === "publish" && !c.done) {      // publishing happens right here (there's no header button)
            return h("li.pub-step", h("div.pub-row",
              h("span.tick"), h("span.grow", { title: "Puts your approved answers live in chat and on calls" }, c.label),
              pubBtn("btn.sm.primary", "Publish")));
          }
          return h("li", { class: c.done ? "done" : "" },
            h("a", { href: c.href },
              h("span.tick", c.done ? icon("check", 14) : null),
              h("span.grow", c.label),
              c.note && !c.done ? h("span.badge.warn", c.note) : null,
              c.done ? h("span.muted.small", "Done") : icon("arrow", 16)));
        }))));
    }

    // KPIs
    var tiles = [
      ["Conversations", k.conversations, "chat", "#/conversations"],
      ["Leads captured", k.leads, "lead", "#/leads"],
      ["Calls answered", k.calls, "phone", "#/calls", k.call_minutes.value + " min talked"],
      ["Bookings", k.bookings, "cal", "#/calendar"],
      ["Answered by AI", k.answer_rate, "spark", "#/answers",
        k.answer_rate.replies ? k.answer_rate.replies + " replies" : "No replies yet", true],
      ["Emergencies", k.emergencies, "alert", "#/leads"]
    ];
    box.appendChild(h("div.kpis.ov-kpis", tiles.map(function (t) {
      var val = t[1].value == null ? "–" : t[5] ? t[1].value + "%" : String(t[1].value);
      return h("a.kpi", { href: t[3], style: t[0] === "Bookings" || t[0] === "Conversations" ? "display:none" : "" },
        h("div.kpi-top", h("span.muted.small", t[0]), h("span.kpi-ic", icon(t[2], 16))),
        h("div.kpi-val", val),
        h("div.kpi-foot", t[5] ? null : fmtDelta(t[1]), h("span.muted.small", t[4] || (t[5] ? "" : prevLabel))));
    })));

    // chart + activity
    box.appendChild(h("div.ov-grid",
      chartCard(d),
      // as tall as the chart beside it, never taller: more than fits scrolls inside the card
      h("section.card.feed-card", { "aria-labelledby": "feed-h" },
        h("div.card-head", h("h2", { id: "feed-h" }, "Recent activity"),
          h("a.btn.sm.feed-all", { href: "#/leads" }, "View all", icon("arrow", 14))),
        d.activity.length ? h("div.feed-scroll", { tabindex: "0", role: "group", "aria-label": "Recent activity, newest first" }, h("ul.feed.compact", d.activity.map(function (a) {
          var ic = a.kind === "lead" ? (a.urgency === "emergency" ? "alert" : "lead") : a.kind === "call" ? "phone" : "cal";
          var what = a.kind === "lead" ? (a.urgency === "emergency" ? "Urgent lead" : "New lead")
            : a.kind === "call" ? (a.live ? "Live call" : "Call answered") : "Booking";
          return h("li", h("a", { href: a.href },
            h("span.feed-ic." + (a.urgency === "emergency" ? "bad" : a.kind), icon(ic, 15)),
            h("span.grow", h("b", what), a.title && a.kind !== "call" ? " · " + a.title : "",
              a.text ? h("span.feed-sub", a.kind === "booking" && a.start ? a.text + " · " + when(a.start) : a.text) : null),
            h("span.muted.small.nowrap", a.live ? h("span.badge.ok", "Live") : ago(a.at))));
        }))) : h("div.empty.small", icon("chat", 22), h("p", "No activity yet. Leads, calls and bookings show up here as they happen.")))));

  }

  /** Circular progress for the setup checklist. */
  function ring(frac, label) {
    var r = 20, c = 2 * Math.PI * r;
    return h("div.ring", { role: "img", "aria-label": label + " steps done", html:
      '<svg width="52" height="52" viewBox="0 0 52 52" aria-hidden="true"><circle cx="26" cy="26" r="' + r + '" fill="none" stroke="var(--line)" stroke-width="5"/>'
      + '<circle cx="26" cy="26" r="' + r + '" fill="none" stroke="var(--accent)" stroke-width="5" stroke-linecap="round" stroke-dasharray="'
      + (c * frac).toFixed(1) + ' ' + c.toFixed(1) + '" transform="rotate(-90 26 26)"/></svg><span>' + label + '</span>' });
  }

  /** Single-series bar chart (conversations per day) with a hover tooltip and a hidden table. */
  function localZone() { try { return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC"; } catch (e) { return "UTC"; } }

  // What the overview's chart can show; the user picks one, and the choice is kept on this device.
  //   per day: [key, title, one, many]: a bar for each day
  //   split:   how the period's conversations or leads divide: a ring (parts of a whole) or ranked bars (stages)
  //   busy:    when conversations start: by hour of the day, or by day of the week
  var CHARTS = [["conversations", "Conversations", "conversation", "conversations"]];
  var SPLITS = [["channels", "How people get in touch", "ring", "conversation", "conversations"],
    ["outcomes", "How conversations end", "ring", "conversation", "conversations"]];
  var BUSY = [["hours", "Busiest hours"], ["weekdays", "Busiest days of the week"]];
  var WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  function count(n, one, many) { return n + " " + (n === 1 ? one : many); }
  function hourText(hr) { return (hr % 12 || 12) + (hr < 12 ? " am" : " pm"); }

  function chartCard(d) {
    var bd = d.breakdowns || {}, known = {};
    CHARTS.concat(SPLITS, BUSY).forEach(function (c) { known[c[0]] = c; });
    var cur = known[read("ov-chart")] ? read("ov-chart") : CHARTS[0][0];
    var title = h("h2", { id: "act-h" }), sub = h("p.muted.small"), body = h("div");
    // three kinds of chart as tabs, and under them one button for each chart of that kind (no dropdown to open)
    var GROUPS = [["Per day", CHARTS], ["Breakdown", SPLITS], ["Busy times", BUSY]];
    var style = read("ov-chart-style") === "line" ? "line" : "bars";       // how a per-day chart is drawn
    var tabs = h("div.seg.sm", { role: "group", "aria-label": "Kind of chart" }), chips = h("div.ch-chips", { role: "group", "aria-label": "What the chart shows" });
    var styleSeg = h("div.seg.sm.ch-style", { role: "group", "aria-label": "Draw it as" }, [["bars", "Bars"], ["line", "Line"]].map(function (o) {
      return h("button", { type: "button", "data-v": o[0], onclick: function () { style = o[0]; store("ov-chart-style", style === "bars" ? null : style); draw(); } }, o[1]);
    }));
    function groupOf(key) { return GROUPS.filter(function (g) { return g[1].indexOf(known[key]) >= 0; })[0]; }
    function choose(key) { cur = key; store("ov-chart", cur === CHARTS[0][0] ? null : cur); draw(); }
    function controls() {
      var g = groupOf(cur);
      clear(tabs); clear(chips);
      GROUPS.forEach(function (x) {
        tabs.appendChild(h("button", { type: "button", "aria-pressed": String(x === g), onclick: function () { if (x !== groupOf(cur)) choose(x[1][0][0]); } }, x[0]));
      });
      g[1].forEach(function (c) {
        chips.appendChild(h("button", { type: "button", style: c[0] === "conversations" ? "display:none" : "", "aria-pressed": String(c[0] === cur), onclick: function () { choose(c[0]); } }, c[1]));
      });
      chips.style.display = g[1] === CHARTS ? "none" : "";
      styleSeg.hidden = g[1] !== CHARTS;
      styleSeg.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.v === style)); });
    }
    function period() { return " in the last " + d.days + " days"; }
    function draw() {
      var c = known[cur], el;
      controls();
      if (CHARTS.indexOf(c) >= 0) {
        var total = d.series.reduce(function (n, s) { return n + (s[cur] || 0); }, 0);
        title.textContent = c[1] + " per day";
        sub.textContent = total + period();
        el = columnChart(d.series.map(function (s) {
          var dt = new Date(s.day + "T00:00:00"), v = s[cur] || 0;
          return { value: v, cell: s.day,
            tick: d.series.length > 10 ? dt.getDate() + "/" + (dt.getMonth() + 1) : dt.toLocaleDateString(undefined, { weekday: "short" }),
            head: dt.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" }), text: count(v, c[2], c[3]),
            row: CHARTS.map(function (m) { return s[m[0]] || 0; }) };
        }), { every: d.series.length > 10 ? 5 : 1, first: "Day", cols: CHARTS.map(function (m) { return m[1]; }), line: style === "line" });
      } else if (SPLITS.indexOf(c) >= 0) {
        var parts = bd[cur] || [], sum = parts.reduce(function (n, p) { return n + p.n; }, 0);
        title.textContent = c[1];
        sub.textContent = count(sum, c[3], c[4]) + period();
        el = !sum ? chartEmpty("No " + c[4] + period() + ".") : c[2] === "ring" ? ringChart(parts, sum, c) : rowsChart(parts, sum, c);
      } else {
        var vals = bd[cur] || [], all = vals.reduce(function (n, v) { return n + v; }, 0), top = Math.max.apply(null, vals.concat([0]));
        var best = vals.indexOf(top), hoursView = cur === "hours";
        title.textContent = c[1];
        sub.textContent = !all ? "When conversations start" + period()
          : "Most conversations start " + (hoursView ? "between " + hourText(best) + " and " + hourText((best + 1) % 24) : "on a " + WEEKDAYS[best]) + " · your local time";
        el = !all ? chartEmpty("No conversations" + period() + ".") : columnChart(vals.map(function (v, i) {
          return { value: v, cell: hoursView ? hourText(i) + " to " + hourText((i + 1) % 24) : WEEKDAYS[i],
            tick: hoursView ? hourText(i).replace(" ", "") : WEEKDAYS[i].slice(0, 3),
            head: hoursView ? hourText(i) + " to " + hourText((i + 1) % 24) : WEEKDAYS[i], text: count(v, "conversation", "conversations"),
            more: all ? Math.round(100 * v / all) + "% of them" : null, row: [v] };
        }), { every: hoursView ? 3 : 1, first: hoursView ? "Hour" : "Day", cols: ["Conversations"], narrow: hoursView });
      }
      clear(body).appendChild(el);
    }
    draw();
    return h("section.card", { "aria-labelledby": "act-h" }, h("div.card-head.ch-head", h("div", title, sub), tabs),
      h("div.ch-bar", chips, styleSeg), body);
  }
  function chartEmpty(text) { return h("div.empty.small", icon("chat", 22), h("p", text)); }
  function chartTable() { return null; }

  /** Parts of one whole, as a ring: each part keeps its own colour (by its place in the list, never by size), with a
   *  gap between parts, the total in the middle, and a legend that names every part with its number and share. */
  function ringChart(parts, sum, c) {
    var R = 80, r = 52, C = 100, at = -Math.PI / 2, svg = '<svg viewBox="0 0 200 200" class="dnt-svg" role="img" aria-label="' + c[1] + '">';
    var live = parts.filter(function (p) { return p.n > 0; });
    function pt(rad, ang) { return (C + rad * Math.cos(ang)).toFixed(2) + "," + (C + rad * Math.sin(ang)).toFixed(2); }
    parts.forEach(function (p, i) {
      if (!p.n) return;
      var span = p.n / sum * Math.PI * 2, a0 = at, a1 = at + span, big = span > Math.PI ? 1 : 0;
      at = a1;
      if (live.length === 1) { a1 = a0 + Math.PI * 2 - 0.0001; big = 1; }
      svg += '<path class="seg" data-i="' + i + '" style="fill:var(--viz-' + (i + 1) + ')" d="M' + pt(R, a0) + 'A' + R + ',' + R + ' 0 ' + big + ' 1 ' + pt(R, a1)
        + 'L' + pt(r, a1) + 'A' + r + ',' + r + ' 0 ' + big + ' 0 ' + pt(r, a0) + 'Z"/>';
    });
    svg += "</svg>";
    var big = h("b"), small = h("span.muted.small");
    function centre(p) { big.textContent = String(p ? p.n : sum); small.textContent = p ? p.label : (sum === 1 ? c[3] : c[4]); }
    centre(null);
    var ring = h("div.dnt", { html: svg }, h("div.dnt-mid", big, small));
    var rows = parts.map(function (p, i) {
      return h("li", { tabindex: "0", "data-i": String(i), class: p.n ? "" : "none" },
        h("i", { style: "background:var(--viz-" + (i + 1) + ")" }), h("span.grow", p.label),
        h("b", String(p.n)), h("span.muted.small", Math.round(100 * p.n / sum) + "%"));
    });
    var legend = h("ul.dnt-legend", rows), wrap = h("div.dnt-wrap", ring, legend);
    function focus(i) {
      wrap.querySelectorAll(".seg").forEach(function (s) { s.classList.toggle("dim", i != null && s.getAttribute("data-i") !== String(i)); });
      rows.forEach(function (li, n) { li.classList.toggle("on", i != null && n === +i); });
      centre(i == null ? null : parts[+i]);
    }
    wrap.addEventListener("mouseover", function (e) { var t = e.target.closest("[data-i]"); focus(t ? t.getAttribute("data-i") : null); });
    wrap.addEventListener("mouseleave", function () { focus(null); });
    wrap.addEventListener("focusin", function (e) { var t = e.target.closest("[data-i]"); focus(t ? t.getAttribute("data-i") : null); });
    wrap.addEventListener("focusout", function () { focus(null); });
    return h("div", wrap, chartTable("", [c[4].charAt(0).toUpperCase() + c[4].slice(1), "Share"],
      parts.map(function (p) { return [p.label, [p.n, Math.round(100 * p.n / sum) + "%"]]; })));
  }

  /** Stages in their own order, one bar each on the same scale, with the number and its share at the end of the row. */
  function rowsChart(parts, sum, c) {
    var top = Math.max.apply(null, parts.map(function (p) { return p.n; }).concat([1]));
    return h("div", h("ul.rows-chart", parts.map(function (p) {
      return h("li", { title: p.label + ": " + count(p.n, c[3], c[4]) + " (" + Math.round(100 * p.n / sum) + "%)" },
        h("span.rc-name", p.label), h("span.rc-track", h("i", { style: "width:" + (p.n / top * 100) + "%" })),
        h("b", String(p.n)), h("span.muted.small", Math.round(100 * p.n / sum) + "%"));
    })), chartTable("", [c[4].charAt(0).toUpperCase() + c[4].slice(1), "Share"],
      parts.map(function (p) { return [p.label, [p.n, Math.round(100 * p.n / sum) + "%"]]; })));
  }

  /** One bar for each item, left to right. items: [{value, tick (under the bar), head/text/more (the hover card),
   *  cell (first table cell), row (the table's values)}]; opt: {every: label every nth bar, first, cols: table headings}. */
  function columnChart(items, opt) {
    var W = main.clientWidth < 640 ? 360 : 640, H = W < 640 ? 180 : 200, padL = 28, padB = 22, padT = 10;
    var max = Math.max(1, Math.max.apply(null, items.map(function (s) { return s.value; })));
    var step = max <= 4 ? 1 : Math.ceil(max / 4);
    var top = step * Math.ceil(max / step);
    var n = items.length, slot = (W - padL) / n, bw = Math.max(4, Math.min(28, slot - 2));
    var y = function (v) { return padT + (H - padT - padB) * (1 - v / top); };
    var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" class="chart-svg" aria-hidden="true">';
    for (var g = 0; g <= top; g += step) {
      svg += '<line x1="' + padL + '" x2="' + W + '" y1="' + y(g) + '" y2="' + y(g) + '" class="grid"/>'
        + '<text x="' + (padL - 6) + '" y="' + (y(g) + 4) + '" class="axis" text-anchor="end">' + g + '</text>';
    }
    var esc = function (t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;"); };
    if (opt.line) {
      var pts = items.map(function (s, i) { return [padL + (i + 0.5) * slot, y(s.value)]; });
      var d = pts.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1); }).join("");
      svg += '<path class="area" d="' + d + 'L' + pts[n - 1][0].toFixed(1) + ',' + (H - padB) + 'L' + pts[0][0].toFixed(1) + ',' + (H - padB) + 'Z"/>'
        + '<path class="line" d="' + d + '"/>';
      if (n <= 14) pts.forEach(function (p) { svg += '<circle class="dot" cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="3.5"/>'; });
    }
    items.forEach(function (s, i) {
      var x = padL + i * slot + (slot - bw) / 2, v = s.value, yy = y(v), hgt = H - padB - yy;
      if (v > 0 && !opt.line) {
        var r = Math.min(4, bw / 2, hgt);
        svg += '<path class="bar" d="M' + x + ',' + (H - padB) + 'V' + (yy + r) + 'Q' + x + ',' + yy + ' ' + (x + r) + ',' + yy
          + 'H' + (x + bw - r) + 'Q' + (x + bw) + ',' + yy + ' ' + (x + bw) + ',' + (yy + r) + 'V' + (H - padB) + 'Z"/>';
      }
      if (i % opt.every === 0 || (i === n - 1 && !opt.narrow)) {
        svg += '<text x="' + (x + bw / 2) + '" y="' + (H - 6) + '" class="axis" text-anchor="middle">' + esc(s.tick) + '</text>';
      }
    });
    svg += '<line x1="' + padL + '" x2="' + W + '" y1="' + (H - padB) + '" y2="' + (H - padB) + '" class="base"/></svg>';

    var tip = h("div.tip", { hidden: true });
    var hit = h("div.chart-hit");
    var wrap = h("div.chart", { html: svg }, hit, tip);
    items.forEach(function (s, i) {
      hit.appendChild(h("span", { style: "left:" + ((padL + i * slot) / W * 100) + "%;width:" + (slot / W * 100) + "%",
        tabindex: "0", "aria-label": s.head + ": " + s.text,
        onmouseenter: show, onfocus: show, onmouseleave: hide, onblur: hide }));
      function show(e) {
        clear(tip).appendChild(h("div", h("b", s.head), h("div", s.text), s.more ? h("div.muted", s.more) : null));
        tip.hidden = false;
        var pct = (padL + (i + 0.5) * slot) / W * 100;
        tip.style.left = Math.min(85, Math.max(15, pct)) + "%";
        e.currentTarget.classList.add("on");
      }
      function hide(e) { tip.hidden = true; e.currentTarget.classList.remove("on"); }
    });
    return h("div", wrap, chartTable(opt.first, opt.cols, items.map(function (s) { return [s.cell, s.row]; })));
  }

  // ---------- Business profile ----------
  var GROUPS = [
    ["Basics", ["business_name", "phone", "email", "reviews_url", "years_in_business", "address"]],
    ["Hours and emergencies", ["office_hours", "emergency_available", "emergency_hours", "on_call_phone", "callback_minutes"]],
    ["Services", ["services_offered", "services_not_offered", "materials_brands"]],
    ["Prices and quotes", ["free_estimate", "callout_fee", "quote_process", "deposit", "price_book"]],
    ["Timeline", ["lead_time", "job_duration", "weather_policy"]],
    ["Guarantees and credentials", ["warranty_workmanship", "warranty_manufacturer", "credentials", "license_number", "liability_insurance", "insurance_claims_help"]],
    ["Payment and extras", ["finance", "payment_methods", "cleanup_policy", "permits"]]
  ];
  // [icon, what the section is for]
  var GROUP_META = {
    "Basics": ["profile", "Who you are and how customers reach you."],
    "Hours and emergencies": ["clock", "When you're open, and what happens when it can't wait."],
    "Services": ["list", "What you do, and what you don't, so nobody is promised the wrong job."],
    "Prices and quotes": ["card", "How quotes work and the guide prices your assistant may give."],
    "Timeline": ["cal", "How soon you can start and how long jobs take."],
    "Guarantees and credentials": ["shield", "What backs your work: warranties, accreditations and insurance."],
    "Payment and extras": ["gift", "How customers pay, and the small things they ask about."],
    "Other": ["help", "Everything else your assistant can use."]
  };
  // what an empty field invites (never "Not set")
  var FIELD_HINT = { business_name: "Your trading name", phone: "The number customers call", email: "name@yourbusiness.com",
    reviews_url: "https://\u2026", years_in_business: "e.g. 15", address: "Street, town and postcode",
    emergency_hours: "e.g. 24/7", on_call_phone: "Mobile for emergencies", callback_minutes: "e.g. 30" };
  var ORIGIN = { crawl: ["From your website", ""], llm: ["Suggested by AI", "warn"], owner_edit: ["Set by you", "ok"] };

  var profileBox = null;

  /** Business profile: core business facts (Profile) and extra questions (More about you), as two tabs of one screen. */
  function viewProfile(args) {
    var tab = (args || [])[0] === "facts" || (args || [])[0] === "more" ? "facts" : "profile";
    main.appendChild(h("div.asst-head",
      h("h1", "Business profile"),
      h("p.muted", "The facts your assistant quotes to customers. It never says anything about your business that isn't here.")));
    main.appendChild(h("div.ftabs.asst-tabs", { role: "tablist", "aria-label": "Business profile" },
      [["profile", "Your details"], ["facts", "More about you"]].map(function (t) {
        return h("button", { type: "button", role: "tab", "aria-selected": String(t[0] === tab),
          onclick: function () {
            if (t[0] !== tab) {
              var target = t[0] === "profile" ? "#/profile" : "#/profile/" + t[0];
              if (window.onbeforeunload && window.onbeforeunload() !== undefined) {
                return ask({ title: "Discard your changes?", text: "You have unsaved changes on this tab. If you leave now, they're lost.",
                  tone: "warn", icon: "undo", ok: "Discard changes", cancel: "Keep editing" })
                  .then(function (ok) { if (ok) { window.onbeforeunload = null; location.hash = target; } });
              }
              location.hash = target;
            }
          } }, t[1]);
      })));
    main.classList.add("asst-page");
    cleanups.push(function () { main.classList.remove("asst-page"); });
    inTab = true;
    try {
      if (tab === "facts") {
        viewFacts();
      } else {
        loadProfile();
      }
    } finally {
      inTab = false;
    }
  }

  function loadProfile() {
    if (profileBox && profileBox.isConnected) {
      skFill(profileBox, skProfile());
    } else {
      profileBox = h("div.pf-content");
      main.appendChild(h("div", profileBox));
      skFill(profileBox, skProfile());
    }
    api("GET", "/api/admin/profile").then(function (data) { renderProfile(data); }).catch(fail);
  }

  function renderProfile(data) {
    var target = (profileBox && profileBox.isConnected) ? profileBox : main;
    var platformOnly = !!(me && me.conversation_diagnostics);
    target.classList.toggle("customer-profile", !platformOnly);
    if (!platformOnly) target.style.setProperty("--profile-summary-height", "0px");
    clear(target);
    var fields = data.fields || {}, schema = data.schema, edits = {};
    var byKey = {}; schema.fields.forEach(function (f) { byKey[f.key] = f; });
    var saveBtn = h("button.btn.primary", { type: "button", disabled: true }, "Save changes");
    var saveNote = h("span.muted.small", "No changes");

    function mark(key, value, wrap) {
      edits[key] = value; wrap.classList.add("dirty");
      if (know && know.policy && know.policy[key] === "mandatory") wrap.classList.toggle("req-missing", !validProfileValue(key, value));
      var n = Object.keys(edits).length;
      saveBtn.disabled = false; saveNote.textContent = n + " unsaved change" + (n > 1 ? "s" : "");
    }
    window.onbeforeunload = function () { return Object.keys(edits).length ? "" : undefined; };
    cleanups.push(function () { window.onbeforeunload = null; });

    saveBtn.addEventListener("click", function () {
      busy(saveBtn, api("PATCH", "/api/admin/profile", edits).then(function (res) {
        if (GAPS_ADDED.length) { api("POST", "/api/admin/price-gaps/resolve", { ids: GAPS_ADDED.slice() }).catch(function () {}); GAPS_ADDED = []; }
        toast("Saved. Your answers were updated.");
        renderProfile(res); refreshMe();
      }));
    });

    var know = data.knowledge || { policy: {}, missing: [] }, missingKeys = {};
    function validProfileValue(key, value) {
      value = String(value == null ? "" : value).trim();
      if (!value) return false;
      if (key === "email") return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value);
      if (key === "phone" || key === "on_call_phone") { var digits = value.replace(/\D/g, ""); return digits.length >= 7 && digits.length <= 15; }
      return true;
    }
    var missingItems = know.missing.filter(function (m) {
      var field = fields[m.key], value = field && field.value;
      return !validProfileValue(m.key, value);
    });
    missingItems.forEach(function (m) { missingKeys[m.key] = 1; });
    if ((data.review || []).length) target.appendChild(reviewList(data.review, byKey));

    var grouped = {};
    GROUPS.forEach(function (g) { g[1].forEach(function (k) { grouped[k] = true; }); });
    var others = schema.fields.filter(function (f) { return !grouped[f.key]; }).map(function (f) { return f.key; });
    var groups = others.length ? GROUPS.concat([["Other", others]]) : GROUPS;
    function filled(key) {
      var f = fields[key], v = f ? f.value : null;
      if (v == null || v === "") return false;
      if (key === "email" || key === "phone" || key === "on_call_phone") return validProfileValue(key, v);
      if (Array.isArray(v)) return v.length > 0;
      if (typeof v === "object") return Object.keys(v).length > 0;
      return true;
    }
    var total = 0, done = 0, toCheck = 0;
    var stats = groups.map(function (g) {
      var keys = g[1].filter(function (k) { return byKey[k]; });
      var n = keys.filter(filled).length, miss = keys.filter(function (k) { return missingKeys[k]; }).length;
      total += keys.length; done += n;
      keys.forEach(function (k) { if (needsCheck(fields[k])) toCheck++; });
      return { name: g[0], keys: keys, done: n, missing: miss, id: "pf-sec-" + g[0].toLowerCase().replace(/[^a-z]+/g, "-") };
    });
    var required = missingItems.length, pct = total ? Math.round(done * 100 / total) : 0;

    // 1. how complete the profile is, and the one thing to do next
    var summary = h("section.card.pfx-sum" + (required ? ".warn" : ""),
      h("div.pfx-ring", { style: "--p:" + pct, role: "img", "aria-label": pct + "% of your details filled in" }, h("b", pct + "%")),
      h("div.pfx-sum-main",
        h("h2", required ? required + (required === 1 ? " required detail is" : " required details are") + " missing"
          : pct === 100 ? "Your profile is complete" : "Your assistant has what it needs"),
        h("p.muted", required ? "Your assistant can't go live until " + (required === 1 ? "it's" : "they're") + " filled in. Jump to "
            + missingItems.slice(0, 3).map(function (m) { return (byKey[m.key] || {}).label || m.key; }).join(", ") + "."
          : done + " of " + total + " details filled in. The more you add, the fewer questions it has to pass to your team.")),
      h("div.pfx-sum-facts",
        h("div", h("b", done + "/" + total), h("span", "Details filled")),
        h("div" + (required ? ".bad" : ""), h("b", String(required)), h("span", "Required missing")),
        h("div" + (toCheck ? ".warn" : ""), h("b", String(toCheck)), h("span", "To check"))));
    if (platformOnly) target.appendChild(summary);
    if (platformOnly && window.ResizeObserver) {
      var summarySize = new ResizeObserver(function () {
        target.style.setProperty("--profile-summary-height", summary.offsetHeight + "px");
      });
      summarySize.observe(summary);
      cleanups.push(function () { summarySize.disconnect(); });
    }

    // 2. the sections, with a list of them alongside on wide screens
    var nav = h("nav.pfx-nav", { "aria-label": "Sections" });
    var col = h("div.pfx-col");
    function jump(id) {
      var el = document.getElementById(id);
      if (el) { el.scrollIntoView({ behavior: "smooth", block: "start" }); el.focus({ preventScroll: true }); }
    }
    nav.appendChild(h("button.pfx-navi", { type: "button", onclick: function () { jump("pf-sec-website"); } },
      h("span.pfx-navic", icon("globe", 15)), h("span.grow", "Website")));
    col.appendChild(websiteCard());
    groups.forEach(function (g, gi) {
      var st = stats[gi], meta = GROUP_META[g[0]] || GROUP_META.Other;
      if (!st.keys.length) return;
      var all = st.done === st.keys.length;
      nav.appendChild(h("button.pfx-navi", { type: "button", onclick: function () { jump(st.id); } },
        h("span.pfx-navic", icon(meta[0], 15)), h("span.grow", g[0]),
        platformOnly ? (st.missing ? h("span.pfx-navn.bad", { title: st.missing + " required missing" }, "!")
          : all ? h("span.pfx-navn.ok", { title: "All filled in" }, icon("check", 12))
          : h("span.pfx-navn", st.done + "/" + st.keys.length)) : null));
      var grid = h("div.pf-grid");
      var card = h("section.card.pfx-sec", { id: st.id, tabindex: "-1", "aria-labelledby": st.id + "-h" },
        h("header.pfx-head",
          h("span.pfx-ic", icon(meta[0], 18)),
          h("div.grow", h("h2", { id: st.id + "-h" }, g[0]), h("p.muted.small", meta[1])),
          platformOnly ? h("span.pfx-count" + (st.missing ? ".bad" : all ? ".ok" : ""),
            st.missing ? st.missing + " required missing" : all ? "Complete" : st.done + " of " + st.keys.length + " filled") : null),
        grid);
      g[1].forEach(function (key) {
        if (!byKey[key]) return;
        var el;
        if (key === "office_hours") el = hoursField(byKey[key], fields[key], function () {
          if (!Object.keys(edits).length) loadProfile();       // fresh status and review list
        });
        else if (key === "services_offered") el = servicesField(byKey[key], fields[key], schema.services, mark);
        else if (key === "lead_time") el = waitField(byKey[key], fields[key], mark);
        else if (key === "price_book") el = priceBookField(byKey[key], fields[key], fields.services_offered, schema.services, mark, data.region);
        else if (key === "phone" || key === "on_call_phone") el = phoneProfileField(byKey[key], fields[key], mark, data.region);
        else el = profileField(byKey[key], fields[key], mark);
        if (WIDE_FIELDS[key] || byKey[key].kind === "list" || byKey[key].kind === "map") el.classList.add("wide");
        if (know.policy[key] === "mandatory") {
          var lab = el.querySelector("label");
          // a quiet star while it's filled in; said in words only when it's missing
          if (platformOnly && lab) lab.insertBefore(missingKeys[key] ? h("span.pfx-req.missing", "Required")
            : h("span.pfx-req", { title: "Required: your assistant can't go live without it", "aria-label": "required" }, "*"),
            lab.querySelector(".help"));      // beside the name, before the line of help under it
          if (missingKeys[key]) el.classList.add("req-missing");
        }
        grid.appendChild(el);
      });
      col.appendChild(card);
    });
    target.appendChild(h("div.pfx-layout", nav, col));
    target.appendChild(h("div.sticky-save.pfx-save", saveNote, saveBtn));
  }

  // text fields that read better as one line per item (saved joined with "; ", which the assistant can say)
  var MULTILINE_TEXT = { job_duration: "Small repairs: usually the same day\nRe-roof on a 3-bed semi: 3 to 5 days\nFlat garage roof: 1 day" };

  // fields that need the full width (sentences, lists); everything else pairs up on wider screens
  var WIDE_FIELDS = { office_hours: 1, business_name: 1, address: 1, lead_time: 1, job_duration: 1,
    weather_policy: 1, insurance_claims_help: 1, finance: 1, cleanup_policy: 1, permits: 1, services_offered: 1, price_book: 1 };

  /** Office hours: a day-by-day summary with an "Edit hours" popup (the same weekly editor as online booking). */
  function hoursField(def, field, onSaved) {
    var wrap = h("div.field.hours-field"), body = h("div.hours-sum", skWrap(h("div.row", { style: "padding:6px 0;gap:8px" }, sk("80px", 22, "bubble"), sk("140px", 22, "bubble"))));
    var head = fieldHead({ label: def.label }, field, "pf-office_hours");
    wrap.appendChild(head);
    wrap.appendChild(body);
    function draw(v) {
      clear(body);
      var any = DAYS.some(function (_, d) { return (v.weekly[d] || []).length; });
      if (!any && v.office_hours) {      // text we couldn't read as hours: show it and ask to set it properly
        body.appendChild(h("p.small", "“" + v.office_hours + "”"));
        body.appendChild(h("p.small.muted", "We couldn't read these as opening times. Set them with the editor so booking and call forwarding can use them."));
      } else if (!any) {
        body.appendChild(h("p.small.muted", "No opening hours yet. Add them so customers hear when you're open."));
      } else {
        body.appendChild(h("ul.hours-days", DAYS.map(function (name, d) {
          var r = v.weekly[d] || [];
          return h("li" + (r.length ? "" : ".closed"), h("span", name.slice(0, 3)),
            h("b", r.length ? r.map(function (x) { return shortTime(x[0]) + "–" + shortTime(x[1]); }).join(", ") : "Closed"));
        })));
      }
      body.appendChild(h("div.hours-foot",
        h("button.btn.sm", { type: "button", id: "pf-office_hours", onclick: function () { editHoursDialog(v, function (nv) {
          draw(nv);
          var fresh = fieldHead({ label: def.label }, { origin: "owner_edit", pinned: true }, "pf-office_hours");
          head.replaceWith(fresh); head = fresh;
          if (onSaved) onSaved();
        }); } },
          icon("clock", 14), any ? "Edit hours" : "Set office hours"),
        h("span.small.muted", v.bookings_follow ? ["Online booking uses these hours. ", h("a", { href: "#/calendar" }, "Calendar")]
          : ["Online booking has its own hours in ", h("a", { href: "#/calendar" }, "Calendar"), "."])));
    }
    api("GET", "/api/admin/hours").then(draw).catch(function () { clear(body).appendChild(h("p.small.muted", "Couldn't load your hours.")); });
    return wrap;
  }

  function shortTime(t) {   // "09:00" -> "9am", "12:30" -> "12:30pm", "24:00" -> "midnight"
    var m = hmToMin(t), hr = Math.floor(m / 60), mi = m % 60;
    if (m >= 1440) return "midnight";
    return ((hr % 12) || 12) + (mi ? ":" + ("0" + mi).slice(-2) : "") + (hr < 12 ? "am" : "pm");
  }

  function editHoursDialog(v, done) {
    var dlg = document.getElementById("dialog"), box = clear(document.getElementById("dialog-body"));
    var weekly = JSON.parse(JSON.stringify(v.weekly || {})), rows = h("div.hd-week"), err = h("p.small.bad-text", { hidden: true });
    var follow = h("input", { type: "checkbox", checked: v.bookings_follow !== false });
    var saveBtn = h("button.btn.primary", { type: "button" }, "Save hours");
    function draw() {
      clear(rows);
      DAYS.forEach(function (name, d) {
        var key = String(d), ranges = weekly[key] = weekly[key] || [];
        var on = ranges.length > 0, problem = rangesProblem(ranges);
        rows.appendChild(h("div.hd-row" + (problem ? ".err" : ""),
          h("label.switch.hd-day", h("input", { type: "checkbox", role: "switch", checked: on, "aria-label": name + " open", onchange: function (e) {
            weekly[key] = e.target.checked ? [["09:00", "17:00"]] : []; draw();
          } }), h("b", name)),
          h("div.hd-ranges", on ? ranges.map(function (r, i) {
            return h("div.range",
              timeSelect(r[0], 0, 1425, function (val) { r[0] = val; if (hmToMin(r[1]) <= hmToMin(val)) r[1] = minToHm(Math.min(1440, hmToMin(val) + 60)); draw(); }, name + " opens"),
              h("span.range-sep", "to"),
              timeSelect(r[1], hmToMin(r[0]) + 15, 1440, function (val) { r[1] = val; draw(); }, name + " closes"),
              h("button.icon-btn.rm", { type: "button", "aria-label": "Remove these hours", onclick: function () { ranges.splice(i, 1); draw(); } }, icon("x", 15)),
              i === 0 ? h("button.icon-btn", { type: "button", title: "Add a break (e.g. lunch)", "aria-label": "Add more hours on " + name, onclick: function () {
                var last = hmToMin(ranges[ranges.length - 1][1]);
                if (last >= 1425) return;
                ranges.push([minToHm(Math.min(last + 60, 1410)), minToHm(Math.min(last + 240, 1440))]); draw();
              } }, icon("plus", 15)) : null);
          }) : h("span.unavail", "Closed")),
          problem ? h("p.small.bad-text.hd-problem", problem) : null));
      });
      var bad = DAYS.some(function (_, d) { return rangesProblem(weekly[d] || []); });
      saveBtn.disabled = bad;
    }
    var copyBtn = h("button.btn.sm.ghost", { type: "button", onclick: function () {
      var mon = JSON.stringify(weekly["0"] || []);
      ["1", "2", "3", "4"].forEach(function (d) { weekly[d] = JSON.parse(mon); }); draw(); toast("Monday's hours copied to Tuesday–Friday");
    } }, icon("copy", 14), "Copy Monday to weekdays");
    saveBtn.addEventListener("click", function (e) {
      busy(e.currentTarget, api("PUT", "/api/admin/hours", { weekly: weekly, use_for_bookings: follow.checked }).then(function (nv) {
        dlg.close(); toast("Office hours saved"); done(nv); refreshMe().catch(function () {});
      }));
    });
    draw();
    box.appendChild(h("div.hd",
      h("div.spread", h("h2", { id: "dialog-title", style: "margin:0" }, "Office hours"),
        h("button.icon-btn", { type: "button", "aria-label": "Close", onclick: function () { dlg.close(); } }, icon("x", 18))),
      h("p.small.muted", "When your office is open. Your assistant tells customers these hours, and call forwarding uses them for "
        + "\u201coffice hours\u201d rules. Times are in " + (v.timezone || "your timezone").replace("_", " ") + "."),
      h("div.row", copyBtn),
      rows, err,
      h("label.inline.hd-follow", follow, h("span", "Also use these hours for online booking", h("span.help", "Untick to give bookings their own hours in Calendar."))),
      h("div.row.end", h("button.btn.ghost", { type: "button", onclick: function () { dlg.close(); } }, "Cancel"), saveBtn)));
    dlg.classList.add("wide");
    dlg.addEventListener("close", function once() { dlg.classList.remove("wide"); dlg.removeEventListener("close", once); });
    if (!dlg.open) dlg.showModal();
  }

  /** The website we read: shown at the top of the profile; changing it reads the new site. */
  function websiteCard() {
    var owner = !me || me.role === "owner";
    var site = h("input", { id: "pf-website", type: "url", value: (me && me.website) || "", autocomplete: "url", disabled: !owner });
    if (!me) refreshMe().then(function (m) { site.value = (m && m.website) || ""; site.disabled = !!m && m.role !== "owner"; }).catch(function () {});
    var btn = h("button.btn", { type: "button", onclick: function (e) {
      var v = site.value.trim();
      if (!v || v === (me && me.website)) return toast("Enter a different website address", true);
      ask({ title: "Switch to " + v.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "") + "?", tone: "warn", icon: "globe", ok: "Use this website",
        text: "Your assistant reads this website instead. Pages and details found on your old website are replaced.",
        note: "Anything you edited yourself is kept.",
        action: function () { return api("PATCH", "/api/admin/settings", { website: v }); }
      }).then(function (ok) { if (ok) { toast("Reading your new website"); refreshMe().catch(function () {}); go("overview"); } });
    } }, "Use this website");
    return h("section.card.pfx-sec.pfx-site", { id: "pf-sec-website", tabindex: "-1" },
      h("header.pfx-head",
        h("span.pfx-ic", icon("globe", 18)),
        h("div.grow", h("h2", "Website"), h("p.muted.small", owner ? "Where your assistant reads your details from. Changed address or a typo? Enter the right one."
          : "Where your assistant reads your details from. Only the business owner can change it.")),
        h("a.btn.sm", { href: "#/overview" }, icon("refresh", 14), "Read it again")),
      h("div.site-row", h("label.sr-only", { for: "pf-website" }, "Your website"), site, owner ? btn : null));
  }

  function needsCheck(field) {
    return !!field && field.origin !== "owner_edit" && (field.origin === "llm" || (typeof field.confidence === "number" && field.confidence < 0.7));
  }
  /** Where a detail came from, said once and quietly: yours (kept when the website is read again), found on your
   *  website (with the page), or a guess to check. An empty detail says nothing: the field itself invites it. */
  function badges(field) {
    if (!field || field.value == null || field.value === "") return h("div.badges");
    if (needsCheck(field)) return h("div.badges", h("span.pfx-st.check",
      { title: "We weren't sure about this one. Check it, and change it if it's wrong: saving it makes it yours." }, icon("alert", 13), "Please check"));
    if (field.origin === "owner_edit" || field.pinned) return h("div.badges", h("span.pfx-st.yours",
      { title: "You set this. Reading your website again never changes it." }, h("span", { html: LOCK }), "Yours"));
    if (field.origin === "crawl") return h("div.badges", field.source_url
      ? h("a.pfx-st.site", { href: field.source_url, target: "_blank", rel: "noopener", title: "Found on this page of your website. Change it here and it becomes yours." }, icon("globe", 13), "From your website")
      : h("span.pfx-st.site", { title: "Found on your website. Change it here and it becomes yours." }, icon("globe", 13), "From your website"));
    return h("div.badges");
  }

  function fieldHead(def, field, id) {
    return h("div.field-head", h("label", { for: id }, def.label, def.help ? h("span.help", def.help) : null), badges(field));
  }

  var PHONE_COUNTRIES = [
    ["gb", "🇬🇧", "+44", "United Kingdom"], ["us", "🇺🇸", "+1", "United States"],
    ["ca", "🇨🇦", "+1", "Canada"], ["au", "🇦🇺", "+61", "Australia"], ["nz", "🇳🇿", "+64", "New Zealand"],
    ["ie", "🇮🇪", "+353", "Ireland"], ["fr", "🇫🇷", "+33", "France"], ["de", "🇩🇪", "+49", "Germany"],
    ["es", "🇪🇸", "+34", "Spain"], ["it", "🇮🇹", "+39", "Italy"], ["nl", "🇳🇱", "+31", "Netherlands"],
    ["se", "🇸🇪", "+46", "Sweden"], ["no", "🇳🇴", "+47", "Norway"], ["dk", "🇩🇰", "+45", "Denmark"],
    ["ch", "🇨🇭", "+41", "Switzerland"], ["za", "🇿🇦", "+27", "South Africa"], ["ng", "🇳🇬", "+234", "Nigeria"],
    ["ke", "🇰🇪", "+254", "Kenya"], ["in", "🇮🇳", "+91", "India"], ["pk", "🇵🇰", "+92", "Pakistan"],
    ["bd", "🇧🇩", "+880", "Bangladesh"], ["sg", "🇸🇬", "+65", "Singapore"], ["my", "🇲🇾", "+60", "Malaysia"],
    ["ae", "🇦🇪", "+971", "United Arab Emirates"], ["sa", "🇸🇦", "+966", "Saudi Arabia"]
  ];
  function phoneProfileField(def, field, mark, region) {
    var id = "pf-" + def.key, raw = field && field.value ? String(field.value) : "";
    var country = PHONE_COUNTRIES.filter(function (c) { return c[0] === (region === "us" ? "us" : "gb"); })[0] || PHONE_COUNTRIES[0];
    var digits = raw.replace(/\D/g, "");
    PHONE_COUNTRIES.some(function (c) {
      var code = c[2].replace("+", "");
      if (raw.indexOf(c[2]) === 0 || (digits.indexOf(code) === 0 && digits.length > 10)) {
        country = c; digits = digits.slice(code.length); return true;
      }
      return false;
    });
    if (digits.charAt(0) === "0") digits = digits.slice(1);
    var select = h("select", { "aria-label": def.label + " country" }, PHONE_COUNTRIES.map(function (c) {
      return h("option", { value: c[0], selected: c[0] === country[0] }, c[1] + " " + c[2] + " · " + c[3]);
    }));
    var input = h("input", { id: id, type: "tel", inputmode: "tel", autocomplete: "tel", value: digits, placeholder: "Phone number" });
    var wrap = h("div.field"), error = h("span.field-error", { role: "alert", hidden: true });
    function normalized() {
      var c = PHONE_COUNTRIES.filter(function (x) { return x[0] === select.value; })[0] || country;
      var d = input.value.replace(/\D/g, "").replace(/^0+/, "");
      return c[2] + d;
    }
    function check() {
      var d = input.value.replace(/\D/g, "");
      var invalid = d.length > 0 && (d.length < 6 || d.length > 14);
      input.setAttribute("aria-invalid", invalid ? "true" : "false");
      error.hidden = !invalid; error.textContent = invalid ? "Enter a valid phone number." : "";
      if (!invalid) wrap.classList.remove("req-missing");
      mark(def.key, d ? normalized() : null, wrap);
    }
    select.addEventListener("change", check); input.addEventListener("input", check);
    wrap.appendChild(fieldHead(def, field, id));
    wrap.appendChild(h("div.phone-field", select, input)); wrap.appendChild(error);
    return wrap;
  }

  function profileField(def, field, mark) {
    var id = "pf-" + def.key, value = field ? field.value : null, input;
    var wrap = h("div.field"), error = null;
    if (def.kind === "bool") {
      input = h("select", { id: id }, h("option", { value: "" }, "Choose\u2026"), h("option", { value: "yes" }, "Yes"), h("option", { value: "no" }, "No"));
      input.value = value === true ? "yes" : value === false ? "no" : "";
      input.addEventListener("change", function () { mark(def.key, input.value || null, wrap); });
    } else if (MULTILINE_TEXT[def.key]) {
      input = h("textarea", { id: id, rows: 3, placeholder: MULTILINE_TEXT[def.key] });
      input.value = String(value || "").split(/\s*;\s*/).join("\n");
      input.addEventListener("input", function () {
        mark(def.key, input.value.split("\n").map(function (l) { return l.trim(); }).filter(Boolean).join("; "), wrap);
      });
    } else if (def.kind === "list") {
      input = h("textarea", { id: id, rows: 3, placeholder: "One per line" });
      input.value = Array.isArray(value) ? value.join("\n") : (value || "");
      input.addEventListener("input", function () { mark(def.key, input.value.split("\n"), wrap); });
    } else if (def.kind === "map") {
      input = h("textarea", { id: id, rows: 3, placeholder: "key: value, one per line" });
      input.value = Object.keys(value || {}).map(function (k) { return k + ": " + value[k]; }).join("\n");
      input.addEventListener("input", function () {
        var obj = {};
        input.value.split("\n").forEach(function (line) { var i = line.indexOf(":"); if (i > 0) obj[line.slice(0, i).trim()] = line.slice(i + 1).trim(); });
        mark(def.key, obj, wrap);
      });
    } else {
      var type = /phone/.test(def.key) ? "tel" : /url/.test(def.key) ? "url" : def.key === "years_in_business" ? "number" : "text";
      input = h("input", { id: id, type: type, min: type === "number" ? 0 : null, max: type === "number" ? 200 : null,
        inputmode: type === "number" ? "numeric" : null,
        placeholder: /^e\.g\./.test(def.help || "") ? def.help : FIELD_HINT[def.key] || "Add this detail" });
      // an example is shown once, in the empty field, not also as a line above it
      if (/^e\.g\./.test(def.help || "")) def = { key: def.key, label: def.label, kind: def.kind };
      input.value = value == null ? "" : String(value);
      input.addEventListener("input", function () {
        var value = input.value.trim(), invalid = value && ((def.key === "email" && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value)));
        input.setAttribute("aria-invalid", invalid ? "true" : "false");
        if (def.key === "email") {
          if (!error) { error = h("span.field-error", { role: "alert" }); wrap.appendChild(error); }
          error.hidden = !invalid; error.textContent = invalid ? "Enter a valid email address." : "";
        }
        mark(def.key, input.value, wrap);
        if (!invalid) wrap.classList.remove("req-missing");
      });
    }
    wrap.appendChild(fieldHead(def, field, id));
    wrap.appendChild(input);
    return wrap;
  }

  function servicesField(def, field, services, mark) {
    var known = {}; services.forEach(function (s) { known[s.key] = s; });
    var value = ((field && field.value) || []).slice();
    var chosen = {}, own = [];
    value.forEach(function (k) { if (known[k]) chosen[k] = true; else own.push(k); });
    var wrap = h("fieldset.field", { style: "border:0;padding:0;margin:0 0 14px" });
    function save() { mark(def.key, Object.keys(chosen).filter(function (k) { return chosen[k]; }).concat(own), wrap); }
    wrap.appendChild(h("legend", { style: "width:100%" }, fieldHead(def, field, uid())));
    ["roofing", "guttering"].forEach(function (cat) {
      wrap.appendChild(h("h3", { style: "margin-top:10px" }, humanise(cat)));
      wrap.appendChild(h("div.checks", services.filter(function (s) { return s.category === cat; }).map(function (s) {
        return h("label", h("input", { type: "checkbox", checked: !!chosen[s.key], onchange: function (e) {
          chosen[s.key] = e.target.checked; save();
        } }), s.label);
      })));
    });
    // the owner's own services: anything not in the list above
    var chips = h("div.own-chips"), inp = h("input", { type: "text", maxlength: 60, placeholder: "e.g. Solar panel cleaning", "aria-label": "Add a service" });
    function drawChips() {
      clear(chips);
      if (!own.length) chips.appendChild(h("span.small.muted", "Nothing added yet."));
      own.forEach(function (name, i) {
        chips.appendChild(h("span.own-chip", name, h("button", { type: "button", "aria-label": "Remove " + name, title: "Remove", onclick: function () {
          own.splice(i, 1); drawChips(); save();
        } }, icon("x", 12))));
      });
    }
    function add() {
      var name = inp.value.trim().replace(/\s+/g, " ");
      if (!name) return inp.focus();
      var match = services.filter(function (s) { return s.label.toLowerCase() === name.toLowerCase(); })[0];
      if (match) { chosen[match.key] = true; toast(match.label + " is in the list above: ticked it"); redrawTicks(); }
      else if (own.some(function (o) { return o.toLowerCase() === name.toLowerCase(); })) { toast("Already added"); }
      else own.push(name.charAt(0).toUpperCase() + name.slice(1));
      inp.value = ""; drawChips(); save(); inp.focus();
    }
    function redrawTicks() {
      var cbs = wrap.querySelectorAll(".checks label");
      cbs.forEach(function (lab) {
        var s = services.filter(function (x) { return x.label === lab.textContent; })[0];
        if (s) lab.querySelector("input").checked = !!chosen[s.key];
      });
    }
    inp.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); add(); } });
    drawChips();
    wrap.appendChild(h("h3", { style: "margin-top:14px" }, "Your other services"));
    wrap.appendChild(h("p.small.muted", { style: "margin:0 0 8px" }, "Anything else you do. Your assistant will say you offer it, and you can add a price range for it below."));
    wrap.appendChild(chips);
    wrap.appendChild(h("div.own-add", inp, h("button.btn", { type: "button", onclick: add }, icon("plus", 14), "Add service")));
    return wrap;
  }

  /** Prices: the price book. One line per job, grouped by service, each with a min / max, what it's priced per
   *  and (optionally) the property it assumes and a note. The assistant matches a caller's question to the line
   *  by meaning and says it as written (app/pricing.py); questions with no line show at the top to add in a click. */
  var PB_UNITS = [["job", "per job"], ["m2", "per m²"], ["sqft", "per sq ft"], ["metre", "per metre"], ["foot", "per foot"],
    ["hour", "per hour"], ["day", "per day"], ["item", "each"]];
  var GAPS_ADDED = [];
  function priceBookField(def, field, offered, services, mark, region) {
    var us = (region || (me && me.region)) === "us", cur = us ? "$" : "£";
    var lines = ((field && field.value) || []).map(function (l) { return Object.assign({}, l); });
    var keys = (offered && offered.value) || [];
    var groups = services.filter(function (s) { return keys.indexOf(s.key) >= 0 || lines.some(function (l) { return l.service === s.key; }); })
      .map(function (s) { return { key: s.key, label: s.label }; });
    keys.forEach(function (k) { if (!services.some(function (s) { return s.key === k; })) groups.push({ key: k, label: k }); });
    lines.forEach(function (l) {   // a line for a service no longer listed keeps its own group
      if (l.service && !groups.some(function (g) { return g.key === l.service; })) {
        var known = services.filter(function (s) { return s.key === l.service; })[0];
        groups.push({ key: l.service, label: known ? known.label : l.service });
      }
    });
    groups.push({ key: "", label: "Other jobs" });
    var wrap = h("div.field.pb"), id = uid(), body = h("div.pb-groups"), gapsBox = h("div.pb-gaps");
    var save = function () {
      mark(def.key, lines.filter(function (l) { return (l.job || "").trim() || l.min || l.max; }).map(function (l) {
        return { id: l.id, service: l.service || "", job: (l.job || "").trim(), min: l.min === "" ? null : l.min, max: l.max === "" ? null : l.max,
          unit: l.unit || "job", property: l.property || "", note: l.note || "" };
      }), wrap);
    };
    function row(l) {
      var num = function (k, label) {
        return h("div.cur-input", h("span.cur", cur), h("input", { type: "text", inputmode: "decimal", value: l[k] == null ? "" : String(l[k]),
          placeholder: label, "aria-label": label, oninput: function (e) { e.target.value = e.target.value.replace(/[^\d.,]/g, ""); l[k] = e.target.value.replace(/,/g, ""); save(); } }));
      };
      var unit = h("select", { "aria-label": "Priced", onchange: function (e) { l.unit = e.target.value; save(); } },
        PB_UNITS.map(function (u) { return h("option", { value: u[0] }, u[1]); }));
      unit.value = l.unit || "job";
      var txt = function (k, ph, label) {
        return h("input", { type: "text", value: l[k] || "", placeholder: ph, "aria-label": label, oninput: function (e) { l[k] = e.target.value; save(); } });
      };
      return h("div.pb-row",
        h("div.pb-main", txt("job", "What the job is, e.g. " + (l.service === "gutter_cleaning" ? "Gutter cleaning" : "Replace slipped tiles"), "What the job is"),
          num("min", "Min"), h("span.pr-to", "to"), num("max", "Max"), unit,
          h("button.btn.sm.ghost.wt-del", { type: "button", "aria-label": "Remove", title: "Remove", onclick: function () {
            lines.splice(lines.indexOf(l), 1); draw(); save(); } }, icon("x", 14))),
        h("div.pb-extra", txt("property", us ? "For (optional), e.g. ranch" : "For (optional), e.g. semi", "Property it's for"),
          txt("note", "Note (optional), e.g. including scaffolding", "Note")));
    }
    function draw() {
      body.innerHTML = "";
      groups.forEach(function (g) {
        var mine = lines.filter(function (l) { return (l.service || "") === g.key; });
        if (!g.key && !mine.length && !body.childNodes.length) return;
        var sec = h("div.pb-group", h("div.pb-ghead", h("b", g.label), mine.length ? null : h("span.small.muted", "No prices yet")));
        mine.forEach(function (l) { sec.appendChild(row(l)); });
        sec.appendChild(h("button.btn.sm.ghost.pb-add", { type: "button", onclick: function () {
          lines.push({ service: g.key, job: g.key && !mine.length ? g.label : "", min: "", max: "", unit: "job", property: "", note: "" });
          draw(); var r = body.querySelectorAll(".pb-row"); if (r.length) r[r.length - 1].querySelector("input").focus();
        } }, icon("plus", 14), " Add a price"));
        body.appendChild(sec);
      });
    }
    function drawGaps(gaps) {
      gapsBox.innerHTML = "";
      gaps = gaps.filter(function (g) { return GAPS_ADDED.indexOf(g._id) < 0; });
      if (!gaps.length) return;
      gapsBox.appendChild(h("div.pb-gaps-head", icon("alert", 16), h("span", h("b", "Callers asked for prices you haven't added"),
        h("span.small.muted", " The assistant offered a quote instead. Add a price and it'll answer next time."))));
      gaps.forEach(function (g) {
        gapsBox.appendChild(h("div.pb-gap", h("span.pb-q", "“" + g.question + "”"), h("span.small.muted", g.count > 1 ? "asked " + g.count + " times" : "asked once"),
          h("span.grow"),
          h("button.btn.sm", { type: "button", onclick: function () {
            var svc = g.service && groups.some(function (x) { return x.key === g.service; }) ? g.service : "";
            lines.push({ service: svc, job: g.job, min: "", max: "", unit: "job", property: "", note: "" });
            GAPS_ADDED.push(g._id); draw(); drawGaps(gaps); save();
            var r = body.querySelectorAll(".pb-row"); if (r.length) r[r.length - 1].querySelectorAll("input")[1].focus();
          } }, icon("plus", 14), " Add a price"),
          h("button.btn.sm.ghost", { type: "button", title: "You don't give a price for this on the phone", onclick: function (e) {
            busy(e.currentTarget, api("POST", "/api/admin/price-gaps/resolve", { ids: [g._id] }).then(function () {
              gaps = gaps.filter(function (x) { return x._id !== g._id; }); drawGaps(gaps); }));
          } }, "Not needed")));
      });
    }
    wrap.appendChild(fieldHead({ label: def.label, help: "A guide price for each job, the way you'd say it on the phone. The assistant finds the right one "
      + "however the caller asks (\"repoint my chimney\" finds \"Chimney repointing\"), says it exactly as you wrote it and adds that the final "
      + "price is confirmed once the team has seen the property. It never gives a price for a job that isn't here." }, field, id));
    wrap.appendChild(gapsBox);
    wrap.appendChild(body);
    wrap.appendChild(h("p.help", "If a caller names a price well outside your range, the assistant gets the team to call them straight away."));
    draw();
    api("GET", "/api/admin/price-gaps").then(function (r) { drawGaps(r.gaps || []); }).catch(function () {});
    return wrap;
  }

  /** Wait before a job starts: one row per kind of job, from / to and a unit, saved as a sentence the assistant can say
   *  ("within a week for repairs and 3 to 5 weeks for new roofs"). */
  var WAIT_UNITS = ["hours", "days", "weeks", "months"];
  function waitField(def, field, mark) {
    var wrap = h("div.field"), rows = h("div.wt-rows"), id = uid();
    var items = parseWaits(field && field.value);
    if (!items.length) items = [{ job: "", min: "", max: "", unit: "days" }];
    function save() {
      var parts = items.map(waitText).filter(Boolean);
      mark(def.key, parts.length > 1 ? parts.slice(0, -1).join(", ") + " and " + parts[parts.length - 1] : parts[0] || "", wrap);
    }
    function draw() {
      rows.innerHTML = "";
      rows.appendChild(h("div.wt-head", h("span", "Kind of job"), h("span", "From"), h("span"), h("span", "To"), h("span", "Unit"), h("span")));
      items.forEach(function (it, i) {
        var num = function (k, label) {
          return h("input", { type: "text", inputmode: "decimal", value: it[k], placeholder: "–", "aria-label": label,
            oninput: function (e) { e.target.value = e.target.value.replace(/[^\d.]/g, ""); it[k] = e.target.value; save(); } });
        };
        var unit = h("select", { "aria-label": "Unit", onchange: function (e) { it.unit = e.target.value; save(); } },
          WAIT_UNITS.map(function (u) { return h("option", { value: u }, u.charAt(0).toUpperCase() + u.slice(1)); }));
        unit.value = it.unit;
        rows.appendChild(h("div.wt-row",
          h("input", { type: "text", id: i ? null : id, value: it.job, placeholder: i ? "e.g. New roofs" : "e.g. Repairs", "aria-label": "Kind of job",
            oninput: function (e) { it.job = e.target.value; save(); } }),
          num("min", "From"), h("span.pr-to", "to"), num("max", "To"), unit,
          h("button.btn.sm.ghost.wt-del", { type: "button", "aria-label": "Remove", title: "Remove", disabled: items.length < 2,
            onclick: function () { items.splice(i, 1); draw(); save(); } }, icon("x", 14))));
      });
      rows.appendChild(h("button.btn.sm", { type: "button", onclick: function () {
        items.push({ job: "", min: "", max: "", unit: "weeks" }); draw();
      } }, icon("plus", 14), " Add another kind of job"));
    }
    wrap.appendChild(fieldHead({ label: def.label, help: "A rough range for each kind of job. Fill in only \"To\" to say \"within\", e.g. within 2 days." }, field, id));
    wrap.appendChild(rows);
    draw();
    return wrap;
  }

  function waitText(it) {
    var a = parseFloat(it.min), b = parseFloat(it.max), u = it.unit || "days";
    var one = function (n) { return n === 1 ? (u === "hours" ? "an " : "a ") + u.slice(0, -1) : n + " " + u; };
    var t = a && b && a !== b ? a + " to " + b + " " + u : b && !a ? "within " + one(b) : a || b ? one(a || b) : "";
    var job = (it.job || "").trim().replace(/\.$/, "");
    return t && job ? t + " for " + job.charAt(0).toLowerCase() + job.slice(1) : t;
  }

  // "Repairs within a week, new roofs usually 3 to 5 weeks" -> rows
  function parseWaits(text) {
    var out = [];
    String(text || "").replace(/\b(an?|one)\s+(hour|day|week|month)/gi, "1 $2").split(/\s*(?:;|,|\band\b(?=[^,;]*\d))\s*/i).forEach(function (seg) {
      var m = seg.match(/(\d+(?:\.\d+)?)\s*(?:to|-|–)?\s*(\d+(?:\.\d+)?)?\s*(hour|day|week|month)s?/i);
      if (!m) return;
      var within = /\b(within|up to|under|less than)\b/i.test(seg);
      var job = seg.replace(m[0], "").replace(/\b(within|up to|under|less than|usually|typically|about|around|roughly|takes?|is|are|for)\b/gi, "")
        .replace(/[:.]/g, "").replace(/\s+/g, " ").trim();
      out.push({ job: job ? job.charAt(0).toUpperCase() + job.slice(1) : "", min: within && !m[2] ? "" : m[1], max: m[2] || (within ? m[1] : ""),
        unit: m[3].toLowerCase() + "s" });
    });
    return out;
  }


  function show(v) {
    if (v == null || v === "") return "(blank)";
    if (Array.isArray(v)) return v.join(", ");
    if (typeof v === "boolean") return v ? "Yes" : "No";
    if (typeof v === "object") return Object.keys(v).map(function (k) { return k + ": " + v[k]; }).join("; ");
    return String(v);
  }

  /** "Check what we read on your website": each item shows what we read, the sentence it came from (with the
   *  value highlighted) and a link that opens the page at that exact spot. No sentence, no link. */
  function reviewList(items, byKey) {
    var card = h("section.card.review",
      h("h2", { style: "margin:0" }, "Check what we read on your website (" + items.length + ")"),
      h("p.small.muted", { style: "margin:4px 0 6px" }, "Your assistant uses these to answer customers, so a quick check keeps every answer accurate."));
    function spot(url, quote) {     // a link that scrolls to and highlights the sentence (text fragment)
      var words = quote.replace(/…/g, "").trim().split(/\s+/);
      var enc = function (t) { return encodeURIComponent(t).replace(/-/g, "%2D").replace(/,/g, "%2C"); };
      var frag = words.length > 10 ? enc(words.slice(0, 5).join(" ")) + "," + enc(words.slice(-4).join(" ")) : enc(words.join(" "));
      return url.split("#")[0] + "#:~:text=" + frag;
    }
    function quoteEl(r) {
      var q = r.quote, m = r.match || (typeof r.crawled_value === "string" ? r.crawled_value : "");
      var body = h("span");
      var i = m ? q.toLowerCase().indexOf(m.toLowerCase()) : -1;
      if (i >= 0) { body.appendChild(document.createTextNode("“" + q.slice(0, i))); body.appendChild(h("mark", q.slice(i, i + m.length))); body.appendChild(document.createTextNode(q.slice(i + m.length) + "”")); }
      else body.textContent = "“" + q + "”";
      var page = r.source_url.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
      return h("blockquote.rv-quote", body,
        h("cite", h("span", page), h("a", { href: spot(r.source_url, q), target: "_blank", rel: "noopener" }, "Show me on the page ", icon("arrow", 13))));
    }
    items.forEach(function (r) {
      var label = (byKey[r.key] || {}).label || humanise(r.key);
      var resolve = function (keep, msg) {
        return function (e) {
          busy(e.currentTarget, api("POST", "/api/admin/profile/review/" + encodeURIComponent(r.key), { keep: keep })
            .then(function (res) { toast(msg); renderProfile(res); refreshMe(); }));
        };
      };
      var edit = function () {
        var input = document.getElementById("pf-" + r.key);
        if (input) { input.scrollIntoView({ behavior: "smooth", block: "center" }); setTimeout(function () { input.focus({ preventScroll: true }); }, 350); }
      };
      var conflict = r.kind === "conflict";
      var text = conflict
        ? ["Your website says ", h("b", show(r.crawled_value)), ", but your profile says ", h("b", show(r.current_value)), ". Which should your assistant use?"]
        : ["We read ", h("b", show(r.crawled_value != null ? r.crawled_value : r.current_value)), " on your website. Is that right?"];
      card.appendChild(h("div.rv-item",
        h("div.rv-top", h("b", label), h("span.rv-tag" + (conflict ? ".warn" : ""), conflict ? "Changed on your website" : "From your website")),
        h("p.rv-text", text),
        r.quote && r.source_url ? quoteEl(r) : null,
        h("div.row", conflict
          ? [h("button.btn.sm.primary", { type: "button", onclick: resolve("crawled", "Updated to match your website") }, "Use the website's"),
             h("button.btn.sm", { type: "button", onclick: resolve("current", "Kept yours") }, "Keep mine")]
          : [h("button.btn.sm.primary", { type: "button", onclick: resolve("crawled", "Confirmed") }, "Yes, that's right"),
             h("button.btn.sm", { type: "button", onclick: edit }, "No, change it")])));
    });
    return card;
  }

  // ---------- Questions & answers: the Answer Bank and Caller questions, as two tabs of one screen ----------
  var QA_TABS = [["bank", "Answer Bank", "#/answers"], ["questions", "Caller questions", "#/answers/questions"]];
  function viewAnswers(args) {
    var tab = (args || [])[0] === "questions" ? QA_TABS[1] : QA_TABS[0];
    main.appendChild(h("div.asst-head",
      h("h1", "Questions & answers"),
      h("p.muted", "What your assistant answers when customers ask, and what it asks when it takes their details.")));
    main.appendChild(h("div.ftabs.asst-tabs", { role: "tablist", "aria-label": "Questions & answers" }, QA_TABS.map(function (t) {
      return h("button", { type: "button", role: "tab", "aria-selected": String(t === tab), onclick: function () {
        if (t === tab) return;
        if (window.onbeforeunload && window.onbeforeunload() !== undefined) {
          return ask({ title: "Discard your changes?", text: "You have unsaved changes on this tab. If you leave now, they're lost.",
            tone: "warn", icon: "undo", ok: "Discard changes", cancel: "Keep editing" })
            .then(function (ok) { if (ok) { window.onbeforeunload = null; location.hash = t[2]; } });
        }
        location.hash = t[2];
      } }, t[1]);
    })));
    main.classList.add("asst-page");
    cleanups.push(function () { main.classList.remove("asst-page"); });
    inTab = true;
    try { (tab[0] === "questions" ? viewQuestions : viewAnswerBank)(); } finally { inTab = false; }
  }

  // ---------- Answer Bank ----------
  var answerTab = "all";      // all | review (waiting for approval) | live | hidden
  function viewAnswerBank() {
    var list = h("div.qa-list"), tabs = h("div.qa-tabs"), stats = h("div"), addBox = h("div");
    var all = [], query = "";
    var approveAll = h("button.btn", { type: "button", hidden: true, onclick: function (e) {
      busy(e.currentTarget, api("POST", "/api/admin/answers/approve-pack").then(function (r) {
        toast(r.approved + " answers approved"); load(); refreshMe();
      }));
    } }, icon("check", 15), "Approve all starter answers");
    var addBtn = h("button.btn.primary", { type: "button", onclick: function () {
      clear(addBox).appendChild(answerForm(null, function () { clear(addBox); load(); }, function () { clear(addBox); }));
    } }, icon("plus", 15), "Add an answer");
    var search = searchBox("Search questions and answers", function (q) { query = q; draw(); });
    main.appendChild(h("div",
      h("div.qa-top",
        h("p.muted", "Approved answers are used word for word, instantly, in chat and on calls. Answers that only repeat facts from your profile, like your office hours, are approved for you; the rest wait for your OK."),
        h("div.row", approveAll, addBtn)),
      publishBanner(function () { route(); }),
      stats, addBox, h("div.qa-bar", tabs, search), list));

    skFill(list, skAnswers());

    function kind(a) { return a.status === "suggested" ? "review" : a.status === "hidden" ? "hidden" : "live"; }
    function draw() {
      var by = { review: [], live: [], hidden: [] };
      all.forEach(function (a) { by[kind(a)].push(a); });
      by.all = by.review.concat(by.live, by.hidden);
      var uses = all.reduce(function (n, a) { return n + (a.hits || 0); }, 0);
      approveAll.hidden = !by.review.some(function (a) { return a.source === "pack"; });
      clear(stats).appendChild(kpiRow([
        ["Live answers", by.live.length, "check", "Used word for word"],
        ["Waiting for you", by.review.length, "clock", by.review.length ? "Not used until you approve" : "Nothing to review"],
        ["Times used", uses, "chat", "In chat and on calls"],
        ["Hidden", by.hidden.length, "eyeOff", "Kept, but never said"]]));
      clear(tabs).appendChild(filterTabs([["all", "All", by.all.length], ["review", "Needs approval", by.review.length],
        ["live", "Live", by.live.length], ["hidden", "Hidden", by.hidden.length]], answerTab, function (k) { answerTab = k; draw(); }));
      var rows = by[answerTab].filter(function (a) {
        return !query || (a.questions.join(" ") + " " + a.answer).toLowerCase().indexOf(query) >= 0;
      });
      clear(list);
      if (!rows.length) {
        list.appendChild(h("section.card", query ? emptyState("search", "Nothing matches “" + query + "”", "Try other words, or look in another tab.")
          : answerTab === "review" ? emptyState("check", "You're all caught up", "No answers are waiting for your approval.")
          : answerTab === "hidden" ? emptyState("eyeOff", "Nothing hidden", "An answer you hide is kept here, and your assistant stops using it.")
          : emptyState("chat", "No answers yet", "Add the questions customers ask most, with the answer you'd give yourself.")));
        return;
      }
      rows.forEach(function (a) { list.appendChild(answerCard(a, load)); });
    }
    function load() {
      api("GET", "/api/admin/answers").then(function (res) { all = res.answers || []; draw(); }).catch(fail);
    }
    load();
  }

  function setStatus(a, status, reload) {
    return function (e) {
      busy(e.currentTarget, api("PATCH", "/api/admin/answers/" + a._id, { status: status }).then(function () {
        toast(status === "approved" ? "Approved" : status === "hidden" ? "Hidden" : "Moved"); reload(); refreshMe();
      }));
    };
  }

  function answerCard(a, reload) {
    var state = a.status === "suggested" ? "review" : a.status === "hidden" ? "off" : "live";
    var card = h("article.card.qa-card." + state);
    var src = { pack: "Starter answer", llm: "Written by AI", owner: "Written by you" }[a.source] || a.source;
    function viewMode() {
      clear(card);
      var pill = state === "review" ? h("span.path-pill.warn", "Needs approval")
        : state === "off" ? h("span.path-pill.info", "Hidden")
        : h("span.path-pill.ok", a.approved_by === "profile" ? { title: "It only repeats facts you set in your profile" } : null,
            a.approved_by === "profile" ? "Live · from your profile" : "Live");
      var alts = a.questions.slice(1), altBox = null;
      if (alts.length) {
        altBox = h("div.qa-alts", h("span.qa-alts-l", "Also asked as"));
        var more = alts.length > 3 ? h("button.qa-chip.more", { type: "button", onclick: function () { drawAlts(true); } }, "+" + (alts.length - 2) + " more") : null;
        var drawAlts = function (open) {
          while (altBox.childNodes.length > 1) altBox.removeChild(altBox.lastChild);
          (open || !more ? alts : alts.slice(0, 2)).forEach(function (q) { altBox.appendChild(h("span.qa-chip", q)); });
          if (more && !open) altBox.appendChild(more);
        };
        drawAlts(false);
      }
      card.appendChild(h("div.qa-headrow",
        h("span.qa-mark", { "aria-hidden": "true" }, icon("help", 16)),
        h("div.qa-qwrap", h("h3.qa-q", a.questions[0]), altBox),
        pill));
      card.appendChild(h("div.qa-ans", h("span.qa-ans-l", "Your assistant says"), h("p.qa-a", a.answer)));
      if ((a.source_ids || []).length && a.source !== "owner") card.appendChild(factsLine(a, reload));
      card.appendChild(h("div.qa-foot",
        (me && me.conversation_diagnostics) ? h("div.qa-meta", h("span", src), a.intent ? h("span", humanise(a.intent)) : null,
          h("span" + (a.hits ? ".used" : ""), a.hits ? "Used " + a.hits + (a.hits === 1 ? " time" : " times") : "Not used yet")) : h("span.grow"),
        h("div.row",
          a.status !== "approved" ? h("button.btn.sm.primary", { type: "button", onclick: setStatus(a, "approved", reload) },
            icon("check", 14), state === "off" ? "Use again" : "Approve") : null,
          h("button.btn.sm", { type: "button", onclick: function () { clear(card).appendChild(answerForm(a, reload, viewMode)); } }, icon("edit", 14), "Edit"),
          a.status !== "hidden" ? h("button.btn.sm", { type: "button", onclick: setStatus(a, "hidden", reload) }, icon("eyeOff", 14), "Hide") : null,
          h("button.icon-btn.rm", { type: "button", "aria-label": "Delete this answer", title: "Delete", onclick: function () {
            ask({ title: "Delete this answer?", tone: "danger", ok: "Delete",
              text: "Your assistant stops using it straight away, and it won't come back when your answers are refreshed from your profile or website.",
              preview: { title: (a.questions || [])[0] || "", body: a.answer },
              action: function () { return api("DELETE", "/api/admin/answers/" + a._id); }
            }).then(function (ok) { if (ok) { toast("Answer deleted"); reload(); refreshMe(); } });
          } }, icon("trash", 16)))));
    }
    viewMode();
    return card;
  }

  /** Which profile facts a starter answer repeats, with a way to change them (it updates itself). */
  function factsLine(a, reload) {
    var names = a.source_ids.map(function (k) { return k === "office_hours" ? "Office hours" : humanise(k); });
    var edit = a.source_ids.indexOf("office_hours") >= 0
      ? h("button.btn.sm.ghost", { type: "button", onclick: function (e) {
          busy(e.currentTarget, api("GET", "/api/admin/hours").then(function (v) {
            editHoursDialog(v, function () { toast("Hours saved. The answer is updated and approved."); reload(); refreshMe(); });
          }));
        } }, icon("clock", 14), "Edit hours")
      : h("a.btn.sm.ghost", { href: "#/profile", onclick: function () {
          var key = a.source_ids[0];
          setTimeout(function () { var el = document.getElementById("pf-" + key); if (el) { el.scrollIntoView({ block: "center" }); el.focus(); } }, 600);
        } }, icon("edit", 14), "Edit in profile");
    return h("div.qa-facts", h("span.small.muted", "Uses your " + names.join(", ").toLowerCase() + ". Change it there and this answer updates itself."), edit);
  }

  function answerForm(a, reload, cancel) {
    var aId = uid(), questionInputs = [];
    var ans = h("textarea", { id: aId, rows: 3 });
    var questionList = h("div.qa-question-list");
    function addQuestion(value, focus) {
      var qId = uid(), input = h("input", { id: qId, type: "text", placeholder: "e.g. Do you do free quotes?", value: value || "" });
      var row = h("div.qa-question-row", input, h("button.icon-btn.rm", { type: "button", "aria-label": "Remove question", title: "Remove question",
        onclick: function () { if (questionInputs.length > 1) { row.remove(); questionInputs = questionInputs.filter(function (x) { return x !== input; }); } } }, icon("x", 14)));
      questionInputs.push(input); questionList.appendChild(row);
      if (focus) setTimeout(function () { input.focus(); });
    }
    (a && a.questions && a.questions.length ? a.questions : [""]).forEach(function (q) { addQuestion(q, false); });
    var addQuestionBtn = h("button.btn.sm.ghost", { type: "button", onclick: function () { addQuestion("", true); } }, "+ Add another question");
    ans.value = a ? a.answer : "";
    var save = h("button.btn.primary", { type: "submit" }, a ? "Save" : "Add and approve");
    var form = h("form.card.stack", { onsubmit: function (e) {
      e.preventDefault();
      var body = { questions: questionInputs.map(function (input) { return input.value.trim(); }).filter(Boolean), answer: ans.value };
      if (!body.questions.length) return toast("Add at least one customer question", true);
      var req = a ? api("PATCH", "/api/admin/answers/" + a._id, body) : api("POST", "/api/admin/answers", body);
      busy(save, req.then(function () { toast("Saved"); reload(); refreshMe(); }));
    } },
      h("div.field", h("label", null, "Questions", h("span.help", "Add each way a customer might ask this. They can share the same answer.")), questionList, addQuestionBtn),
      h("div.field", h("label", { for: aId }, "Answer", h("span.help", "Keep it short: one or two sentences work best on the phone.")), ans),
      h("div.row.end", h("button.btn", { type: "button", onclick: cancel }, "Cancel"), save));
    setTimeout(function () { (a ? ans : questionInputs[0]).focus(); });
    return form;
  }

  // ---------- Inbox building blocks (leads, calls, conversations) ----------
  function initials(name) {
    var p = String(name || "").trim().split(/\s+/).filter(Boolean);
    return p.length ? (p[0][0] + (p.length > 1 ? p[p.length - 1][0] : "")).toUpperCase() : "";
  }
  /** A detail the customer actually gave: "" for the placeholders the assistant saves ("not given", "not sure"). */
  function given(v) {
    v = String(v == null ? "" : v).trim();
    return /^(not (given|sure|provided)|unknown|none|n\/?a|-+|—)$/i.test(v) ? "" : v;
  }
  var AV_HUES = [214, 262, 330, 12, 32, 152, 178, 196];
  /** A profile badge like the account one: their initials on a colour of their own (the same name, the same
   * colour), or a profile icon when we don't have a name (an unknown caller, an unnamed lead). cls: "lg" */
  function avatarEl(name, cls) {
    name = given(name);
    var txt = initials(name), hash = 0;
    for (var i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) >>> 0;
    return h("span.av" + (cls ? "." + cls : "") + (txt ? "" : ".anon"),
      { "aria-hidden": "true", style: txt ? "--av: hsl(" + AV_HUES[hash % AV_HUES.length] + " 62% 52%)" : null },
      txt || icon("person", cls === "lg" ? 22 : 17));
  }
  var CHANNEL = { chat: ["Chat", "chat"], voice: ["Voice", "wave"], web_call: ["Website call", "phone"], phone: ["Phone call", "phone"], phone_bridge: ["Call back", "phone"] };
  function channelEl(ch) {
    var c = CHANNEL[ch] || [humanise(ch || "chat"), "chat"];
    return h("span.chan", icon(c[1], 13), c[0]);
  }
  function searchBox(placeholder, oninput) {
    var inp = h("input", { type: "search", placeholder: placeholder, "aria-label": placeholder, oninput: function () { oninput(inp.value.trim().toLowerCase()); } });
    return h("label.search", icon("search", 16), inp);
  }
  /** Filter tabs with counts: items = [[key, label, count]]. */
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
  function downloadCsv(name, rows) {
    // a cell starting with = + - @ (or a tab or return) is a formula to Excel and Sheets: text a visitor typed
    // (a name, a message) could run one, or link out, when the owner opens the file. A leading ' keeps it text.
    // Phone numbers and plain numbers (digits and + - ( ) . only) can't do anything, so they're left as they are.
    var csv = rows.map(function (r) {
      return r.map(function (v) {
        v = v == null ? "" : String(v);
        if (/^[=+\-@\t\r]/.test(v) && !/^[+\-]?[\d\s().+\-]+$/.test(v)) v = "'" + v;
        return /[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
      }).join(",");
    }).join("\r\n");
    var a = h("a", { href: URL.createObjectURL(new Blob([csv], { type: "text/csv" })), download: name });
    document.body.appendChild(a); a.click(); a.remove();
  }
  /** Slide-over panel from the right. -> {body, close}. Closed on Esc, the backdrop, or a route change. */
  function drawer(title, sub, actions) {
    var prevFocus = document.activeElement;
    var closeBtn = h("button.icon-btn", { type: "button", "aria-label": "Close", onclick: close }, icon("x", 18));
    var body = h("div.dr-body");
    var panel = h("aside.drawer", { role: "dialog", "aria-modal": "true", "aria-label": typeof title === "string" ? title : "Details", tabindex: "-1" },
      h("div.dr-head", h("div.grow", title, sub ? h("div.dr-sub", sub) : null), actions || null, closeBtn), body);
    var wrap = h("div.dr-wrap", h("div.dr-backdrop", { onclick: close }), panel);
    function onKey(e) { if (e.key === "Escape") close(); }
    function close() {
      document.removeEventListener("keydown", onKey);
      wrap.classList.remove("open");
      setTimeout(function () { wrap.remove(); }, 200);
      if (prevFocus && prevFocus.focus) prevFocus.focus({ preventScroll: true });
    }
    document.addEventListener("keydown", onKey);
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add("open"); panel.focus(); });
    cleanups.push(close);
    return { body: body, close: close };
  }
  function transcriptEl(messages, opts) {
    opts = opts || {};
    if (!messages || !messages.length) return h("p.muted.small", "Nothing was said.");
    return h("div.tx", messages.filter(function (m) { return m.text; }).map(function (m) {
      var user = m.role === "user", human = m.role === "human", info = !user && !human && m.path ? pathInfo(m.path) : null;
      if (user && m.path === "voicemail") info = pathInfo("voicemail");
      var sender = user ? (opts.who || "Customer") : human ? (m.name || "Your team") : "Assistant";
      var timestamp = m.at ? timeOnly(m.at) : "";
      var badge = info && me && me.conversation_diagnostics ? h("span.path-pill." + info[1], info[0]) : null;
      return h("div.tx-row" + (user ? ".user" : ".agent") + (human ? ".human" : ""),
        opts.inBubbleTime ? h("div.tx-meta.tx-sender", sender, badge) : null,
        h("div.tx-bubble", m.text, opts.inBubbleTime && timestamp ? h("time.tx-time", { datetime: m.at }, timestamp) : null),
        opts.inBubbleTime ? null : h("div.tx-meta", sender, timestamp ? " · " + timestamp : "", badge));
    }));
  }
  function timeOnly(iso) { var d = new Date(iso); return isNaN(d) ? "" : d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" }); }
  function dayAndTime(iso) {
    var d = new Date(iso); if (isNaN(d)) return "";
    var today = new Date(), y = new Date(); y.setDate(today.getDate() - 1);
    var day = d.toDateString() === today.toDateString() ? "Today" : d.toDateString() === y.toDateString() ? "Yesterday"
      : d.toLocaleDateString(undefined, { day: "numeric", month: "short" });
    return day + ", " + timeOnly(iso);
  }
  function kpiRow(items) {
    return h("div.kpis.slim", items.map(function (k) {
      return h("div.kpi", h("div.kpi-top", h("span.muted.small", k[0]), h("span.kpi-ic", icon(k[2], 15))), h("div.kpi-val", String(k[1])),
        k[3] ? h("div.kpi-foot", h("span.muted.small", k[3])) : null);
    }));
  }

  // ---------- Loading skeletons: the screen's real layout, with shimmer bars where the data will go ----------
  /** One shimmer bar; w is a CSS width, ht its height in px. "round" makes an avatar circle. */
  function sk(w, ht, cls) {
    return h("span.sk" + (cls ? "." + cls : ""), { style: "width:" + w + ";height:" + (ht || 12) + "px" });
  }
  function skLines() {   // a name line over a smaller line, like a person cell
    return h("div.sk-stack", Array.prototype.slice.call(arguments).map(function (w, i) { return sk(w, i ? 10 : 13); }));
  }
  function skWrap(el) { el.setAttribute("aria-hidden", "true"); el.classList.add("sk-wrap"); return el; }
  function skKpis(n, slim) {
    var tiles = [];
    for (var i = 0; i < n; i++) tiles.push(h("div.kpi",
      h("div.kpi-top", sk(["58%", "70%", "50%", "64%", "60%", "54%"][i % 6], 11), h("span.kpi-ic")),
      h("div.kpi-val", sk(i % 2 ? "34%" : "46%", 26)),
      h("div.kpi-foot", sk("72%", 10))));
    return skWrap(h("div.kpis" + (slim ? ".slim" : ""), tiles));
  }
  function skTabs(n) {
    var b = [];
    for (var i = 0; i < n; i++) b.push(h("span.sk-tab", sk(i ? "52px" : "34px", 11)));
    return skWrap(h("div.ftabs", b));
  }
  function skTable(cols, rows) {
    var head = [], body = [];
    for (var c = 0; c < cols; c++) head.push(h("th", sk(c ? "56px" : "72px", 10)));
    for (var r = 0; r < (rows || 6); r++) {
      var cells = [h("td", h("div.cell-person", sk("34px", 34, "round"), skLines(["110px", "90px", "130px", "100px"][r % 4], "80px")))];
      for (var c2 = 1; c2 < cols; c2++) cells.push(h("td", sk(c2 === 1 ? ["80%", "60%", "70%"][r % 3] : "64px", c2 === 1 ? 12 : 18)));
      body.push(h("tr", cells));
    }
    return skWrap(h("div.table-wrap", h("table.dt", h("thead", h("tr", head)), h("tbody", body))));
  }
  function skBoard() {
    return skWrap(h("div.lb", Object.keys(LEAD_STATUS).map(function (k, i) {
      var cards = [];
      for (var j = 0; j < (i < 2 ? 3 - i : 1); j++) cards.push(h("div.lb-card",
        h("div.lb-top", sk("34px", 34, "sq"), skLines("90px", "70px")),
        h("p.lb-job", sk("100%", 11), sk("70%", 11)),
        h("div.lb-meta", sk("60px", 18), sk("44px", 10))));
      return h("section.lb-col", h("header.lb-head", h("span.status-pill." + LEAD_STATUS[k][1], LEAD_STATUS[k][0]), sk("22px", 16)), h("div.lb-list", cards));
    })));
  }
  function skInboxList(n) {
    var items = [];
    for (var i = 0; i < n; i++) items.push(h("div.ib-item",
      sk("34px", 34, "round"),
      h("div.grow", h("div.ib-row1", sk(["45%", "38%", "52%"][i % 3], 13), sk("44px", 10)),
        h("div.ib-prev", sk(["88%", "72%", "80%", "64%"][i % 4], 11)),
        h("div.ib-badges", sk("70px", 10), i % 3 === 0 ? sk("40px", 16) : null))));
    return skWrap(h("div", items));
  }
  function skTranscript() {
    var rows = [["user", "46%"], ["agent", "68%"], ["user", "34%"], ["agent", "58%"], ["user", "40%"]];
    return skWrap(h("div.sk-detail",
      h("div.ib-head", sk("42px", 42, "round"), h("div.grow", skLines("160px", "220px"))),
      h("div.ib-tx", h("div.tx", rows.map(function (r) {
        return h("div.tx-row." + r[0], { style: "width:" + r[1] }, sk("100%", r[0] === "agent" ? 52 : 36, "bubble"), sk("60px", 9));
      })))));
  }
  function skOverview() {
    var bars = [], feed = [];
    [34, 58, 42, 76, 50, 88, 64].forEach(function (p) { bars.push(h("span.sk.sk-bar", { style: "height:" + p + "%" })); });
    for (var i = 0; i < 4; i++) feed.push(h("li.sk-feed", sk("34px", 34, "round"), skLines(["70%", "60%", "78%", "54%"][i], "45%"), sk("40px", 10)));
    function card(title, head2, inner) {
      return h("section.card", h("div.card-head", h("div.grow", h("h2", title), head2 ? h("div.sk-sub", sk(head2, 10)) : null)), inner);
    }
    return skWrap(h("div",
      skKpis(6),
      h("div.ov-grid",
        card("Conversations per day", "55%", h("div.sk-chart", bars)),
        card("Recent activity", null, h("ul.feed", feed)))));
  }
  function skProfile() {
    function card(titleW, nFields) {
      var fields = [];
      for (var i = 0; i < nFields; i++) {
        fields.push(h("div.field",
          h("div.spread", sk(["90px", "130px", "110px", "150px"][i % 4], 11), sk("45px", 10)),
          sk("100%", 38, "bubble"),
          h("div.sk-sub", sk(["55%", "40%", "70%"][i % 3], 10))));
      }
      return h("section.card.stack",
        h("div.card-head", h("div.grow", sk(titleW, 16))),
        h("div.pf-grid", fields));
    }
    return skWrap(h("div.pf-content",
      card("180px", 4),
      card("140px", 2),
      card("200px", 4)));
  }
  function skFacts() {
    var items = [];
    for (var i = 0; i < 4; i++) {
      items.push(h("div.field",
        h("div.spread", sk(["55%", "45%", "65%", "50%"][i % 4], 13), sk("70px", 16)),
        sk("100%", 52, "bubble"),
        h("div.sk-sub", sk(["75%", "60%", "85%", "68%"][i % 4], 10))));
    }
    return skWrap(h("div",
      h("section.card.stack", items),
      h("div.sticky-save", sk("90px", 11), sk("120px", 36, "bubble"))));
  }
  function skAnswers() {
    var cards = [];
    for (var i = 0; i < 4; i++) {
      cards.push(h("article.card",
        h("div.spread",
          h("div.grow", sk(["65%", "52%", "78%", "60%"][i], 15), h("div.sk-sub", sk(["92%", "84%", "96%", "75%"][i], 12), sk(["70%", "60%", "75%", "50%"][i], 12))),
          sk("100px", 18)),
        h("div.spread", { style: "margin-top:14px;padding-top:10px;border-top:1px solid var(--line)" },
          sk("80px", 18),
          h("div.row", sk("70px", 28, "bubble"), sk("70px", 28, "bubble")))));
    }
    return skWrap(h("div",
      skTabs(3),
      h("div", { style: "margin-top:12px" }, cards)));
  }
  function skVoice() {
    var tiles = [];
    for (var i = 0; i < 4; i++) {
      tiles.push(h("div.card", { style: "display:flex;align-items:center;gap:12px;padding:14px" },
        sk("40px", 40, "round"),
        skLines(["110px", "90px", "130px", "100px"][i], "70px"),
        sk("32px", 32, "round")));
    }
    return skWrap(h("div.vp",
      h("section.card",
        h("div.card-head", h("div.grow", h("h2", "Voice"), h("div.sk-sub", sk("40%", 11)))),
        h("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px;margin-top:12px" }, tiles)),
      h("section.card",
        h("div.card-head", h("div.grow", h("h2", "Speed & pacing"), h("div.sk-sub", sk("35%", 11)))),
        sk("100%", 28, "bubble")),
      h("section.card",
        h("div.card-head", h("div.grow", h("h2", "Tone of voice"), h("div.sk-sub", sk("50%", 11)))),
        h("div", { style: "display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:10px" },
          [0, 1, 2].map(function () { return h("div.card", { style: "padding:14px" }, sk("70px", 14), h("div.sk-sub", sk("100%", 10))); })))));
  }
  function skIdentity() {
    var fields = [];
    for (var i = 0; i < 3; i++) {
      fields.push(h("div.field",
        sk(["120px", "150px", "100px"][i], 12),
        sk("100%", 36, "bubble"),
        h("div.sk-sub", sk(["60%", "75%", "50%"][i], 10))));
    }
    var fixed = [];
    for (var j = 0; j < 3; j++) {
      fixed.push(h("div.idn-row", sk(["40%", "55%", "45%"][j], 13), sk(["70%", "85%", "65%"][j], 12)));
    }
    return skWrap(h("div",
      h("section.card.stack", h("h2", { style: "margin-top:0" }, "Yours to set"), fields),
      h("section.card.stack", h("h2", { style: "margin-top:0" }, "How it answers about itself"), h("div.idn-fixed", fixed))));
  }
  function skQuestions() {
    var rows = [];
    for (var i = 0; i < 5; i++) {
      rows.push(h("div.cq-row",
        h("div.cq-text", sk(["200px", "260px", "170px", "230px", "190px"][i], 14), h("div.sk-sub", sk("90px", 10))),
        h("div.cq-ctl", sk("110px", 28, "bubble"), sk("38px", 22, "bubble"))));
    }
    return skWrap(h("div",
      h("section.card",
        h("h2", { style: "margin-top:0" }, "Standard questions"),
        h("div.sk-sub", sk("55%", 11)),
        h("div.cq-list", { style: "margin-top:12px" }, rows)),
      h("section.card",
        h("div.card-head", h("div.grow", h("h2", "Custom questions"), h("div.sk-sub", sk("40%", 11)))),
        h("div.cq-list", h("div.cq-row", sk("220px", 13), sk("90px", 28, "bubble"))))));
  }
  function skTest() {
    return skWrap(h("div.tc",
      h("section.card.tc-chat",
        h("div.tc-head", sk("34px", 34, "round"), h("div.grow", sk("120px", 14), h("div.sk-sub", sk("80px", 10))), sk("80px", 26, "bubble")),
        h("div.tc-msgs",
          h("div.tc-row.agent", sk("42px", 42, "round"), h("div.tc-bubble", { style: "width:60%" }, sk("100%", 38, "bubble")))),
        h("div.tc-foot",
          h("div.tc-chips", [sk("110px", 28, "bubble"), sk("140px", 28, "bubble"), sk("120px", 28, "bubble")]),
          h("div.tc-compose", sk("100%", 40, "bubble")))),
      h("aside.card.tc-inspect",
        h("div.stack",
          sk("130px", 16),
          sk("85%", 11),
          h("div.sk-sub", sk("100%", 10), sk("70%", 10)),
          h("div", { style: "margin-top:16px;display:flex;flex-direction:column;gap:8px" },
            [0, 1, 2, 3].map(function () { return h("div.spread", sk("80px", 18, "bubble"), sk("120px", 11)); }))))));
  }
  function skBranding() {
    return skWrap(h("div.brand-grid",
      h("div.card.stack",
        sk("140px", 16),
        h("div.field", sk("90px", 11), h("div.row", sk("40px", 40, "round"), sk("120px", 36, "bubble"))),
        h("div.field", sk("110px", 11), sk("100%", 70, "bubble")),
        h("div.field", sk("120px", 11), sk("100%", 36, "bubble"))),
      h("div.card.stack.bp-card",
        sk("120px", 16),
        h("div.sk-sub", sk("140px", 10)),
        h("div", { style: "margin-top:20px" }, sk("280px", 380, "bubble")))));
  }
  function skCalendarTop() {
    return skWrap(h("div.card.cal-top",
      h("div.grow",
        h("div.row", sk("38px", 22, "bubble"), sk("260px", 16)),
        h("div.sk-sub", { style: "margin-left:44px" }, sk("65%", 11))),
      sk("110px", 32, "bubble")));
  }
  function skCalendar() {
    var days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
    return skWrap(h("div",
      h("section.card.stack",
        h("div.spread", sk("160px", 16), sk("90px", 12)),
        h("div.sk-sub", sk("50%", 11)),
        h("div.glance", { style: "height:120px;margin-top:12px;border-radius:10px;padding:12px;background:var(--bg-glass,rgba(255,255,255,0.03))" },
          sk("100%", 96, "bubble"))),
      h("section.card.stack",
        h("div.spread", sk("140px", 16), sk("80px", 28, "bubble")),
        h("div", { style: "margin-top:10px" },
          days.map(function (d, i) {
            return h("div.spread", { style: "padding:12px 0;border-bottom:1px solid var(--line)" },
              h("div.row", sk("38px", 22, "bubble"), sk(d.length > 6 ? "90px" : "75px", 14)),
              h("div.row", sk("80px", 32, "bubble"), sk("14px", 12), sk("80px", 32, "bubble"), i % 3 === 0 ? sk("32px", 32, "round") : null));
          }))),
      h("div.sticky-save", sk("90px", 12), sk("110px", 36, "bubble"))));
  }
  function skAgenda() {
    var items = [];
    for (var i = 0; i < 14; i++) {
      items.push(h("li",
        h("div.ag-day", sk(["105px", "95px", "115px", "90px"][i % 4], 14)),
        h("div.ag-chips",
          sk(["140px", "160px", "120px", "150px"][i % 4], 24, "bubble"),
          i % 3 === 0 ? sk("110px", 24, "bubble") : null)));
    }
    return skWrap(h("div.card",
      h("div.card-head",
        h("div.grow", sk("160px", 18), h("div.sk-sub", sk("50%", 11))),
        h("div.legend", { style: "display:flex;gap:6px" },
          sk("55px", 22, "bubble"), sk("65px", 22, "bubble"), sk("60px", 22, "bubble"), sk("120px", 22, "bubble"))),
      h("ul.agenda", items)));
  }
  function skBookings() {
    return skWrap(h("div.stack",
      [0, 1, 2].map(function (i) {
        return h("article.card",
          h("div.spread",
            h("div.grow", sk(["180px", "220px", "160px"][i], 16), h("div.sk-sub", sk(["140px", "170px", "130px"][i], 11))),
            sk("85px", 22, "bubble")),
          h("div", { style: "margin:14px 0 10px;display:flex;gap:24px" }, sk("110px", 13), sk("130px", 13)),
          h("div.row", { style: "margin-top:12px" }, sk("140px", 30, "bubble"), sk("120px", 30, "bubble")));
      })));
  }
  function skForwarding() {
    return skWrap(h("div",
      h("section.card.stack",
        sk("140px", 16),
        h("div.grid2",
          [0, 1, 2, 3].map(function (i) {
            return h("div.field", sk(["Office number", "On call mobile", "Direct number", "Fallback mobile"][i], 11), sk("100%", 38, "bubble"));
          })),
        h("div.field", sk("Office hours", 11), sk("100%", 38, "bubble")),
        h("div.sk-sub", sk("55%", 10)),
        h("div.field", { style: "max-width:240px" }, sk("Ring for (seconds)", 11), sk("100%", 38, "bubble")),
        h("div.row", sk("38px", 22, "bubble"), sk("300px", 13))),
      h("section.card.stack",
        h("div.spread", sk("150px", 16), sk("100px", 30, "bubble")),
        h("div.sk-sub", sk("60%", 11)),
        h("div.stack", { style: "margin-top:12px" },
          [0, 1, 2].map(function () {
            return h("div.card", { style: "padding:14px" },
              h("div.spread", sk("160px", 14), sk("90px", 26, "bubble")),
              h("div.sk-sub", sk("70%", 11)));
          }))),
      h("div.sticky-save", sk("90px", 12), sk("100px", 36, "bubble"))));
  }
  function skPhone() {
    return skWrap(h("div",
      h("section.card.stack",
        h("div.spread", sk("180px", 16), sk("90px", 22, "bubble")),
        h("div.field", sk("130px", 11), h("div.sk-sub", sk("200px", 10)), sk("100%", 38, "bubble")),
        h("div.row", sk("38px", 22, "bubble"), sk("280px", 13)),
        h("div.sk-sub", sk("75%", 11)),
        h("div.row.end", sk("85px", 36, "bubble"))),
      h("section.card.stack",
        sk("150px", 16),
        h("div.sk-sub", sk("55%", 11)),
        h("div.field", sk("220px", 11), sk("100%", 38, "bubble")),
        h("div.field", sk("180px", 11), sk("100%", 38, "bubble")))));
  }
  function skInstall() {
    function step(lines) {
      return h("section.card.ins-step", sk("32px", 32, "round"), h("div.ins-body", sk("220px", 16), h("div.sk-sub", sk("60%", 11)), lines));
    }
    return skWrap(h("div.ins",
      h("section.card.ins-summary", [0, 1, 2].map(function () { return h("div.ins-stat", sk("32px", 32, "round"), skLines("120px", "80%")); })),
      step(h("div", { style: "margin-top:14px" }, sk("100%", 46, "bubble"))),
      step(h("div", { style: "margin-top:14px" }, sk("100%", 48, "bubble"), h("div", { style: "margin-top:14px" }, skTabs(4)))),
      step(h("div", { style: "margin-top:14px" }, sk("100%", 44, "bubble")))));
  }
  function skSecurity() {
    return skWrap(h("div",
      h("section.card.sec-card",
        h("div.card-head", sk("200px", 16), h("div.sk-sub", sk("55%", 11))),
        h("div.sec-meters",
          h("div.meter", h("div.spread", sk("90px", 12), sk("60px", 11)), sk("100%", 12, "bubble")),
          h("div.meter", h("div.spread", sk("110px", 12), sk("60px", 11)), sk("100%", 12, "bubble"))),
        h("div.sec-limits",
          [0, 1, 2, 3, 4].map(function () {
            return h("div.field", sk("110px", 11), sk("100%", 38, "bubble"));
          })),
        h("div.card-foot", sk("120px", 10), sk("110px", 36, "bubble")))));
  }
  function skSettings() {
    return skWrap(h("div",
      h("section.card.stack",
        h("div.field", sk("60px", 12), h("div.row", sk("130px", 24, "bubble"), sk("130px", 24, "bubble"))),
        h("div.field", sk("90px", 12), h("div.sk-sub", sk("65%", 10)),
          h("div.stack", { style: "margin-top:10px" },
            h("div.row", sk("36px", 20, "bubble"), sk("160px", 13)),
            h("div.row", sk("36px", 20, "bubble"), sk("220px", 13)))),
        h("div.row.end", sk("110px", 36, "bubble"))),
      h("section.card.stack",
        sk("120px", 16),
        h("div.sk-sub", sk("40%", 11)),
        h("div.theme-pick", [0, 1, 2].map(function () {
          return h("div.theme-opt", sk("100%", 74, "bubble"), sk("60px", 14), sk("80%", 10));
        })),
        h("div.row.end", sk("130px", 36, "bubble"))),
      h("section.card.stack",
        sk("140px", 16),
        [0, 1, 2].map(function () {
          return h("div.spread", { style: "padding:10px 0;border-bottom:1px solid var(--line)" },
            sk("140px", 12), sk("80px", 12), sk("70px", 12));
        }))));
  }
  /** Shows a skeleton in box while loading, announced once to screen readers. */
  function skFill(box, el) { clear(box).appendChild(h("div", { role: "status", "aria-label": "Loading" }, el)); return box; }

  // ---------- Leads ----------
  var URGENCY = { emergency: ["Emergency", "bad"], soon: ["Soon", "warn"], planning: ["Planning", "ok"] };
  var LEAD_STATUS = { new: ["New", "info"], retry: ["Retry needed", "orange"], contacted: ["Contacted", "warn"], quoted: ["Quoted", "violet"], won: ["Won", "ok"], lost: ["Lost", "muted"] };
  var LEAD_FIELD_LABELS = { job: "Job", name: "Name", phone: "Phone", email: "Email", postcode: "Postcode", address: "Address",
    property_type: "Property", storeys: "Storeys", insurance: "Insurance claim", preferred_time: "Preferred time", appointment: "Appointment",
    heard_from: "Heard about you", urgency: "Urgency" };

  function effectiveZone() {
    var tz = (me && me.timezone) || localZone() || "UTC";
    try { new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(new Date()); return tz; }
    catch (e) { return "UTC"; }
  }

  function isoDayInZone(tz) {
    try { return new Intl.DateTimeFormat("en-CA", { timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date()); }
    catch (e) { return new Date().toISOString().slice(0, 10); }
  }

  function shiftIsoDay(iso, deltaDays) {
    var p = (iso || "").split("-");
    if (p.length !== 3) return iso;
    var dt = new Date(Date.UTC(+p[0], +p[1] - 1, +p[2]));
    dt.setUTCDate(dt.getUTCDate() + deltaDays);
    return dt.toISOString().slice(0, 10);
  }

  function fmtShortDay(iso) {
    var p = (iso || "").split("-");
    if (p.length !== 3) return iso;
    var dt = new Date(Date.UTC(+p[0], +p[1] - 1, +p[2]));
    return dt.toLocaleDateString(undefined, { day: "numeric", month: "short", timeZone: "UTC" });
  }

  /** Reusable date-range filter control for Leads and Calls. */
  function dateRangeControl(opts) {
    opts = opts || {};
    var onChange = opts.onChange || function () {};
    var state = { preset: "all", from: "", to: "" };
    var open = false;
    var wrap = h("div.drp");
    var triggerLabel = h("span.drp-lbl", "All time");
    var trigger = h("button.btn.drp-btn", {
      type: "button",
      "aria-haspopup": "dialog",
      "aria-expanded": "false",
      onclick: function (e) { e.stopPropagation(); if (open) close(); else openPop(); }
    }, icon("cal", 15), triggerLabel, icon("down", 13));

    var pop = h("div.drp-pop", { role: "dialog", "aria-label": "Filter by date", hidden: true, onclick: function (e) { e.stopPropagation(); } });
    var ids = { from: uid(), to: uid(), err: uid() };
    var fromIn = h("input", { id: ids.from, type: "date" });
    var toIn = h("input", { id: ids.to, type: "date" });
    var errEl = h("p.drp-err.small.bad-text", { id: ids.err, role: "alert", hidden: true });
    var customBox = h("div.drp-custom",
      h("div.drp-fields",
        h("div.field", h("label", { for: ids.from }, "Start date"), fromIn),
        h("div.field", h("label", { for: ids.to }, "End date"), toIn)),
      errEl,
      h("div.drp-actions",
        h("button.btn.sm.ghost", { type: "button", onclick: function () { close(true); } }, "Cancel"),
        h("button.btn.sm.primary", { type: "button", onclick: applyCustom }, "Apply")));

    var PRESETS = [["all", "All time"], ["today", "Today"], ["7d", "Last 7 days"], ["30d", "Last 30 days"], ["custom", "Custom range"]];
    var presetBtns = {};
    var presetList = h("div.drp-presets", { role: "group", "aria-label": "Date presets" }, PRESETS.map(function (p) {
      var b = h("button.drp-opt", { type: "button", "aria-pressed": String(p[0] === "all"), onclick: function () {
        if (p[0] === "custom") {
          var today = isoDayInZone(effectiveZone());
          fromIn.value = state.from || shiftIsoDay(today, -6);
          toIn.value = state.to || today;
          errEl.hidden = true;
          customBox.hidden = false;
          syncPresetBtns("custom");
          fromIn.focus();
          return;
        }
        state = { preset: p[0], from: "", to: "" };
        syncLabel();
        close(true);
        onChange();
      } }, p[1]);
      presetBtns[p[0]] = b;
      return b;
    }));
    pop.appendChild(presetList);
    pop.appendChild(customBox);
    wrap.appendChild(trigger);
    wrap.appendChild(pop);

    function syncPresetBtns(activeKey) {
      Object.keys(presetBtns).forEach(function (k) {
        presetBtns[k].setAttribute("aria-pressed", String(k === activeKey));
      });
    }

    function resolvedBounds() {
      var tz = effectiveZone(), today = isoDayInZone(tz);
      if (state.preset === "today") return { from: today, to: today, tz: tz };
      if (state.preset === "7d") return { from: shiftIsoDay(today, -6), to: today, tz: tz };
      if (state.preset === "30d") return { from: shiftIsoDay(today, -29), to: today, tz: tz };
      if (state.preset === "custom" && state.from && state.to) return { from: state.from, to: state.to, tz: tz };
      return null;
    }

    function syncLabel() {
      var map = { all: "All time", today: "Today", "7d": "Last 7 days", "30d": "Last 30 days" };
      triggerLabel.textContent = state.preset === "custom" && state.from && state.to
        ? fmtShortDay(state.from) + " – " + fmtShortDay(state.to)
        : (map[state.preset] || "All time");
      trigger.classList.toggle("active", state.preset !== "all");
      syncPresetBtns(state.preset);
    }

    function applyCustom() {
      var f = (fromIn.value || "").trim(), t = (toIn.value || "").trim();
      if (!f || !t) {
        errEl.textContent = "Please choose both a start and end date.";
        errEl.hidden = false;
        return;
      }
      if (!/^\d{4}-\d{2}-\d{2}$/.test(f) || !/^\d{4}-\d{2}-\d{2}$/.test(t) || isNaN(Date.parse(f + "T00:00:00Z")) || isNaN(Date.parse(t + "T00:00:00Z"))) {
        errEl.textContent = "Please enter valid dates.";
        errEl.hidden = false;
        return;
      }
      if (f > t) {
        errEl.textContent = "Start date must be on or before end date.";
        errEl.hidden = false;
        return;
      }
      errEl.hidden = true;
      state = { preset: "custom", from: f, to: t };
      syncLabel();
      close(true);
      onChange();
    }

    function onDocClick(e) {
      if (!wrap.contains(e.target)) close(false);
    }
    function onDocKey(e) {
      if (e.key === "Escape" && open) { e.preventDefault(); close(true); }
    }

    function openPop() {
      open = true;
      pop.hidden = false;
      trigger.setAttribute("aria-expanded", "true");
      customBox.hidden = state.preset !== "custom";
      errEl.hidden = true;
      if (state.preset === "custom") { fromIn.value = state.from; toIn.value = state.to; }
      syncPresetBtns(state.preset);
      setTimeout(function () {
        document.addEventListener("click", onDocClick);
        document.addEventListener("keydown", onDocKey);
      }, 0);
    }

    function close(refocus) {
      open = false;
      pop.hidden = true;
      trigger.setAttribute("aria-expanded", "false");
      document.removeEventListener("click", onDocClick);
      document.removeEventListener("keydown", onDocKey);
      if (refocus) trigger.focus();
    }

    syncLabel();
    return {
      el: wrap,
      isActive: function () { return state.preset !== "all"; },
      label: function () { return triggerLabel.textContent; },
      queryParams: function () {
        var b = resolvedBounds();
        if (!b) return "";
        return "date_from=" + encodeURIComponent(b.from) + "&date_to=" + encodeURIComponent(b.to) + "&tz=" + encodeURIComponent(b.tz);
      },
      reset: function () {
        if (state.preset === "all") return;
        state = { preset: "all", from: "", to: "" };
        syncLabel();
        onChange();
      }
    };
  }

  function viewLeads() {
    var leads = [], serverCounts = null, hasMore = false, loadErr = null;
    var tab = "all", query = "", urgency = "", channel = "", sortKey = "created_at", sortDir = -1, reqSeq = 0;
    var mode = read("leads-view") === "list" ? "list" : "board";
    var canMove = !me || !me.role || me.role !== "rep";
    var modeSeg = h("div.seg", { role: "group", "aria-label": "Show leads as" }, [["board", "Board"], ["list", "List"]].map(function (o) {
      return h("button", { type: "button", "aria-pressed": String(mode === o[0]), onclick: function () {
        mode = o[0]; store("leads-view", mode);
        modeSeg.querySelectorAll("button").forEach(function (b, i) { b.setAttribute("aria-pressed", String(["board", "list"][i] === mode)); });
        draw();
      } }, o[1]);
    }));
    var kpiBox = h("div"), tabsBox = h("div"), tableBox = h("div");
    var dateCtrl = dateRangeControl({ onChange: function () { load(); } });
    var urgSel = h("select", { "aria-label": "Urgency", "data-placeholder": "Any urgency", "data-clearable": "", onchange: function () { urgency = urgSel.value; draw(); } },
      h("option", { value: "" }, "Any urgency"), Object.keys(URGENCY).map(function (k) { return h("option", { value: k, "data-tone": URGENCY[k][1] }, URGENCY[k][0]); }));
    var chSel = h("select", { "aria-label": "Source", "data-placeholder": "Any source", "data-clearable": "", onchange: function () { channel = chSel.value; draw(); } },
      h("option", { value: "" }, "Any source"), h("option", { value: "chat", "data-icon": "chat" }, "Chat"), h("option", { value: "voice", "data-icon": "wave" }, "Voice"),
      h("option", { value: "web_call", "data-icon": "phone" }, "Call"));

    function filterAndSort(list) {
      return list.filter(function (l) {
        var f = l.fields || {};
        var hay = [f.name, f.phone, f.email, f.postcode, f.job, l.summary].join(" ").toLowerCase();
        return (mode === "board" || tab === "all" || l.status === tab) && (!urgency || l.urgency === urgency) && (!channel || l.channel === channel) && (!query || hay.indexOf(query) !== -1);
      }).sort(function (a, b) {
        var va = sortVal(a), vb = sortVal(b);
        return (va > vb ? 1 : va < vb ? -1 : 0) * sortDir;
      });
    }

    function fetchAllForExport() {
      if (!hasMore) return Promise.resolve(leads);
      var all = [], pageLimit = 2000, offset = 0, qp = dateCtrl.queryParams();
      function next() {
        var url = "/api/admin/leads?limit=" + pageLimit + "&offset=" + offset + (qp ? "&" + qp : "");
        return api("GET", url).then(function (d) {
          all = all.concat(d.leads || []);
          if (d.has_more && (d.leads || []).length) {
            offset += d.leads.length;
            return next();
          }
          return all;
        });
      }
      return next();
    }

    var exportBtn = h("button.btn", { type: "button", onclick: function (e) {
      busy(e.currentTarget, fetchAllForExport().then(function (allLeads) {
        var rows = [["Received", "Name", "Phone", "Email", "Postcode", "Job", "Urgency", "Status", "Source", "Summary"]];
        filterAndSort(allLeads).forEach(function (l) { var f = l.fields || {}; rows.push([l.created_at, f.name, f.phone, f.email, f.postcode, f.job, l.urgency, l.status, l.channel, l.summary]); });
        downloadCsv("leads.csv", rows);
      }).catch(fail));
    } }, icon("download", 15), "Export CSV");

    main.appendChild(h("div",
      header("Leads", "Everyone who left their details. You also get each one by email or text straight away.", [modeSeg, exportBtn]),
      skFill(kpiBox, skKpis(4, true)),
      h("div.card.table-card",
        h("div.toolbar", mode === "list" ? skFill(tabsBox, skTabs(6)) : tabsBox,
          h("div.tb-row", searchBox("Search name, phone, postcode or job", function (q) { query = q; draw(); }),
            dateCtrl.el, h("div.tb-select", urgSel), h("div.tb-select", chSel))),
        skFill(tableBox, mode === "board" ? skBoard() : skTable(6)))));

    function filtered() { return filterAndSort(leads); }
    function sortVal(l) {
      if (sortKey === "name") return ((l.fields || {}).name || "").toLowerCase();
      if (sortKey === "urgency") return { emergency: 0, soon: 1, planning: 2 }[l.urgency] != null ? { emergency: 0, soon: 1, planning: 2 }[l.urgency] : 3;
      if (sortKey === "status") return Object.keys(LEAD_STATUS).indexOf(l.status);
      return l.created_at || "";
    }
    function load(openId) {
      var seq = ++reqSeq;
      loadErr = null;
      var qp = dateCtrl.queryParams();
      function fetchMore(offset) {
        var url = "/api/admin/leads?limit=2000&offset=" + offset + (qp ? "&" + qp : "");
        api("GET", url).then(function (d2) {
          if (seq !== reqSeq || !main.contains(tableBox)) return;
          var batch = d2.leads || [];
          leads = leads.concat(batch);
          hasMore = Boolean(d2.has_more && batch.length);
          draw();
          if (openId) {
            var found = batch.filter(function (x) { return x._id === openId; })[0];
            if (found) openLead(found);
          }
          if (hasMore) fetchMore(leads.length);
        }).catch(function () {});
      }
      api("GET", "/api/admin/leads" + (qp ? "?" + qp : "")).then(function (d) {
        if (seq !== reqSeq || !main.contains(tableBox)) return;
        leads = d.leads || [];
        serverCounts = d.counts || null;
        hasMore = Boolean(d.has_more);
        draw();
        if (openId) { var l = leads.filter(function (x) { return x._id === openId; })[0]; if (l) openLead(l); }
        if (hasMore && leads.length) fetchMore(leads.length);
      }).catch(function (e) {
        if (seq !== reqSeq || !main.contains(tableBox)) return;
        loadErr = e;
        draw();
      });
    }
    function draw() {
      var week = Date.now() - 7 * 864e5;
      var count = function (fn) { return leads.filter(fn).length; };
      var sc = (!hasMore || !serverCounts) ? null : serverCounts;
      var totalCount = sc ? sc.total : leads.length;
      var newCount = sc ? sc.new : count(function (l) { return l.status === "new"; });
      var weekCount = sc ? sc.this_week : count(function (l) { return new Date(l.created_at) > week; });
      var emergCount = sc ? sc.emergencies : count(function (l) { return l.urgency === "emergency" && (l.status === "new" || l.status === "retry"); });
      var wonCount = sc ? sc.won : count(function (l) { return l.status === "won"; });
      var weekSub = dateCtrl.isActive() ? "last 7 days in range" : "received in 7 days";
      clear(kpiBox).appendChild(kpiRow([
        ["New leads", newCount, "lead", "waiting for you"],
        ["This week", weekCount, "cal", weekSub],
        ["Emergencies", emergCount, "alert", "not reached yet"],
        ["Won", wonCount, "check", totalCount ? Math.round(wonCount / totalCount * 100) + "% of " + (dateCtrl.isActive() ? "range" : "all leads") : "—"]
      ]));
      clear(tabsBox);
      if (mode === "list") tabsBox.appendChild(filterTabs([["all", "All", totalCount]].concat(Object.keys(LEAD_STATUS).map(function (k) {
        var c = sc && sc.by_status ? (sc.by_status[k] || 0) : count(function (l) { return l.status === k; });
        return [k, LEAD_STATUS[k][0], c];
      })), tab, function (t) { tab = t; draw(); }));
      var rows = filtered();
      clear(tableBox);
      if (loadErr) {
        tableBox.appendChild(emptyState("alert", "Couldn't load leads", (loadErr && loadErr.message) || "Please try again.",
          h("button.btn.sm.primary", { type: "button", onclick: function () { load(); } }, "Try again")));
        return;
      }
      if (rows.length && mode === "board") return tableBox.appendChild(board(rows));
      if (!rows.length) {
        if (!leads.length && dateCtrl.isActive()) {
          tableBox.appendChild(emptyState("cal", "No leads in this date range",
            "No leads were received for " + dateCtrl.label() + ".",
            h("button.btn.sm", { type: "button", onclick: function () { dateCtrl.reset(); } }, "Show all time")));
        } else {
          tableBox.appendChild(leads.length ? emptyState("search", "No leads match", "Try another filter or search.")
            : emptyState("lead", "No leads yet", "When a customer leaves their details in chat or on a call, they show up here.",
              h("a.btn.sm", { href: "#/test" }, "Try it in the playground")));
        }
        return;
      }
      function th(label, key) {
        if (!key) return h("th", label);
        var on = sortKey === key;
        return h("th", { "aria-sort": on ? (sortDir > 0 ? "ascending" : "descending") : "none" },
          h("button.th-sort", { type: "button", onclick: function () { sortDir = on ? -sortDir : (key === "created_at" ? -1 : 1); sortKey = key; draw(); } },
            label, h("span.sort-ic", on ? (sortDir > 0 ? "▲" : "▼") : "↕")));
      }
      tableBox.appendChild(h("div.table-wrap", h("table.dt",
        h("thead", h("tr", th("Customer", "name"), th("Job"), th("Urgency", "urgency"), th("Status", "status"), th("Source"), th("Received", "created_at"))),
        h("tbody", rows.map(function (l) {
          var f = l.fields || {}, u = URGENCY[l.urgency] || ["—", "info"], st = LEAD_STATUS[l.status] || LEAD_STATUS.new;
          return h("tr", { tabindex: "0", onclick: function () { openLead(l); }, onkeydown: function (e) { if (e.key === "Enter") openLead(l); } },
            h("td", h("div.cell-person", avatarEl(f.name), h("div", given(f.name) ? h("b", f.name) : h("b.unnamed", "Name not given"),
              given(f.phone) ? h("a.small", { href: "tel:" + f.phone, onclick: function (e) { e.stopPropagation(); } }, f.phone) : h("span.small.muted", "No number")))),
            h("td.cell-job", h("div.clamp1", f.job || l.summary || "—"), f.postcode ? h("span.small.muted", f.postcode) : null),
            h("td", h("span.path-pill." + u[1], u[0])),
            h("td", h("span.status-pill." + st[1], st[0])),
            h("td", channelEl(l.channel)),
            h("td.nowrap", h("span", { title: when(l.created_at) }, ago(l.created_at))));
        })))));
    }

    /** Move a lead to another status straight away; put it back if the save fails. */
    function moveLead(l, status) {
      if (!status || l.status === status) return;
      var before = l.status;
      l.status = status; draw();
      api("PATCH", "/api/admin/leads/" + l._id, { status: status }).then(function (nl) {
        Object.assign(l, nl); toast("Moved to " + LEAD_STATUS[status][0].toLowerCase()); refreshMe().catch(function () {});
      }).catch(function (e) { l.status = before; draw(); fail(e); });
    }

    function board(rows) {
      var keys = Object.keys(LEAD_STATUS), dragging = null;
      return h("div.lb", { style: "--cols:" + keys.length }, keys.map(function (k) {
        var items = rows.filter(function (l) { return (l.status || "new") === k; });
        var col = h("section.lb-col", { "aria-label": LEAD_STATUS[k][0],
          ondragover: function (e) { if (!dragging) return; e.preventDefault(); e.dataTransfer.dropEffect = "move"; col.classList.add("over"); },
          ondragleave: function (e) { if (!col.contains(e.relatedTarget)) col.classList.remove("over"); },
          ondrop: function (e) { e.preventDefault(); col.classList.remove("over"); if (dragging) moveLead(dragging, k); } },
          h("header.lb-head", h("span.status-pill." + LEAD_STATUS[k][1], LEAD_STATUS[k][0]), h("span.lb-count", String(items.length))),
          h("div.lb-list", items.length ? items.map(function (l) {
            var f = l.fields || {}, u = URGENCY[l.urgency];
            var name = given(f.name), phone = given(f.phone), email = given(f.email), place = given(f.postcode);
            var src = CHANNEL[l.channel] || [humanise(l.channel || "chat"), "chat"];
            var contact = phone ? h("a.lb-contact", { href: "tel:" + phone, draggable: "false", title: "Call " + phone,
                onclick: function (e) { e.stopPropagation(); } }, icon("phone", 12), phone)
              : email ? h("a.lb-contact", { href: "mailto:" + email, draggable: "false", title: "Email " + email,
                onclick: function (e) { e.stopPropagation(); } }, icon("mail", 12), email)
              : h("span.lb-contact.none", icon("phone", 12), f.phone_as_given ? "Number unclear" : "No contact details");
            var card = h("article.lb-card", { tabindex: "0", draggable: canMove ? "true" : "false",
              title: canMove ? "Drag to another column to change its status" : null,
              ondragstart: function (e) { dragging = l; card.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", l._id); },
              ondragend: function () { dragging = null; card.classList.remove("dragging"); },
              onclick: function () { openLead(l); },
              onkeydown: function (e) {
                if (e.key === "Enter") openLead(l);
                var i = keys.indexOf(l.status || "new");   // Alt + arrow keys move it between columns
                if (canMove && e.altKey && e.key === "ArrowRight" && i < keys.length - 1) moveLead(l, keys[i + 1]);
                if (canMove && e.altKey && e.key === "ArrowLeft" && i > 0) moveLead(l, keys[i - 1]);
              } },
              h("div.lb-top", avatarEl(null), h("div.lb-who",   // a profile icon, not initials
                name ? h("b", name) : h("b.unnamed", "Name not given"), contact)),
              (f.job || l.summary) ? h("p.lb-job", f.job || l.summary) : null,
              place ? h("span.lb-place", icon("pin", 12), place) : null,
              h("div.lb-meta", u ? h("span.path-pill." + u[1], u[0]) : null,
                h("span.lb-time", { title: src[0] + " · " + when(l.created_at) }, icon(src[1], 13), ago(l.created_at))));
            return card;
          }) : h("p.lb-empty", canMove ? "Drop a lead here" : "None")));
        return col;
      }));
    }

    function openLead(l) {
      var f = l.fields || {}, u = URGENCY[l.urgency] || ["—", "info"];
      var statusSel = h("select", { "aria-label": "Status", onchange: function () {
        api("PATCH", "/api/admin/leads/" + l._id, { status: statusSel.value }).then(function (nl) {
          Object.assign(l, nl); toast("Marked as " + LEAD_STATUS[nl.status][0].toLowerCase()); draw(); refreshMe().catch(function () {});
        }).catch(fail);
      } }, Object.keys(LEAD_STATUS).map(function (k) { return h("option", { value: k, "data-tone": LEAD_STATUS[k][1] }, LEAD_STATUS[k][0]); }));
      statusSel.value = l.status || "new";
      var d = drawer(h("div.dr-title", avatarEl(f.name, "lg"), h("div", h("h2", given(f.name) || "Name not given"),
        h("div.row", h("span.path-pill." + u[1], u[0]), channelEl(l.channel), h("span.muted.small", dayAndTime(l.created_at))))), null);
      var body = d.body;
      var quick = h("div.quick",
        given(f.phone) ? h("a.btn.primary", { href: "tel:" + f.phone }, icon("phone", 15), "Call") : null,
        given(f.phone) ? h("a.btn", { href: "sms:" + f.phone }, icon("chat", 15), "Text") : null,
        given(f.email) ? h("a.btn", { href: "mailto:" + f.email }, "Email") : null,
        h("button.btn", { type: "button", onclick: function () {
          var text = [f.name, f.phone, f.email, f.postcode, f.address, f.job].map(given).filter(Boolean).join("\n");
          (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(function () { toast("Details copied"); }, function () { toast("Couldn't copy", true); });
        } }, "Copy details"));
      body.appendChild(h("div.dr-section", h("div.dr-status", h("label.small", "Status"), statusSel), quick));
      if (l.summary) body.appendChild(h("div.dr-section", h("h3", "Summary"), h("p.lead-summary", l.summary)));
      var keys = Object.keys(f).filter(function (k) { return f[k] != null && f[k] !== "" && k !== "urgency"; });
      body.appendChild(h("div.dr-section", h("h3", "Details"), h("dl.dgrid", keys.map(function (k) {
        var v = f[k];
        var dd = k === "phone" ? h("a", { href: "tel:" + v }, v) : k === "email" ? h("a", { href: "mailto:" + v }, v) : show(v);
        return h("div", h("dt", LEAD_FIELD_LABELS[k] || (l.questions || {})[k] || humanise(k)), h("dd", dd));
      }))));
      var notesBox = h("div.notes");
      function drawNotes() {
        clear(notesBox);
        (l.notes || []).slice().reverse().forEach(function (n) {
          notesBox.appendChild(h("div.note", h("p", n.text), h("span.muted.small", dayAndTime(n.at))));
        });
      }
      var noteIn = h("textarea", { rows: 2, placeholder: "Add a note, e.g. called back, quote sent " + (me && me.region === "uk" ? "£" : "$") + "4,200…", "aria-label": "New note" });
      var addNote = h("button.btn.sm", { type: "button", onclick: function (e) {
        if (!noteIn.value.trim()) return noteIn.focus();
        busy(e.currentTarget, api("PATCH", "/api/admin/leads/" + l._id, { note: noteIn.value }).then(function (nl) {
          Object.assign(l, nl); noteIn.value = ""; drawNotes(); toast("Note added");
        }));
      } }, "Add note");
      drawNotes();
      body.appendChild(h("div.dr-section", h("h3", "Notes"), h("div.stack", noteIn, h("div.row.end", addNote)), notesBox));
      if (l.conversation_id) {
        var tx = h("div");
        skFill(tx, skWrap(h("div.stack", { style: "padding:8px 0" }, sk("60%", 32, "bubble"), sk("75%", 42, "bubble"))));
        body.appendChild(h("div.dr-section", h("div.spread", h("h3", "Conversation"), h("a.small", { href: "#/conversations/" + l.conversation_id }, "Open")), tx));
        api("GET", "/api/admin/conversations/" + encodeURIComponent(l.conversation_id)).then(function (c) {
          clear(tx).appendChild(transcriptEl(c.messages, { who: f.name || "Customer" }));
        }).catch(function () { clear(tx).appendChild(h("p.muted.small", "Conversation not available.")); });
      }
    }
    load();
  }

  // ---------- Calendar & bookings ----------
  var CAL_TAB_KEY = "va_cal_tab";
  var CAL_TABS = [["availability", "Availability"], ["calendars", "Calendars"], ["bookings", "Bookings"],
    ["agenda", "Next 14 days"], ["rules", "Booking rules"]];
  var DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

  function hmToMin(t) { var p = String(t).split(":"); return (+p[0]) * 60 + (+p[1]); }
  function minToHm(m) { return ("0" + Math.floor(m / 60)).slice(-2) + ":" + ("0" + (m % 60)).slice(-2); }
  function timeLabel(t) {
    var m = hmToMin(t);
    if (m === 1440) return "Midnight";
    var hr = Math.floor(m / 60), mi = m % 60;
    return ((hr % 12) || 12) + ":" + ("0" + mi).slice(-2) + (hr < 12 ? " am" : " pm");
  }
  function dayLabel(iso, long) {
    var d = new Date(iso + "T00:00:00");
    return d.toLocaleDateString(undefined, long ? { weekday: "long", day: "numeric", month: "long" } : { weekday: "short", day: "numeric", month: "short" });
  }
  /** Time picker: a select of 15-minute steps (upgraded to the selection-only select). */
  function timeSelect(value, from, to, onchange, label) {
    var s = h("select", { "aria-label": label, onchange: function () { onchange(s.value); } });
    for (var m = from; m <= to; m += 15) s.appendChild(h("option", { value: minToHm(m) }, timeLabel(minToHm(m))));
    s.value = value;
    return s;
  }

  function viewCalendar() {
    // back from Google's sign-in: /dashboard#/calendar?tab=calendars&google_connected=<email> (or google_error=…)
    var q = (location.hash.split("?")[1] || "") + "&" + (location.search || "").replace(/^\?/, "");
    var got = q.match(/(?:^|&)google_connected=([^&#]*)/), bad = q.match(/(?:^|&)google_error=([^&#]*)/);
    if (got || bad) {
      var said = decodeURIComponent(((got || bad)[1] || "").replace(/\+/g, " "));
      toast(got ? "Connected " + (said || "your Google calendar") : "Google Calendar: " + (said || "connection failed"), !got);
      store(CAL_TAB_KEY, "calendars");
      try { history.replaceState(null, "", location.pathname + "#/calendar"); } catch (err) {}
    }

    var tab = read(CAL_TAB_KEY) || "availability";
    if (tab === "sync") tab = "calendars";      // the tab's old name
    if (!CAL_TABS.some(function (t) { return t[0] === tab; })) tab = "availability";
    var top = h("div"), tabs = h("div.tabs", { role: "tablist", "aria-label": "Calendar sections" }), panel = h("div", { role: "tabpanel" });
    var cal = null;
    main.appendChild(h("div", header("Calendar & bookings",
      "Choose when customers can book, block time off, and keep everything in step with your own calendar."), top, tabs, panel));

    function drawTabs() {
      clear(tabs);
      CAL_TABS.forEach(function (t) {
        tabs.appendChild(h("button", { type: "button", role: "tab", "aria-selected": String(t[0] === tab), onclick: function () {
          tab = t[0]; store(CAL_TAB_KEY, tab); drawTabs(); drawPanel();
        } }, t[1]));
      });
    }
    function drawPanel() {
      clear(panel);
      if (tab === "bookings") return loadBookings(panel);
      if (!cal) {
        if (tab === "agenda") skFill(panel, skAgenda());
        else skFill(panel, skCalendar());
        return;
      }
      ({ availability: drawAvailability, agenda: drawAgenda, rules: drawRules, calendars: drawCalendars })[tab](panel, cal, set);
    }
    function set(c) { cal = c; drawTop(); drawPanel(); }
    function drawTop() {
      clear(top).appendChild(h("div.card.cal-top",
        h("div.grow", switchEl("Let the assistant book appointments", cal.enabled, function (e) {
          var on = e.target.checked;
          api("PUT", "/api/admin/calendar", { enabled: on }).then(function (c) { toast(on ? "Online booking is on" : "Online booking is off"); set(c); }).catch(fail);
        }), h("p.muted.small", { style: "margin:4px 0 0 44px" }, cal.enabled
          ? "The assistant offers your next free times in chat and on calls, and books the one the customer picks."
          : "Turn this on and the assistant will book appointments into your free times.")),
        cal.enabled && cal.next_slots.length ? h("div.cal-next", h("span.muted.small", "Next free"), h("b", cal.next_slots[0])) : null,
        calStatus()));
    }
    function calStatus() {          // which calendars bookings go into, one click from the Calendars tab
      var g = cal.google || { calendars: [] }, used = g.calendars.filter(function (c) { return c.in_use; });
      var text = used.length > 1
        ? used.length + " Google calendars · " + (g.mode === "all" ? "each booking goes into all of them" : "filled in order")
        : used.length ? "Bookings go into " + used[0].label
        : cal.busy_ics_url ? "Your iCal calendar blocks busy times" : "No calendar connected";
      return h("button.cal-status" + (used.length || cal.busy_ics_url ? "" : ".none"), { type: "button", onclick: function () {
        tab = "calendars"; store(CAL_TAB_KEY, tab); drawTabs(); drawPanel();
      } }, icon("cal", 15), h("span", text), h("b", used.length ? "Manage" : "Connect"));
    }
    skFill(top, skCalendarTop());
    drawTabs();
    drawPanel();
    api("GET", "/api/admin/calendar").then(set).catch(fail);
  }

  // Weekly hours (several ranges a day) and time off
  var PRESETS = [
    ["Weekdays 9am – 5pm", { days: [0, 1, 2, 3, 4], ranges: [["09:00", "17:00"]] }],
    ["Weekdays 8am – 6pm", { days: [0, 1, 2, 3, 4], ranges: [["08:00", "18:00"]] }],
    ["Weekdays 8 – 12 and 1 – 5 (lunch off)", { days: [0, 1, 2, 3, 4], ranges: [["08:00", "12:00"], ["13:00", "17:00"]] }],
    ["Weekdays 9 – 5, Saturday morning", { days: [0, 1, 2, 3, 4], ranges: [["09:00", "17:00"]], sat: [["09:00", "12:00"]] }],
    ["Every day 8am – 8pm", { days: [0, 1, 2, 3, 4, 5, 6], ranges: [["08:00", "20:00"]] }]
  ];
  function rangesProblem(ranges) {
    var r = ranges.slice().sort(function (a, b) { return hmToMin(a[0]) - hmToMin(b[0]); });
    for (var i = 0; i < r.length; i++) {
      if (hmToMin(r[i][1]) <= hmToMin(r[i][0])) return "Each time range must end after it starts.";
      if (i && hmToMin(r[i][0]) < hmToMin(r[i - 1][1])) return "Two time ranges overlap.";
    }
    return null;
  }
  function dayMinutes(ranges) {
    return ranges.reduce(function (t, r) { return t + Math.max(0, hmToMin(r[1]) - hmToMin(r[0])); }, 0);
  }
  function hoursText(mins) {
    var hh = Math.floor(mins / 60), mm = mins % 60;
    return mm ? hh + " h " + mm + " m" : hh + " h";
  }

  function drawAvailability(panel, c, set) {
    var saved = JSON.stringify(c.weekly || {});
    var weekly = JSON.parse(saved);
    var rows = h("div.week"), glance = h("div.glance"), total = h("span"), status = h("span.small.muted", "All changes saved");
    var saveBtn = h("button.btn.primary", { type: "button", disabled: true }, "Save hours");
    var discard = h("button.btn.ghost", { type: "button", hidden: true, onclick: function () { weekly = JSON.parse(saved); draw(); } }, "Discard");

    function changed() {
      var bad = Object.keys(weekly).some(function (d) { return rangesProblem(weekly[d] || []); });
      var dirty = JSON.stringify(weekly) !== saved;
      saveBtn.disabled = bad || !dirty;
      discard.hidden = !dirty;
      status.textContent = bad ? "Fix the highlighted day to save" : dirty ? "Unsaved changes" : "All changes saved";
      status.className = "small " + (bad ? "bad-text" : dirty ? "warn-text" : "muted");
      var mins = 0; DAYS.forEach(function (_, d) { mins += dayMinutes(weekly[d] || []); });
      total.textContent = hoursText(mins) + " a week";
      drawGlance();
    }

    function drawGlance() {
      // a 24-hour track per day, zoomed to the hours actually used (at least 6am – 8pm)
      var lo = 360, hi = 1200;
      DAYS.forEach(function (_, d) { (weekly[d] || []).forEach(function (r) { lo = Math.min(lo, hmToMin(r[0])); hi = Math.max(hi, hmToMin(r[1])); }); });
      lo = Math.floor(lo / 120) * 120; hi = Math.ceil(hi / 120) * 120;
      var span = hi - lo, pct = function (m) { return ((m - lo) / span * 100) + "%"; };
      var ticks = []; for (var t = lo; t <= hi; t += span > 960 ? 240 : 120) ticks.push(t);
      clear(glance);
      glance.appendChild(h("div.gl-axis", h("span"), h("div.gl-ticks", ticks.map(function (t) {
        return h("span", { style: "left:" + pct(t) }, t === 1440 ? "12a" : ((t / 60) % 12 || 12) + (t < 720 || t === 1440 ? "a" : "p"));
      }))));
      DAYS.forEach(function (name, d) {
        var r = weekly[d] || [];
        glance.appendChild(h("div.gl-row", { title: name + ": " + (r.length ? r.map(function (x) { return timeLabel(x[0]) + " – " + timeLabel(x[1]); }).join(", ") : "unavailable") },
          h("span.gl-day" + (r.length ? "" : ".off"), name.slice(0, 3)),
          h("div.gl-track",
            ticks.slice(1, -1).map(function (t) { return h("i.gl-grid", { style: "left:" + pct(t) }); }),
            r.map(function (x) {
              var a = Math.max(lo, hmToMin(x[0])), b = Math.min(hi, hmToMin(x[1]));
              return b > a ? h("i.gl-bar", { style: "left:" + pct(a) + ";width:" + ((b - a) / span * 100) + "%" }) : null;
            }))));
      });
    }

    function draw() {
      clear(rows);
      DAYS.forEach(function (name, d) {
        var key = String(d), ranges = weekly[key] = weekly[key] || [];
        var err = rangesProblem(ranges), on = ranges.length > 0;
        var sw = h("label.switch.day-switch", h("input", { type: "checkbox", role: "switch", checked: on, "aria-label": name + " available", onchange: function (e) {
          weekly[key] = e.target.checked ? [["09:00", "17:00"]] : []; draw();
        } }));
        var copyBox = h("div.copy-box", { hidden: true });
        function tools() { return h("span.range-tools", addBtn(), copyBtn2()); }
        function addBtn() { return h("button.icon-btn", { type: "button", "data-tip": "Add hours", title: "Add another time range", "aria-label": "Add hours on " + name, onclick: function () {
          var last = ranges.length ? hmToMin(ranges[ranges.length - 1][1]) : null;
          if (last === null) ranges.push(["09:00", "17:00"]);
          else if (last >= 1425) return toast("This day already runs to midnight", true);
          else ranges.push([minToHm(Math.min(last + 60, 1410)), minToHm(Math.min(last + 180, 1440))]);
          draw();
        } }, icon("plus", 16)); }
        function copyBtn2() { return h("button.icon-btn", { type: "button", title: "Copy these hours to other days", "aria-label": "Copy " + name + "'s hours to other days",
          "aria-expanded": "false", disabled: !on, onclick: function (e) {
            copyBox.hidden = !copyBox.hidden; e.currentTarget.setAttribute("aria-expanded", String(!copyBox.hidden));
            if (!copyBox.hidden) drawCopy();
          } }, icon("copy", 16)); }
        function drawCopy() {
          var pick = h("select", { multiple: true, "data-placeholder": "Choose days…", "aria-label": "Copy to days" },
            DAYS.map(function (n, j) { return j === d ? null : h("option", { value: String(j) }, n); }));
          function pickDays(list) {
            Array.prototype.forEach.call(pick.options, function (o) { o.selected = list.indexOf(+o.value) !== -1; });
            pick.dispatchEvent(new Event("change"));
          }
          clear(copyBox).appendChild(h("div.stack",
            h("div.small", "Copy " + name + "'s hours to"),
            pick,
            h("div.row",
              h("button.btn.sm", { type: "button", onclick: function () { pickDays([0, 1, 2, 3, 4]); } }, "Weekdays"),
              h("button.btn.sm", { type: "button", onclick: function () { pickDays([0, 1, 2, 3, 4, 5, 6]); } }, "Every day"),
              h("span.grow"),
              h("button.btn.sm.ghost", { type: "button", onclick: function () { copyBox.hidden = true; } }, "Cancel"),
              h("button.btn.sm.primary", { type: "button", onclick: function () {
                var to = Array.prototype.filter.call(pick.options, function (o) { return o.selected; }).map(function (o) { return o.value; });
                if (!to.length) return toast("Choose at least one day", true);
                to.forEach(function (j) { weekly[j] = JSON.parse(JSON.stringify(ranges)); });
                toast(name + "'s hours copied to " + to.length + " day" + (to.length > 1 ? "s" : "")); draw();
              } }, "Copy hours"))));
        }
        var body = on ? h("div.ranges", ranges.map(function (r, i) {
          return h("div.range",
            timeSelect(r[0], 0, 1425, function (v) {
              var len = hmToMin(r[1]) - hmToMin(r[0]);
              r[0] = v;
              if (hmToMin(r[1]) <= hmToMin(v)) r[1] = minToHm(Math.min(1440, hmToMin(v) + Math.max(len, 60)));  // keep the range valid
              draw();
            }, name + " from"),
            h("span.range-sep", "to"),
            timeSelect(r[1], hmToMin(r[0]) + 15, 1440, function (v) { r[1] = v; draw(); }, name + " until"),
            h("button.icon-btn.rm", { type: "button", title: "Remove this time range",
              "aria-label": "Remove " + timeLabel(r[0]) + " to " + timeLabel(r[1]) + " on " + name,
              onclick: function () { ranges.splice(i, 1); draw(); } }, icon("x", 16)),
            i === 0 ? tools() : null);
        })) : h("div.range-off", h("span.unavail", "Unavailable"), tools());
        rows.appendChild(h("div.day-row" + (on ? "" : ".off") + (err ? ".err" : ""),
          h("div.day-name", sw, h("div.grow", h("b", name), h("span.small.muted", on ? hoursText(dayMinutes(ranges)) : "Closed")),
            h("span.tools-phone", tools())),
          h("div.day-body", body, err ? h("p.small.bad-text", { style: "margin:6px 0 0" }, err) : null, copyBox)));
      });
      changed();
    }

    var preset = h("select", { "data-placeholder": "Start from a preset…", "aria-label": "Start from a preset", onchange: function () {
      var p = PRESETS[+preset.value]; if (!p) return;
      var nextWeek = {};
      DAYS.forEach(function (_, d) {
        nextWeek[d] = p[1].days.indexOf(d) !== -1 ? JSON.parse(JSON.stringify(p[1].ranges)) : (d === 5 && p[1].sat ? JSON.parse(JSON.stringify(p[1].sat)) : []);
      });
      weekly = nextWeek; draw();
      toast("Preset applied. Check it, then save.");
      preset.value = "";
    } }, h("option", { value: "" }, "Start from a preset…"), PRESETS.map(function (p, i) { return h("option", { value: String(i) }, p[0]); }));

    saveBtn.addEventListener("click", function (e) {
      busy(e.currentTarget, api("PUT", "/api/admin/calendar", { weekly: weekly }).then(function (c2) { toast("Hours saved"); set(c2); }));
    });
    draw();

    panel.appendChild(h("div.avail",
      h("section.card.avail-main",
        h("div.card-head",
          h("div", h("h2", "Weekly hours"),
            h("p.muted.small", "When customers can book. Add several ranges to a day, e.g. 8–12 and 1–5 with lunch off.")),
          h("div.preset", preset)),
        h("div.avail-meta",
          h("span.meta-pill", icon("clock", 14), total),
          h("span.meta-pill", icon("globe", 14), (c.timezone || "").replace("_", " ")),
          c.weekly_custom ? h("button.link-btn", { type: "button", onclick: function (e) {
            var c2;
            ask({ title: "Use your office hours?", tone: "warn", icon: "clock", ok: "Use office hours",
              text: "Bookings follow the office hours in your business profile again. The custom weekly hours you set here are replaced.",
              action: function () { return api("PUT", "/api/admin/calendar", { use_office_hours: true }).then(function (r) { c2 = r; }); }
            }).then(function (ok) { if (ok) { toast("Following your office hours"); set(c2); } });
          } }, "Use my office hours instead") : h("a.meta-pill.soft", { href: "#/profile" }, "Following your office hours · edit in Business profile")),
        rows,
        h("div.save-bar", status, h("div.row", discard, saveBtn))),
      h("div.avail-side",
        h("section.card", h("div.card-head", h("div", h("h2", "Week at a glance"), h("p.muted.small", "Updates as you edit")) ), glance),
        timeOffCard(c, set))));
  }

  function timeOffCard(c, set) {
    var today = new Date(), iso = function (d) { return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2); };
    var form = { date: iso(today), end_date: "", all_day: true, start: "09:00", end: "13:00", note: "" };
    var ids = { from: uid(), to: uid(), note: uid() };
    var first = h("input", { id: ids.from, type: "date", value: form.date, min: iso(today), onchange: function () {
      form.date = first.value; last.min = first.value; if (last.value && last.value < first.value) { last.value = ""; form.end_date = ""; }
    } });
    var last = h("input", { id: ids.to, type: "date", min: form.date, onchange: function () { form.end_date = last.value; } });
    var hours = h("div.range", { hidden: true },
      timeSelect(form.start, 0, 1425, function (v) { form.start = v; }, "Unavailable from"), h("span.range-sep", "to"),
      timeSelect(form.end, 15, 1440, function (v) { form.end = v; }, "Unavailable until"));
    var allDay = switchEl("All day", true, function (e) { form.all_day = e.target.checked; hours.hidden = form.all_day; });
    var noteIn = h("input", { id: ids.note, type: "text", maxlength: 80, placeholder: "Holiday, dentist, training…",
      oninput: function () { form.note = noteIn.value; } });
    var add = h("button.btn.primary", { type: "submit" }, "Add time off");
    var formBox = h("form.off-form", { hidden: true, onsubmit: function (e) {
      e.preventDefault();
      var body = { date: form.date, end_date: form.end_date || null, all_day: form.all_day, note: form.note };
      if (!form.all_day) { body.start = form.start; body.end = form.end; }
      busy(add, api("POST", "/api/admin/calendar/time-off", body).then(function (c2) { toast("Time off added"); set(c2); }));
    } },
      h("div.off-grid",
        h("div.field", h("label", { for: ids.from }, "From"), first),
        h("div.field", h("label", { for: ids.to }, "Until", h("span.help", "Optional")), last)),
      h("div.field", allDay, hours),
      h("div.field", h("label", { for: ids.note }, "Note", h("span.help", "Only you see this")), noteIn),
      h("div.row.end", h("button.btn.ghost", { type: "button", onclick: function () { formBox.hidden = true; openBtn.hidden = false; } }, "Cancel"), add));
    var openBtn = h("button.btn.sm", { type: "button", onclick: function () { formBox.hidden = false; openBtn.hidden = true; first.focus(); } }, icon("plus", 14), "Add");

    function dateBadge(isoDate) {
      var d = new Date(isoDate + "T00:00:00");
      return h("span.date-badge", h("small", d.toLocaleDateString(undefined, { month: "short" })), h("b", String(d.getDate())));
    }
    var list = (c.time_off || []).length ? h("ul.off-list", c.time_off.map(function (t) {
      var range = t.end_date ? dayLabel(t.date) + " – " + dayLabel(t.end_date) : dayLabel(t.date, true);
      return h("li", dateBadge(t.date),
        h("div.grow", h("b", t.note || "Unavailable"),
          h("div.muted.small", range + " · " + (t.all_day ? "All day" : timeLabel(t.start) + " – " + timeLabel(t.end) + (t.end_date ? " each day" : "")))),
        h("button.icon-btn.rm", { type: "button", title: "Remove", "aria-label": "Remove time off on " + range, onclick: function (e) {
          busy(e.currentTarget, api("DELETE", "/api/admin/calendar/time-off/" + encodeURIComponent(t.id)).then(function (c2) { toast("Removed"); set(c2); }));
        } }, icon("x", 16)));
    })) : h("p.muted.small.off-empty", "Nothing planned. Add holidays or appointments and the assistant won't book over them.");

    return h("section.card",
      h("div.card-head", h("div", h("h2", "Time off"),
        h("p.muted.small", "Blocked for bookings and shown as \"Unavailable\" in your calendar.")), openBtn),
      formBox, list);
  }

  function drawAgenda(panel, c) {
    var box = h("div");
    panel.appendChild(box);
    skFill(box, skAgenda());
    function span(w) { return w === "all day" ? "All day" : w.split("–").map(timeLabel).join(" – "); }
    api("GET", "/api/admin/calendar/agenda?days=14").then(function (r) {
      clear(box);
      box.appendChild(h("div.card",
        h("div.card-head", h("div", h("h2", "The next 14 days"),
          h("p.muted.small", c.busy_ics_url || ((c.google || {}).calendars || []).length ? "Includes busy times from your connected calendars."
            : "Connect your calendar under Calendars and your own events will block time here too.")),
          h("div.legend", h("span.chip.open", "Open"), h("span.chip.off", "Time off"), h("span.chip.booked", "Booked"), h("span.chip.busy", "Busy in your calendar"))),
        h("ul.agenda", r.days.map(function (d) {
          var chips = [], offAllDay = d.time_off.some(function (o) { return o.when === "all day"; });
          if (!offAllDay) d.open.forEach(function (o) { chips.push(h("span.chip.open", timeLabel(o[0]) + " – " + timeLabel(o[1]))); });
          d.time_off.forEach(function (o) { chips.push(h("span.chip.off", span(o.when) + (o.note ? " · " + o.note : ""))); });
          d.bookings.forEach(function (o) { chips.push(h("span.chip.booked", span(o.when) + " · " + o.name + (o.calendar ? " · " + o.calendar : ""))); });
          d.busy.forEach(function (o) {
            var who = o.split(" · "), w = who.shift();       // "09:00–10:00 · Mike's crew" when there are several calendars
            chips.push(h("span.chip.busy", (w === "all day" ? "Busy all day" : "Busy " + span(w)) + (who.length ? " · " + who.join(" · ") : "")));
          });
          var closed = !d.open.length || offAllDay;
          return h("li" + (closed ? ".closed" : ""), h("div.ag-day", dayLabel(d.date)),
            h("div.ag-chips", chips.length ? chips : h("span.muted.small", "Closed")));
        }))));
    }).catch(fail);
  }

  function drawRules(panel, c, set) {
    var ids = { title: uid(), slot: uid(), buf: uid(), notice: uid(), days: uid(), max: uid() };
    var title = h("input", { id: ids.title, type: "text", value: c.title || "" });
    var slot = h("select", { id: ids.slot }, [30, 45, 60, 90, 120].map(function (m) {
      return h("option", { value: m, selected: m === c.slot_minutes }, m < 60 ? m + " minutes" : (m / 60) + (m === 60 ? " hour" : " hours"));
    }));
    function num(id, v, min, max) { return h("input", { id: id, type: "number", min: min, max: max, value: v }); }
    var buf = num(ids.buf, c.buffer_minutes, 0, 240), notice = num(ids.notice, c.notice_hours, 0, 168);
    var days = num(ids.days, c.days_ahead, 1, 60), max = num(ids.max, c.max_per_day, 1, 20);
    var save = h("button.btn.primary", { type: "submit" }, "Save");
    function field(id, label, help, input) { return h("div.field", h("label", { for: id }, label, help ? h("span.help", help) : null), input); }
    panel.appendChild(h("form.card", { onsubmit: function (e) {
      e.preventDefault();
      busy(save, api("PUT", "/api/admin/calendar", {
        title: title.value, slot_minutes: +slot.value, buffer_minutes: +buf.value, notice_hours: +notice.value,
        days_ahead: +days.value, max_per_day: +max.value
      }).then(function (c2) { toast("Booking rules saved"); set(c2); }));
    } },
      h("div.card-head", h("div", h("h2", "Booking rules"), h("p.muted.small", "What gets booked and how the assistant spaces appointments out."))),
      h("div.grid2",
        field(ids.title, "What gets booked", "Shown to the customer, e.g. Roof inspection", title),
        field(ids.slot, "Appointment length", null, slot),
        field(ids.buf, "Travel gap between bookings (minutes)", null, buf),
        field(ids.notice, "Minimum notice (hours)", "Earliest a customer can book from now", notice),
        field(ids.days, "Book up to (days ahead)", null, days),
        field(ids.max, "Most bookings per day", null, max)),
      h("div.card-foot", h("span"), save)));
  }

  var GCAL_LOGO = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="3" stroke="#4285F4" stroke-width="2"/><path d="M3 10h18" stroke="#4285F4" stroke-width="2"/><circle cx="8" cy="15" r="1.5" fill="#34A853"/><circle cx="12" cy="15" r="1.5" fill="#FBBC05"/><circle cx="16" cy="15" r="1.5" fill="#EA4335"/><path d="M8 2v4M16 2v4" stroke="#4285F4" stroke-width="2" stroke-linecap="round"/></svg>';
  var GOOGLE_G = '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/><path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"/><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"/></svg>';

  function drawCalendars(panel, c, set) {
    var g = c.google || { calendars: [], limit: 1, mode: "order" };
    var cals = g.calendars, used = cals.filter(function (x) { return x.in_use; }).length;
    var ordinal = ["Primary", "2nd", "3rd"];

    function reload() { api("GET", "/api/admin/calendar").then(set).catch(function () {}); }
    function connect(e) {
      busy(e.currentTarget, api("GET", "/api/admin/calendar/google/connect").then(function (r) {
        if (r && r.url) window.location.href = r.url;
      }));
    }

    var head = h("div.card-head",
      h("div",
        h("h2.gcal-title", h("span", { html: GCAL_LOGO }), "Google calendars"),
        h("p.muted.small", "Bookings go straight into these calendars, and anything already in them blocks that time.")),
      h("span.meta-pill", cals.length + " of " + g.limit + " used"));

    var card = h("section.card.gcal-card", head);

    if (!g.supported) {
      card.appendChild(h("p.small.note-box", h("b", "Not available yet: "),
        "Google sign-in isn't set up on this server (GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)."));
    }

    // how bookings are shared between calendars (only matters with two or more)
    if (cals.length > 1) {
      var modes = [
        ["order", "Fill in order", "Each calendar is a separate team or crew. A booking goes into the primary calendar; if that time is taken, the next one, and so on. Two customers can book 8–9am when two calendars are free."],
        ["all", "Same booking in every calendar", "One team. A time is offered only when every calendar is free, and each booking is added to all of them."]
      ];
      card.appendChild(h("div.cal-modes", { role: "radiogroup", "aria-label": "How bookings use your calendars" }, modes.map(function (m) {
        var on = g.mode === m[0];
        return h("label.cal-mode" + (on ? ".on" : ""),
          h("input", { type: "radio", name: "cal-mode", value: m[0], checked: on, onchange: function () {
            api("PUT", "/api/admin/calendar", { calendar_mode: m[0] }).then(function (c2) { toast(m[1] + ": on"); set(c2); }).catch(fail);
          } }),
          h("div", h("b", m[1]), h("p.small.muted", m[2])));
      })));
    }

    // the calendars as cards, then a tile to add another (or, at the plan's limit, what an upgrade gives)
    var grid = h("ol.gcal-grid");
    cals.forEach(function (x, i) {
      var state = !x.connected ? h("span.badge.bad", "Reconnect")
        : x.error ? h("span.badge.bad", "Needs attention")
        : x.over_limit ? h("span.badge.warn", "Over your plan")
        : !x.enabled ? h("span.badge", "Off")
        : h("span.badge.ok", "In use");
      // a name the business chooses ("Mike's crew"); empty = the Google account's name. The email is shown, not edited.
      var nameIn = h("input.gcal-name", { type: "text", value: x.label, maxlength: 60, placeholder: x.default_label || "Name this calendar",
        title: "Rename: e.g. Mike's crew. Leave empty to use " + (x.default_label || "the account's name") + ".",
        "aria-label": "Name of the calendar for " + (x.email || "this account"),
        onkeydown: function (e) { if (e.key === "Enter") nameIn.blur(); if (e.key === "Escape") { nameIn.value = x.label; nameIn.blur(); } },
        onchange: function () {
          var v = nameIn.value.trim();
          api("PUT", "/api/admin/calendar/google/" + x.id, { label: v === x.default_label ? "" : v })
            .then(function (c2) { toast(v ? "Renamed to " + v : "Back to " + (x.default_label || "the account's name")); set(c2); }).catch(fail);
        } });
      function move(d) {
        var ids = cals.map(function (y) { return y.id; });
        ids.splice(i, 1); ids.splice(i + d, 0, x.id);
        api("POST", "/api/admin/calendar/google/order", { ids: ids }).then(function (c2) { toast("Order saved"); set(c2); }).catch(fail);
      }
      grid.appendChild(h("li.gcal-item" + (x.in_use ? "" : ".idle"),
        h("div.gcal-top",
          h("span.gcal-pos", h("b", String(i + 1)), ordinal[i] || (i + 1) + "th"),
          state, h("span.grow"),
          h("button.btn.sm.ghost.gcal-disc", { type: "button", "aria-label": "Disconnect " + x.label, onclick: function (e) {
            var c2;
            ask({ title: "Disconnect " + x.label + "?", tone: "danger", icon: "unlink", ok: "Disconnect",
              text: "New bookings won't go into " + (x.email ? "this Google calendar (" + x.email + ")" : "this Google calendar") + ", and its busy times stop blocking your slots.",
              note: "Bookings already in it stay there. You can connect it again any time.",
              action: function () { return api("POST", "/api/admin/calendar/google/" + x.id + "/disconnect").then(function (r) { c2 = r; }); }
            }).then(function (ok) { if (ok) { toast(x.label + " disconnected"); set(c2); } });
          } }, "Disconnect")),
        h("label.gcal-namebox", h("span.gcal-cap", "Name"), h("span.gcal-edit", nameIn, icon("edit", 14))),
        h("p.small.muted.gcal-email", { title: "The Google account this calendar belongs to" }, x.email || "Google account"),
        x.error ? h("p.small.bad-text.gcal-note", x.error) : null,
        x.over_limit && !x.error ? h("p.small.warn-text.gcal-note", "Your plan includes " + g.limit + ". This one isn't used until you remove one or upgrade.") : null,
        h("div.gcal-bottom",
          switchEl("On", x.enabled, function (e) {
            var on = e.target.checked;
            api("PUT", "/api/admin/calendar/google/" + x.id, { enabled: on }).then(function (c2) { toast(on ? x.label + " is on" : x.label + " is off"); set(c2); }).catch(fail);
          }),
          h("span.grow"),
          cals.length > 1 ? h("span.gcal-move",
            h("button.icon-btn", { type: "button", title: "Earlier in the order", "aria-label": "Move " + x.label + " earlier", disabled: i === 0, onclick: function () { move(-1); } }, icon("back", 16)),
            h("button.icon-btn", { type: "button", title: "Later in the order", "aria-label": "Move " + x.label + " later", disabled: i === cals.length - 1, onclick: function () { move(1); } }, icon("arrow", 16))) : null,
          !x.connected || x.error ? h("button.btn.sm.primary", { type: "button", onclick: connect }, "Reconnect") : null,
          x.connected ? h("button.btn.sm", { type: "button", onclick: function (e) {
            busy(e.currentTarget, api("POST", "/api/admin/calendar/google/" + x.id + "/test").then(function (r) { toast(r.message, !r.ok); if (!r.ok || x.error) reload(); }));
          } }, "Test") : null)));
    });
    if (g.can_add) {
      var left = g.limit - cals.length;
      grid.appendChild(h("li.gcal-add-item", h("button.gcal-add", { type: "button", onclick: connect },
        h("span.gcal-add-ic", { html: GOOGLE_G }),
        h("b", cals.length ? "Connect another calendar" : "Connect Google Calendar"),
        h("span.small.muted", cals.length
          ? left + " more on your plan · one per team or crew"
          : "Sign in with the Google account whose calendar you work from" + (g.limit > 1 ? ". You can add up to " + g.limit + "." : ".")))));
    } else if (g.supported && cals.length >= g.limit) {
      var up = g.upgrade;
      grid.appendChild(h("li.gcal-add-item", h("div.gcal-upsell",
        h("span.gcal-add-ic", icon("users", 20)),
        h("b", "A calendar for each crew"),
        h("p.small.muted", up
          ? "Your plan includes " + g.limit + " Google calendar" + (g.limit === 1 ? "" : "s") + ". " + up.name + " connects up to " + up.calendars
            + ", so bookings go to your first free crew, then the next."
          : "You're using all " + g.limit + " Google calendars on your plan. Need more? Get in touch and we'll add them."),
        up ? h("a.btn.sm.primary", { href: "#/billing" }, "See " + up.name)
           : h("a.btn.sm", { href: "mailto:hello@reyoz.com?subject=More%20Google%20calendars" }, "Ask for more"))));
    }
    if (cals.length || g.supported) card.appendChild(grid);

    var foot = h("div.gcal-foot");
    if (cals.length > 1 && g.mode === "order") {
      foot.appendChild(h("p.small.muted.gcal-example", "Example: the first 8–9am booking goes into " + cals[0].label
        + ", the next one at 8–9am into " + cals[1].label + ", and so on until every calendar is booked at that time."));
    }
    card.appendChild(foot);
    panel.appendChild(card);

    // other calendar apps: block busy times by iCal
    var icsId = uid();
    var ics = h("input", { id: icsId, type: "url", value: c.busy_ics_url || "", placeholder: "https://outlook.live.com/…/calendar.ics" });
    var save = h("button.btn.primary", { type: "submit" }, "Save");
    var check = h("button.btn", { type: "button", onclick: function (e) {
      busy(e.currentTarget, api("POST", "/api/admin/calendar/check").then(function (r) { toast(r.message, !r.events); }));
    } }, "Check connection");
    panel.appendChild(h("form.card", { onsubmit: function (e) {
      e.preventDefault();
      busy(save, api("PUT", "/api/admin/calendar", { busy_ics_url: ics.value }).then(function (c2) { toast("Calendar saved"); set(c2); }));
    } },
      h("div.card-head", h("div", h("h2", "Outlook, Apple or another calendar"),
        h("p.muted.small", "Paste its secret iCal address and its busy times block bookings for every calendar above.")),
        c.busy_ics_url ? h("span.badge.ok", "Connected") : h("span.badge", "Not connected")),
      h("div.field", h("label", { for: icsId }, "Secret iCal address",
        h("span.help", "Outlook: Settings → Calendar → Shared calendars → Publish → ICS link. "
          + "Apple: iCloud Calendar → Share → Public Calendar link.")), ics),
      h("div.card-foot", h("span"), h("div.row", c.busy_ics_url ? check : null, save))));

    // subscribed feed
    panel.appendChild(h("section.card",
      h("div.card-head", h("div", h("h2", "Your bookings feed"),
        h("p.muted.small", "Every booking, in any calendar app, through a private address you subscribe to once."))),
      h("div.row.feed-url", h("input", { type: "text", readonly: true, value: c.feed_url, "aria-label": "Your bookings calendar address",
        style: "flex:1;min-width:0", onfocus: function (e) { e.target.select(); } }),
        h("button.btn.sm.feed-copy", { type: "button", onclick: function (e) {
          var button = e.currentTarget;
          navigator.clipboard.writeText(c.feed_url).then(function () {
            button.replaceChildren(icon("check", 15), "Copied");
            setTimeout(function () { if (button.isConnected) button.replaceChildren(icon("copy", 15), "Copy"); }, 1500);
          }).catch(function () { toast("Select the address and copy it manually", true); });
        } }, icon("copy", 15), "Copy")),
      ((c.google || {}).calendars || []).some(function (x) { return x.in_use; })
        ? h("p.small.warn-text", { style: "margin:10px 0 0" }, "You've connected Google Calendar above, so bookings already go straight in. "
          + "Don't also subscribe to this address in Google Calendar, or every booking will show twice.") : null,
      feedHow("Google Calendar (on a computer; the phone app can't add one)", [
        "Copy the address above.",
        h("span", "Open ", h("a", { href: "https://calendar.google.com/calendar/u/0/r/settings/addbyurl", target: "_blank", rel: "noopener" }, "Google Calendar → Add calendar → From URL"),
          ". Or on calendar.google.com: in the left column, next to \"Other calendars\", press +, then \"From URL\"."),
        "Paste the address into \"URL of calendar\". Leave \"Make the calendar publicly accessible\" unticked.",
        "Press \"Add calendar\". It appears under \"Other calendars\", and on your phone too once it syncs.",
        "Google refreshes it every few hours, so a new booking can take a while to appear. You get each booking by email straight away."], true),
      feedHow("Outlook", [
        "Copy the address above.",
        "Outlook on the web: Calendar → Add calendar → Subscribe from web.",
        "Paste the address, give it a name (e.g. Bookings), then Import."]),
      feedHow("Apple Calendar", [
        "Copy the address above.",
        "On a Mac: File → New Calendar Subscription. On an iPhone: Settings → Calendar → Accounts → Add Account → Other → Add Subscribed Calendar.",
        "Paste the address, then Subscribe. Set \"Auto-refresh\" to every 15 minutes if it asks."]),
      h("p.small.muted", { style: "margin:10px 0 0" }, "Keep this address private: anyone with it can see your bookings.")));
  }

  function feedHow(title, steps, open) {
    return h("details.feed-how", { open: !!open }, h("summary", h("span", title), icon("down", 16)),
      h("ol.small", steps.map(function (st) { return h("li", st); })));
  }

  function loadBookings(list) {
    skFill(list, skBookings());
    api("GET", "/api/admin/bookings").then(function (data) {
      clear(list);
      if (!data.bookings.length) return list.appendChild(h("p.empty", "No upcoming bookings yet."));
      data.bookings.forEach(function (b) {
        var c = b.customer || {};
        var cancel = b.status === "confirmed" ? h("button.btn.sm.danger", { type: "button", onclick: function (e) {
          ask({ title: "Cancel this booking?", tone: "danger", icon: "calendarx", ok: "Cancel booking", cancel: "Keep it",
            text: (c.name || "This customer") + " · " + b.when,
            note: "The customer isn't told automatically. Let them know yourself.",
            action: function () { return api("POST", "/api/admin/bookings/" + b._id + "/cancel"); }
          }).then(function (ok) { if (ok) { toast("Booking cancelled"); loadBookings(list); } });
        } }, "Cancel") : null;
        var gBtnLabel = b.google_event_id ? "Open in Google Calendar" : "Add to Google Calendar";
        list.appendChild(h("article.card",
          h("div.spread", h("div", h("h3", b.when), h("p.muted.small", b.title + " · " + (c.name || "Customer"))),
            h("div.badges",
              (b.calendars || []).length ? h("span.badge.ok", b.calendars.join(", ")) : b.google_event_id ? h("span.badge.ok", "Google Calendar") : null,
              h("span", { class: "badge " + (b.status === "confirmed" ? "ok" : "bad") }, humanise(b.status)))),
          h("dl.kv", ["phone", "postcode", "address", "job"].filter(function (k) { return c[k]; }).map(function (k) {
            return [h("dt", humanise(k)), h("dd", k === "phone" ? h("a", { href: "tel:" + c[k] }, c[k]) : c[k])];
          })),
          h("div.row", { style: "margin-top:8px" },
            h("a.btn.sm", { href: b.google_link, target: "_blank", rel: "noopener" }, gBtnLabel),
            b.conversation_id ? h("a.btn.sm", { href: "#/conversations/" + b.conversation_id }, "See conversation") : null,
            cancel)));
      });
    }).catch(fail);
  }

  // ---------- Voice & tone ----------
  var VP_ICON = {
    play: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5.2 3.6v8.8a.6.6 0 0 0 .92.5l6.8-4.4a.6.6 0 0 0 0-1L6.12 3.1a.6.6 0 0 0-.92.5z" fill="currentColor"/></svg>',
    stop: '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="4.25" y="4.25" width="7.5" height="7.5" rx="1.5" fill="currentColor"/></svg>',
    check: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.8 8.4l2.7 2.7 5.7-6.2" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    mic: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 14.5a3.5 3.5 0 0 0 3.5-3.5V5.5a3.5 3.5 0 0 0-7 0V11a3.5 3.5 0 0 0 3.5 3.5zm6-3.5a6 6 0 0 1-12 0H4.5a7.5 7.5 0 0 0 6.75 7.46V21h1.5v-2.54A7.5 7.5 0 0 0 19.5 11H18z" fill="currentColor"/></svg>',
    spin: '<span class="vp-spin" aria-hidden="true"></span>'
  };
  // How the greeting sounds in each tone (shown under the tone cards; the real lines live on the server).
  var TONE_EXAMPLES = {
    friendly: "Hi, thanks for calling {biz}. How can I help today?",
    professional: "Good day, you're through to {biz}. How may I help?",
    calm: "Hello, thanks for calling {biz}. I'm here to help, so take your time.",
    upbeat: "Hi there, thanks for calling {biz}! What can I do for you today?"
  };
  var CLONE_TARGET = [30, 60], CLONE_MIN = 20, CLONE_MAX = 120;
  var cleanups = [];      // run on every route change (stop audio, release the microphone)

  function clock(s) { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2); }
  function speedText(x) { return (+x).toFixed(2) + "×"; }
  function speedWord(x) { return x < 0.975 ? "Slower" : x > 1.025 ? "Faster" : "Normal"; }
  function isCloneVoice(id) { return typeof id === "string" && (id === "clone" || id.indexOf("clone:") === 0); }
  function unavailable(e) { return e && (e.status === 404 || e.status === 405 || e.status === 501); }

  /** One audio element for the page: starting a sample stops the one before. Controls subscribe by key. */
  function samplePlayer(say) {
    var audio = new Audio(), cur = null, state = "idle", label = "", seq = 0, subs = [];
    function progress() { return audio.duration && isFinite(audio.duration) ? audio.currentTime / audio.duration : 0; }
    function emit() {
      subs = subs.filter(function (s) { if (s.el.isConnected) s.seen = true; return !(s.seen && !s.el.isConnected); });
      subs.forEach(function (s) { s.fn(s.key === cur ? state : "idle", s.key === cur ? progress() : 0, audio); });
    }
    function sub(key, el, fn) { subs.push({ key: key, el: el, fn: fn }); fn(key === cur ? state : "idle", key === cur ? progress() : 0, audio); }
    function stop() { seq++; audio.pause(); var was = cur; cur = null; state = "idle"; emit(); if (was) say(""); }
    function play(key, getUrl, what) {
      if (cur === key) return stop();
      stop(); cur = key; state = "loading"; label = what; emit(); say("Loading " + what + "…");
      var my = seq;
      Promise.resolve().then(getUrl).then(function (url) {
        if (my !== seq) return;
        audio.src = url;
        return audio.play().then(function () { if (my === seq) { state = "playing"; emit(); say("Playing " + label); } });
      }).catch(function (e) { if (my !== seq) return; cur = null; state = "idle"; emit(); say(""); fail(e); });
    }
    audio.addEventListener("timeupdate", emit);
    audio.addEventListener("ended", function () { cur = null; state = "idle"; emit(); say("Finished " + label); });
    /** Round play/stop button with a progress ring. */
    function button(key, what, getUrl, cls) {
      var last = null;
      var b = h("button", { type: "button", class: "vp-play" + (cls ? " " + cls : ""), onclick: function () { play(key, getUrl, what); } });
      sub(key, b, function (st, p) {
        b.style.setProperty("--p", Math.round(p * 1000) / 10 + "%");
        if (st === last) return;
        last = st; b.setAttribute("data-state", st);
        b.innerHTML = st === "playing" ? VP_ICON.stop : st === "loading" ? VP_ICON.spin : VP_ICON.play;
        b.setAttribute("aria-label", (st === "idle" ? "Play " : "Stop ") + what);
      });
      return b;
    }
    /** Small static waveform that fills in as the sample plays. */
    function wave(key) {
      var n = 36, bars = [], time = h("span.vp-wave-time", "");
      for (var i = 0; i < n; i++) {
        var x = i / n, env = Math.sin(Math.PI * Math.min(1, x * 1.15 + 0.04));
        var amp = env * (0.35 + 0.65 * Math.abs(Math.sin(i * 1.7) * 0.55 + Math.sin(i * 0.63 + 2) * 0.45));
        bars.push(h("i", { style: "height:" + Math.round(12 + amp * 88) + "%" }));
      }
      var el = h("span.vp-wave", { "aria-hidden": "true" }, h("span.vp-wave-bars", bars), time);
      sub(key, el, function (st, p, a) {
        el.setAttribute("data-state", st);
        var on = Math.round(p * n);
        bars.forEach(function (b, j) { b.className = j < on ? "on" : ""; });
        time.textContent = st === "playing" && a.duration && isFinite(a.duration) ? clock(a.currentTime) + " / " + clock(a.duration) : "";
      });
      return el;
    }
    return { play: play, stop: stop, button: button, wave: wave };
  }

  function viewAssistantCombined() {
    var root = h("div.asst-stack");
    var nameBox = h("div");
    var voiceBox = h("div.vp");
    var idnBox = h("div.asst-idn-sec");
    skFill(voiceBox, skVoice());
    root.appendChild(nameBox);
    root.appendChild(voiceBox);
    // Mount only when there are editable details; avoid an empty stack item.
    main.appendChild(root);

    var clone = api("GET", "/api/admin/voice/clone").catch(function (e) {
      return { status: unavailable(e) ? "unavailable" : "error", message: e.message };
    });
    var who = me ? null : refreshMe().catch(function () { return null; });
    var idnReq = api("GET", "/api/admin/identity");
    var voiceReq = api("GET", "/api/admin/voice");

    function renderIdentityParts(d) {
      clear(nameBox);
      clear(idnBox);
      idnBox.remove();
      var yours = d.yours || [];
      var nameCard = h("section.card.stack.asst-name-card", h("h2", { style: "margin-top:0" }, "Name"));
      if (d.can_edit_assistant_name) {
        var nameId = uid(), nameInput = h("input", { id: nameId, type: "text", maxlength: 40,
          value: d.assistant_name || "", placeholder: "The virtual assistant", autocomplete: "off" });
        var nameSave = h("button.btn.primary", { type: "submit", disabled: true }, "Save name");
        nameInput.addEventListener("input", function () { nameSave.disabled = nameInput.value === (d.assistant_name || ""); });
        nameInput.setAttribute("aria-label", "Name");
        var nameForm = h("form.stack", h("div.field", nameInput),
          h("div.row.end", nameSave));
        nameForm.addEventListener("submit", function (e) {
          e.preventDefault();
          busy(nameSave, api("PUT", "/api/admin/identity", { values: { assistant_name: nameInput.value } }).then(function (nd) {
            if (!main.contains(root)) return;
            renderIdentityParts(nd);
            voiceBox.dispatchEvent(new Event("assistant-name-changed"));
            refreshMe().catch(function () {});
            toast("Assistant name saved");
          }));
        });
        nameCard.appendChild(nameForm);
      } else {
        nameCard.appendChild(h("div", d.assistant_name || "The virtual assistant"));
      }
      nameBox.appendChild(nameCard);

      var otherYours = yours.filter(function (it) { return it.key !== "languages"; });
      if (otherYours.length) {
        root.appendChild(idnBox);
        var vals = {};
        var saveOther = h("button.btn.primary", { type: "button", disabled: true }, "Save changes");
        var note = h("span.small.muted", "No changes");
        idnBox.appendChild(h("section.card.stack", h("h2", { style: "margin-top:0" }, "Identity details"),
          otherYours.map(function (it) {
            var inp;
            if (it.choices && it.choices.length) {
              inp = h("select", { id: "idn-" + it.key }, it.choices.map(function (c) { return h("option", { value: c }, c); }));
              inp.value = it.value || it.default || it.choices[0];
              if (!it.value) vals[it.key] = inp.value;
            } else {
              inp = h("input", { type: "text", id: "idn-" + it.key, value: it.value || "", placeholder: it.default ? "Default: " + it.default : "", maxlength: 200 });
            }
            inp.addEventListener(it.choices && it.choices.length ? "change" : "input", function () {
              vals[it.key] = inp.value; saveOther.disabled = false; note.textContent = "Unsaved changes";
            });
            var lab = h("label", { for: "idn-" + it.key }, it.label,
              it.required ? h("span.req-badge" + (!it.value ? ".missing" : ""), !it.value ? "Required · missing" : "Required") : null,
              it.hint ? h("span.help", it.hint) : null);
            return h("div.field", lab, inp, h("p.small.muted", { style: "margin:6px 0 0" }, "Asked “" + it.example + "”, it says: “" + it.answer + "”"));
          }),
          h("div.row.end", note, saveOther)));
        saveOther.addEventListener("click", function () {
          var all = {}; otherYours.forEach(function (it) { all[it.key] = it.key in vals ? vals[it.key] : (it.value || ""); });
          busy(saveOther, api("PUT", "/api/admin/identity", { values: all }).then(function (nd) {
            toast("Saved. Your assistant will introduce itself this way.");
            renderIdentityParts(nd);
            refreshMe().catch(function () {});
          }));
        });
      }
    }

    idnReq.then(renderIdentityParts).catch(function (e) { clear(nameBox); clear(idnBox); fail(e); });
    Promise.all([voiceReq, clone, who]).then(function (r) {
      if (!main.contains(voiceBox)) return;
      renderVoice(voiceBox, r[0], r[1]);
    }).catch(function (e) { clear(voiceBox); fail(e); });
  }

  function viewVoice() {
    var box = h("div.vp");
    skFill(box, skVoice());
    main.appendChild(h("div", header("Voice & tone", "How your assistant sounds on calls and voice replies, and how it words what it says."), box));
    var clone = api("GET", "/api/admin/voice/clone").catch(function (e) {
      return { status: unavailable(e) ? "unavailable" : "error", message: e.message };
    });
    var who = me ? null : refreshMe().catch(function () { return null; });
    Promise.all([api("GET", "/api/admin/voice"), clone, who]).then(function (r) { renderVoice(box, r[0], r[1]); }).catch(fail);
  }

  function renderVoice(box, v, clone) {
    clear(box);
    var saved, pick;
    function setSaved(view) { v = view; saved = { voice: v.voice, speed: +v.speed, tone: v.tone }; }
    setSaved(v);
    pick = Object.assign({}, saved);
    function dirty() { return pick.voice !== saved.voice || Math.abs(pick.speed - saved.speed) > 0.001 || pick.tone !== saved.tone; }
    var biz = (me && (me.display_name || me.name)) || "your business";
    var live = h("p.sr-only", { "aria-live": "polite" });
    var player = samplePlayer(function (t) { live.textContent = t; });
    cleanups.push(player.stop);

    // ----- samples -----
    var previews = {}, previewGeneration = 0;
    function previewUrl(body) {
      var k = JSON.stringify(body) + (isCloneVoice(body.voice) ? ":" + (clone.id || "") : "");
      if (previews[k]) return previews[k].url;
      var generation = previewGeneration;
      return api("POST", "/api/admin/voice/preview", body).then(function (r) {
        if (generation === previewGeneration) previews[k] = r;
        return r.url;
      });
    }
    function cloneUrl() {
      return previewUrl({ voice: "clone", speed: pick.speed, tone: pick.tone });
    }
    function sampleFor(id) {
      return isCloneVoice(id) ? cloneUrl : function () { return previewUrl({ voice: id, speed: pick.speed, tone: pick.tone }); };
    }
    function info(id) {
      if (isCloneVoice(id)) return { name: "Your voice", meta: (clone.speaker_name ? clone.speaker_name + " · " : "") + "Recorded by you" };
      var x = v.voices.filter(function (y) { return y.id === id; })[0];
      return x ? { name: x.name, meta: x.accent + " · " + x.gender } : { name: id, meta: "" };
    }
    function toneLabel(id) { return (v.tones.filter(function (t) { return t.id === id; })[0] || { label: humanise(id) }).label; }

    // ----- current voice summary -----
    var sumName = h("h2.vp-sum-name"), sumMeta = h("p.vp-sum-meta"), sumTag = h("span.vp-tag.warn", { style: "visibility:hidden" }, "Not saved yet");
    var sumLine = h("p.vp-sum-line", { hidden: true }), jobNote = h("p.vp-job", { hidden: true, "aria-live": "polite" });
    var summary = h("section.vp-sum", { "aria-label": "Current voice" },
      h("div.vp-sum-main",
        h("p.vp-eyebrow", "Current voice", sumTag),
        sumName, sumMeta),
      h("div.vp-sum-play",
        player.button("current", "your greeting", function () {
          return isCloneVoice(pick.voice) ? cloneUrl() : previewUrl(pick);
        }, "lg"),
        h("div.vp-sum-wave", h("span.vp-sum-hint", "Hear your greeting"), player.wave("current"))),
      sumLine, jobNote);
    function drawSummary() {
      var i = info(pick.voice);
      sumName.textContent = i.name;
      sumMeta.textContent = [i.meta, toneLabel(pick.tone) + " tone"]
        .filter(Boolean).join("  ·  ");
      sumTag.style.visibility = dirty() ? "visible" : "hidden";
      var tone = v.tones.find(function (t) { return t.id === pick.tone; });
      var greeting = tone && tone.greeting;
      sumLine.hidden = !greeting || isCloneVoice(pick.voice);
      sumLine.textContent = greeting ? "“" + greeting + "”" : "";
    }

    // ----- re-recording job note -----
    var jobTimer = null;
    function trackJob() {
      if (jobTimer) { clearInterval(jobTimer); jobTimer = null; }
      jobNote.hidden = true;
    }

    // ----- section helper -----
    function section(title, about, extra) {
      var id = uid();
      return h("section.vp-section", { "aria-labelledby": id },
        h("div.vp-section-head", h("div", h("h2", { id: id }, title), about ? h("p", about) : null), extra || null));
    }
    function segmented(label, opts, get, set) {
      var name = uid();
      return h("div.vp-seg", { role: "radiogroup", "aria-label": label }, opts.map(function (o) {
        var id = uid();
        return [h("input.vp-seg-in", { type: "radio", id: id, name: name, checked: get() === o[0], onchange: function () { set(o[0]); } }),
          h("label", { for: id }, o[1])];
      }));
    }

    // ----- voice library -----
    var filt = { accent: "all", gender: "any" }, more = false, lib = h("div");
    function voiceRow(id, name, meta, current) {
      var on = isCloneVoice(id) ? isCloneVoice(pick.voice) : pick.voice === id, rid = uid();
      return h("div", { class: "vp-voice" + (on ? " on" : "") },
        h("input.vp-voice-in", { type: "radio", id: rid, name: "vp-voice", checked: on, onchange: function () {
          pick.voice = id;
          lib.querySelectorAll(".vp-voice").forEach(function (r) { r.classList.toggle("on", r.querySelector("input").checked); });
          changed();
        } }),
        h("label.vp-voice-label", { for: rid },
          h("span.vp-radio", { html: VP_ICON.check }),
          h("span.vp-voice-text",
            h("span.vp-voice-name", name, current ? h("span.vp-tag", "Current") : null),
            h("span.vp-voice-meta", meta))),
        player.button("v:" + id, name, sampleFor(id)));
    }
    function drawLibrary() {
      clear(lib);
      var match = v.voices.filter(function (x) {
        return (filt.accent === "all" || x.accent === filt.accent) && (filt.gender === "any" || x.gender === filt.gender);
      });
      var top = match.filter(function (x) { return x.recommended || x.id === pick.voice || x.id === saved.voice; });
      var rest = match.filter(function (x) { return top.indexOf(x) < 0; });
      var rows = [];
      if (clone.status === "ready") rows.push(voiceRow("clone", "Your voice", (clone.speaker_name || "Recorded by you") + " · Your own voice", isCloneVoice(saved.voice)));
      top.concat(more ? rest : []).forEach(function (x) {
        rows.push(voiceRow(x.id, x.name, x.accent + " · " + x.gender, x.id === saved.voice));
      });
      lib.appendChild(h("div.vp-voices", { role: "radiogroup", "aria-label": "Voice" }, rows));
      if (!match.length) lib.appendChild(h("p.vp-empty", "No voices match these filters."));
      if (rest.length) {
        lib.appendChild(h("button.vp-more", { type: "button", "aria-expanded": more ? "true" : "false", onclick: function () { more = !more; drawLibrary(); } },
          more ? "Show fewer voices" : "Show " + rest.length + " more voice" + (rest.length === 1 ? "" : "s")));
      }
    }
    var filters = h("div.vp-filters",
      segmented("Accent", [["all", "All"], ["British", "British"], ["American", "American"]],
        function () { return filt.accent; }, function (x) { filt.accent = x; drawLibrary(); }),
      segmented("Gender", [["any", "Any"], ["Female", "Female"], ["Male", "Male"]],
        function () { return filt.gender; }, function (x) { filt.gender = x; drawLibrary(); }));

    // ----- speed -----
    var lo = v.speed_range[0], hi = v.speed_range[1], sid = uid();
    var speedVal = h("output.vp-speed-val", { for: sid });
    var slider = h("input.vp-range", { id: sid, type: "range", min: lo, max: hi, step: 0.05, value: pick.speed,
      oninput: function (e) { player.stop(); pick.speed = +e.target.value; drawSpeed(); changed(); } });
    function pos(x) { var p = (x - lo) / (hi - lo) * 100; return "calc(" + p + "% + " + (10 - p * 0.2) + "px)"; }
    function stop(x, text, cls) {
      return h("button", { type: "button", class: "vp-stop" + (cls ? " " + cls : ""), style: cls ? null : "left:" + pos(x),
        onclick: function () { player.stop(); slider.value = x; pick.speed = x; drawSpeed(); changed(); } }, text);
    }
    function drawSpeed() {
      speedVal.textContent = speedText(pick.speed);
      slider.setAttribute("aria-valuetext", pick.speed.toFixed(2) + " times, " + speedWord(pick.speed).toLowerCase());
      slider.style.setProperty("--fill", ((pick.speed - lo) / (hi - lo) * 100) + "%");
    }
    var speedBox = h("div.vp-speed",
      h("div.vp-speed-track", h("label.sr-only", { for: sid }, "Speaking speed"), slider,
        h("div.vp-stops", stop(lo, "Slower", "first"), stop(1, "Normal"), stop(hi, "Faster", "last"))),
      speedVal);

    // ----- tone -----
    var toneName = uid();
    var tones = h("div.vp-tones", { role: "radiogroup", "aria-label": "Tone" }, v.tones.map(function (t) {
      var id = uid();
      return h("div.vp-tone-wrap",
        h("input.vp-tone-in", { type: "radio", id: id, name: toneName, checked: t.id === pick.tone, onchange: function () { pick.tone = t.id; changed(); } }),
        h("label.vp-tone", { for: id },
          h("span.vp-tone-head", h("span.vp-tone-name", t.label), h("span.vp-radio", { html: VP_ICON.check })),
          h("span.vp-tone-about", t.about),
          h("span.vp-tone-eg", "“" + (TONE_EXAMPLES[t.id] || "").replace("{biz}", biz) + "”")));
    }));

    // ----- save bar -----
    var discard = h("button.btn", { type: "button", onclick: function () {
      player.stop();
      pick = Object.assign({}, saved); slider.value = pick.speed;
      tones.querySelectorAll("input").forEach(function (r, i) { r.checked = v.tones[i].id === pick.tone; });
      drawLibrary(); drawSpeed(); changed();
    } }, "Discard");
    var saveBtn = h("button.btn.primary", { type: "button", onclick: function (e) {
      var body = {};
      ["voice", "speed", "tone"].forEach(function (k) { if (pick[k] !== saved[k]) body[k] = pick[k]; });
      busy(e.currentTarget, api("PUT", "/api/admin/voice", body).then(function (r) {
        setSaved(r); pick = Object.assign({}, saved); slider.value = pick.speed;
        drawLibrary(); drawSpeed(); changed();
        toast("Saved");
        if (r.job_id) trackJob(r.job_id);
      }));
    } }, "Save changes");
    var bar = h("div.vp-savebar", { style: "visibility:hidden", role: "region", "aria-label": "Unsaved changes" },
      h("p", "Unsaved changes"), h("div.vp-savebar-actions", discard, saveBtn));

    function changed() {
      drawSummary();
      bar.style.visibility = dirty() ? "visible" : "hidden";
      bar.inert = !dirty();
      bar.setAttribute("aria-hidden", String(!dirty()));
    }
    function nameChanged() {
      var generation = ++previewGeneration;
      previews = {};
      player.stop();
      api("GET", "/api/admin/voice").then(function (view) {
        if (generation !== previewGeneration || !box.isConnected) return;
        v.tones = view.tones;
        drawSummary();
      }).catch(fail);
    }
    box.addEventListener("assistant-name-changed", nameChanged);
    cleanups.push(function () { box.removeEventListener("assistant-name-changed", nameChanged); });

    // ----- your own voice (cloning) -----
    var cloneBox = h("div.vp-clone");
    var cs = { step: { unavailable: "unavailable", error: "error", none: "intro", processing: "processing", failed: "failed", ready: "ready" }[clone.status] || "intro",
      name: clone.speaker_name || "", script: null, take: null, error: null };
    var rec = null;
    function releaseMic() {
      if (!rec) return;
      if (rec.raf) cancelAnimationFrame(rec.raf);
      if (rec.mr && rec.mr.state !== "inactive") { rec.discard = true; try { rec.mr.stop(); } catch (e) { /* ignore */ } }
      if (rec.stream) rec.stream.getTracks().forEach(function (t) { t.stop(); });
      if (rec.ctx) rec.ctx.close().catch(function () {});
      rec = null;
    }
    function dropTake() { if (cs.take) URL.revokeObjectURL(cs.take.url); cs.take = null; }
    cleanups.push(function () { releaseMic(); dropTake(); });
    var canRecord = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
    var STEPS = ["Agree", "Record", "Check", "Ready"];
    var STEP_AT = { intro: 0, record: 1, upload: 2, processing: 2, failed: 2, rejected: 2, ready: 3 };

    function cloneFailed(e) {
      if (unavailable(e)) { cs.step = "unavailable"; drawClone(); return; }
      throw e;
    }
    function pollClone() {
      var t = setInterval(function () {
        api("GET", "/api/admin/voice/clone").then(function (c) {
          if (c.status === "processing") return;
          clearInterval(t); clone = c;
          cs.step = c.status === "ready" ? "ready" : c.status === "failed" ? "failed" : "intro";
          drawClone(); drawLibrary();
        }).catch(function (e) { if (unavailable(e)) { clearInterval(t); cs.step = "unavailable"; drawClone(); } });
      }, 2000);
      timers.push(t);
    }
    if (cs.step === "processing") pollClone();

    function newScript(btn) {
      var p = api("POST", "/api/admin/voice/clone/script", { speaker_name: cs.name }).then(function (r) {
        dropTake(); cs.script = r; cs.step = "record"; drawClone();
        var head = cloneBox.querySelector(".vp-script"); if (head) head.focus();
      }).catch(cloneFailed);
      return btn ? busy(btn, p) : p.catch(fail);
    }

    function stepper() {
      var at = STEP_AT[cs.step];
      return h("ol.vp-steps", { "aria-label": "Steps" }, STEPS.map(function (s, i) {
        var st = cs.step === "ready" || i < at ? "done" : i === at ? "now" : "";
        return h("li", { class: st, "aria-current": i === at && cs.step !== "ready" ? "step" : null },
          h("span.vp-step-n", { "aria-hidden": "true", html: st === "done" ? VP_ICON.check : String(i + 1) }), h("span", s));
      }));
    }
    var smallPrint = function () {
      return h("p.vp-fine", "Your cloned voice will sound like you, but not identical, and replies that aren't pre-recorded take a little longer.");
    };

    function drawIntro(body) {
      var nameId = uid(), consentId = uid();
      var nameIn = h("input", { id: nameId, type: "text", value: cs.name, autocomplete: "name", maxlength: 80, required: true, oninput: check });
      var consent = h("input", { id: consentId, type: "checkbox", required: true, onchange: check });
      var go = h("button.btn.primary", { type: "submit", disabled: true }, "Continue");
      function check() { go.disabled = !canRecord || !nameIn.value.trim() || !consent.checked; }
      body.appendChild(h("form.vp-intro", { onsubmit: function (e) {
        e.preventDefault(); cs.name = nameIn.value.trim(); newScript(go);
      } },
        h("div.vp-intro-cols",
          h("div",
            h("h3", "Before you start"),
            h("ul.vp-tips",
              h("li", h("b", "Only the person whose voice it is should record. "), "The reading includes a short sentence where you agree to it."),
              h("li", h("b", "Find a quiet room. "), "Close the window and turn off fans, radios and the TV. Soft furnishings help."),
              h("li", h("b", "Sit close to the microphone, "), "about a hand's width away, and read at your normal pace."),
              h("li", h("b", "It takes about a minute. "), "You can listen back before you send it."))),
          h("div.vp-intro-form",
            h("div.field", h("label", { for: nameId }, "Your full name", h("span.help", "You'll say it in the consent sentence.")), nameIn),
            h("label.vp-consent", { for: consentId }, consent,
              h("span", "This is my own voice and I agree to it being used by our virtual assistant.")),
            canRecord ? null : h("p.vp-note.bad", { role: "alert" }, "This browser can't record audio. Try the latest Chrome, Edge, Safari or Firefox."),
            h("div.vp-actions", go))),
        smallPrint()));
    }

    function scriptText(s) {
      var listed = s.words || s.random_words, m = /words are:?\s*([^.\n]+)/i.exec(s.text || "");
      if (!listed && m) listed = m[1].split(/,\s*|\s+and\s+/);
      var words = (listed || []).map(function (w) { return String(w).trim().toLowerCase(); }).filter(Boolean);
      if (!words.length) return s.text;
      return s.text.split(/(\s+)/).map(function (tok) {
        var bare = tok.replace(/[^\w'-]/g, "").toLowerCase();
        return bare && words.indexOf(bare) >= 0 ? h("mark", tok) : tok;
      });
    }

    function drawRecord(body) {
      var time = h("span.vp-rec-time", "0:00"), meter = h("i"), hint = h("span.vp-rec-hint", "Aim for " + clock(CLONE_TARGET[0]) + " to " + clock(CLONE_TARGET[1]));
      var err = h("div", { "aria-live": "assertive" });
      var recBtn = h("button.vp-rec", { type: "button", onclick: function () { rec && rec.mr ? stopRec() : startRec(); } },
        h("span.vp-rec-ic", { html: VP_ICON.mic }), h("span.vp-rec-label", "Start recording"));
      var panel = h("div.vp-rec-panel", recBtn,
        h("div.vp-rec-info", h("div.vp-rec-top", time, hint), h("span.vp-meter", { "aria-hidden": "true" }, meter)));
      var review = h("div.vp-review");
      body.appendChild(h("div.vp-read",
        h("div.vp-read-head", h("h3", "Read this out loud"),
          h("button.btn.ghost.sm", { type: "button", onclick: function (e) { releaseMic(); newScript(e.currentTarget); } }, "New paragraph")),
        h("p.vp-script", { tabindex: "-1" }, scriptText(cs.script)),
        h("p.vp-fine", "Read it all, including your name and the highlighted words, at your normal pace. Pauses are fine."),
        err, cs.take ? null : panel, review,
        h("div.vp-actions.left", h("button.btn.ghost.sm", { type: "button", onclick: function () { releaseMic(); dropTake(); cs.step = "intro"; drawClone(); } }, "Cancel"))));
      if (cs.take) drawReview();

      function setRecording(on) {
        recBtn.classList.toggle("on", on);
        recBtn.querySelector(".vp-rec-label").textContent = on ? "Stop" : "Start recording";
        recBtn.setAttribute("aria-label", on ? "Stop recording" : "Start recording");
      }
      function startRec() {
        clear(err); player.stop();
        navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true, channelCount: 1 } })
          .then(function (stream) {
            var type = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"].filter(function (t) {
              return MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(t);
            })[0];
            var mr = new MediaRecorder(stream, type ? { mimeType: type, audioBitsPerSecond: 128000 } : undefined);
            var chunks = [], t0 = performance.now(), mine = { stream: stream, mr: mr, t0: t0 };
            rec = mine;
            mr.ondataavailable = function (e) { if (e.data && e.data.size) chunks.push(e.data); };
            mr.onstop = function () {
              var secs = (performance.now() - t0) / 1000;
              if (mine.discard) return;
              releaseMic();
              var blob = new Blob(chunks, { type: mr.mimeType || type || "audio/webm" });
              dropTake(); cs.take = { blob: blob, url: URL.createObjectURL(blob), seconds: secs };
              panel.hidden = true; drawReview();
            };
            try {
              var AC = window.AudioContext || window.webkitAudioContext, ctx = new AC();
              var an = ctx.createAnalyser(); an.fftSize = 1024;
              ctx.createMediaStreamSource(stream).connect(an);
              rec.ctx = ctx; rec.an = an; rec.buf = new Float32Array(an.fftSize);
              if (ctx.state === "suspended") ctx.resume().catch(function () {});
            } catch (e) { /* level meter is optional */ }
            mr.start(250); setRecording(true);
            (function frame() {
              if (!rec || rec.mr !== mr) return;
              var secs = (performance.now() - t0) / 1000;
              time.textContent = clock(secs);
              hint.textContent = secs < CLONE_TARGET[0] ? "Aim for " + clock(CLONE_TARGET[0]) + " to " + clock(CLONE_TARGET[1])
                : secs <= CLONE_TARGET[1] ? "Good length. Stop when you've finished reading." : "That's plenty. Stop when you're done.";
              if (rec.an) {
                rec.an.getFloatTimeDomainData(rec.buf);
                var sum = 0; for (var i = 0; i < rec.buf.length; i++) sum += rec.buf[i] * rec.buf[i];
                var lvl = Math.min(1, Math.sqrt(Math.sqrt(sum / rec.buf.length)) * 1.6);
                meter.style.width = Math.round(lvl * 100) + "%";
                meter.className = lvl > 0.92 ? "hot" : "";
              }
              if (secs >= CLONE_MAX) return stopRec();
              rec.raf = requestAnimationFrame(frame);
            })();
          })
          .catch(function (e) {
            releaseMic();
            var msg = e && e.name === "NotAllowedError" ? "Microphone access is blocked. Allow the microphone for this site (look for the icon in your browser's address bar), then try again."
              : e && e.name === "NotFoundError" ? "We couldn't find a microphone. Plug one in or try another device."
                : "We couldn't start the microphone. " + ((e && e.message) || "");
            err.appendChild(h("p.vp-note.bad", { role: "alert" }, msg));
          });
      }
      function stopRec() {
        if (!rec || !rec.mr) return;
        if (rec.raf) cancelAnimationFrame(rec.raf);
        setRecording(false);
        rec.mr.stop();
      }
      function drawReview() {
        clear(review);
        var t = cs.take, short = t.seconds < CLONE_MIN;
        var send = h("button.btn.primary", { type: "button", disabled: short, onclick: function (e) { upload(e.currentTarget); } }, "Send recording");
        review.appendChild(h("div.vp-take",
          player.button("take", "your recording", function () { return t.url; }),
          h("div.vp-take-text", h("b", "Your recording"), h("span", clock(t.seconds) + (short ? " · too short, aim for at least " + clock(CLONE_TARGET[0])
            : t.seconds < CLONE_TARGET[0] ? " · a little short, but it should work" : " · good length"))),
          h("div.vp-take-actions",
            h("button.btn", { type: "button", onclick: function () { player.stop(); dropTake(); clear(review); panel.hidden = false; time.textContent = "0:00"; meter.style.width = "0"; startRec(); } }, "Record again"),
            send)));
      }
    }

    function upload(btn) {
      var t = cs.take, ext = /ogg/.test(t.blob.type) ? "ogg" : /mp4/.test(t.blob.type) ? "m4a" : /wav/.test(t.blob.type) ? "wav" : "webm";
      var form = new FormData();
      form.append("audio", t.blob, "reading." + ext);
      form.append("script_id", cs.script.script_id);
      form.append("speaker_name", cs.name);
      form.append("consent", "true");
      player.stop(); cs.step = "upload"; drawClone();
      apiForm("POST", "/api/admin/voice/clone", form).then(function (c) {
        dropTake(); clone = c;
        cs.step = c.status === "ready" ? "ready" : c.status === "processing" ? "processing" : "failed";
        if (cs.step === "processing") pollClone();
        drawClone(); drawLibrary();
      }).catch(function (e) {
        if (unavailable(e)) { cs.step = "unavailable"; drawClone(); return; }
        cs.step = "rejected"; cs.error = e.message; drawClone();
      });
    }

    function drawWorking(body, title, text) {
      body.appendChild(h("div.vp-working", { role: "status" },
        h("span.vp-spin.lg", { "aria-hidden": "true" }),
        h("div", h("b", title), h("p", text))));
    }

    function drawProblem(body, title, text) {
      body.appendChild(h("div.vp-problem", { role: "alert" }, h("b", title), h("p", text)));
      body.appendChild(h("div.vp-actions.left",
        h("button.btn.primary", { type: "button", onclick: function (e) { newScript(e.currentTarget); } }, "Try again"),
        h("button.btn.ghost", { type: "button", onclick: function () { dropTake(); cs.step = "intro"; drawClone(); } }, "Start over")));
    }

    function quality(q) {
      var s = q && typeof q.score === "number" ? q.score : null;
      if (s == null) return null;
      return s >= 0.8 ? ["Great", "ok"] : s >= 0.6 ? ["Good", "ok"] : ["Usable", "warn"];
    }

    function drawReady(body) {
      var inUse = isCloneVoice(saved.voice), q = quality(clone.quality), notes = (clone.quality || {}).notes || [];
      var use = h("button.btn.primary", { type: "button", onclick: function (e) {
        busy(e.currentTarget, api("PUT", "/api/admin/voice", { voice: "clone" }).then(function (r) {
          var keep = { speed: pick.speed, tone: pick.tone };
          setSaved(r); pick = Object.assign({}, saved, keep);
          drawLibrary(); changed(); drawClone();
          toast("Your assistant now uses your voice");
          if (r.job_id) trackJob(r.job_id);
        }));
      } }, "Use my voice");
      var del = h("button.btn.ghost.danger", { type: "button", onclick: function (e) {
        var r;
        ask({ title: "Delete your recorded voice?", tone: "danger", icon: "mic", ok: "Delete voice",
          text: "Your recordings and the voice made from them are removed, and your assistant goes back to a standard voice.",
          note: "This can't be undone. You'd need to record yourself again.",
          action: function () { return api("DELETE", "/api/admin/voice/clone").then(function () { return api("GET", "/api/admin/voice"); }).then(function (x) { r = x; }); }
        }).then(function (ok) { if (!ok) return;
          var wasClone = isCloneVoice(pick.voice);
          setSaved(r); if (wasClone) pick.voice = saved.voice;
          clone = { status: "none" }; cs.step = "intro";
          drawLibrary(); changed(); drawClone();
          toast("Your voice was deleted");
        });
      } }, "Delete my voice");
      body.appendChild(h("div.vp-ready",
        h("div.vp-ready-head",
          player.button("clone", "a sample of your voice", cloneUrl, "lg"),
          h("div.vp-ready-text",
            h("h3", "Your voice is ready", inUse ? h("span.vp-tag.ok", "In use") : null),
            h("p", [clone.speaker_name, clone.seconds ? clock(clone.seconds) + " recorded" : null, clone.created_at ? when(clone.created_at) : null].filter(Boolean).join(" · ")))),
        q ? h("div.vp-quality",
          h("p", "Recording quality: ", h("span", { class: "vp-tag " + q[1] }, q[0])),
          notes.length ? h("ul", notes.map(function (n) { return h("li", n); })) : null) : null,
        h("div.vp-actions.left",
          inUse ? null : use,
          h("button.btn", { type: "button", onclick: function () { cs.step = "intro"; drawClone(); } }, "Re-record"),
          del),
        smallPrint()));
    }

    function drawClone() {
      clear(cloneBox);
      if (cs.step === "unavailable") {
        cloneBox.appendChild(h("div.vp-soon", h("span.vp-tag", "Coming soon"),
          h("p", "Recording your own voice for the assistant will be available here shortly.")));
        return;
      }
      if (cs.step === "error") {
        cloneBox.appendChild(h("div.vp-problem", h("b", "We couldn't load your voice recording."), h("p", clone.message || "")));
        cloneBox.appendChild(h("div.vp-actions.left", h("button.btn", { type: "button", onclick: function (e) {
          busy(e.currentTarget, api("GET", "/api/admin/voice/clone").then(function (c) {
            clone = c; cs.step = { none: "intro", processing: "processing", failed: "failed", ready: "ready" }[c.status] || "intro";
            if (cs.step === "processing") pollClone();
            drawClone(); drawLibrary();
          }).catch(cloneFailed));
        } }, "Try again")));
        return;
      }
      if (cs.step !== "ready") cloneBox.appendChild(stepper());
      var body = h("div.vp-clone-body");
      cloneBox.appendChild(body);
      if (cs.step === "intro") drawIntro(body);
      else if (cs.step === "record") drawRecord(body);
      else if (cs.step === "upload") drawWorking(body, "Sending your recording…", "This takes a few seconds.");
      else if (cs.step === "processing") drawWorking(body, "Building your voice", "Checking your reading and building the voice. This usually takes under a minute. You can leave this page; we'll keep going.");
      else if (cs.step === "rejected") drawProblem(body, "We couldn't use that recording", cs.error || "Please try again.");
      else if (cs.step === "failed") drawProblem(body, "We couldn't build your voice", clone.message || "Please record again.");
      else if (cs.step === "ready") drawReady(body);
    }

    // ----- assemble -----
    var voiceSec = section("Voice", "Choose who answers. Press play to hear your greeting in that voice.");
    voiceSec.appendChild(filters); voiceSec.appendChild(lib);
    summary.appendChild(h("div.vp-sum-speed", h("h3", "Speaking speed"),
      h("p.small.muted", "A little slower often sounds calmer on the phone."), speedBox));
    var toneSec = section("Tone", "How the assistant words its own lines, like the greeting. Your approved answers are never reworded.");
    toneSec.appendChild(tones);
    var cloneSec = section("Your own voice", "Record yourself reading a short paragraph, and your assistant can answer in your voice.");
    cloneSec.appendChild(cloneBox);
    box.appendChild(summary);
    var cloneOff = clone.status === "disabled" || v.clone_enabled === false;   // voice cloning is switched off for now
    box.appendChild(voiceSec); box.appendChild(toneSec);
    if (!cloneOff) box.appendChild(cloneSec);
    box.appendChild(bar); box.appendChild(live);
    changed(); drawLibrary(); drawSpeed(); if (!cloneOff) drawClone();

    // pick up a re-recording that's still running from an earlier save
    api("GET", "/api/admin/jobs").then(function (d) {
      var j = (d.jobs || []).filter(function (x) { return x.kind === "audio"; })[0];
      if (j && (j.status === "queued" || j.status === "running") && !jobTimer) trackJob(j._id);
    }).catch(function () {});
  }

  // ---------- Security ----------
  var EVENT_KINDS = { origin_blocked: "Blocked: not one of your websites", rate_limited: "Slowed down: too many requests",
    daily_cap: "Daily limit reached", bad_session: "Refused: request didn't come through your chat window",
    debounced: "Debounced: rapid-fire requests slowed down", ip_credit_cap: "Credit protection: single IP limit reached" };

  function viewSecurity() {
    var box = h("div");
    main.appendChild(h("div", header("Security", "Choose how much your assistant can be used, so nobody can misuse it. The websites it works on are on the Install tab."), box));
    skFill(box, skSecurity());
    api("GET", "/api/admin/security").then(function (s) { renderSecurity(box, s); }).catch(fail);
  }

  /** Websites allowed to use your assistant (owner only): the list, add one, subdomains, localhost.
   *  s: GET /api/admin/security; saving draws it again in its place. */
  function allowedSitesCard(s) {
    var wrap = h("div");
    function draw(s) {
      clear(wrap);
      var domains = (s.domains || []).filter(function (d) { return d.indexOf("www.") !== 0; });
      var list = h("ul.sec-list");
      var add = h("input", { type: "text", placeholder: "www.yourwebsite.co.uk", "aria-label": "Add a website" });
      var flags = { allow_subdomains: !!s.allow_subdomains, allow_localhost: !!s.allow_localhost };
      function save(body, msg) {
        return api("PUT", "/api/admin/security", body).then(function (s2) { toast(msg || "Saved"); draw(s2); });
      }
      function drawList() {
        clear(list);
        domains.forEach(function (d, i) {
          list.appendChild(h("li.sec-row.domain", h("div", h("b", d), h("span.small.muted", " and www." + d)),
            h("button.btn.sm.danger", { type: "button", disabled: domains.length === 1, onclick: function (e) {
              var next = domains.slice(0, i).concat(domains.slice(i + 1));
              busy(e.currentTarget, save({ domains: next }, "Removed " + d));
            } }, "Remove")));
        });
      }
      drawList();
      wrap.appendChild(h("div.sites",
        list,
        h("form.sec-add", { onsubmit: function (e) {
          e.preventDefault();
          if (!add.value.trim()) return;
          busy(e.submitter || add, save({ domains: domains.concat([add.value.trim()]) }, "Website added"));
        } }, add, h("button.btn", { type: "submit" }, "Add website")),
        h("div.sec-opts",
          switchEl("Also allow subdomains (e.g. shop.yourwebsite.co.uk)", flags.allow_subdomains, function (e) {
            save({ allow_subdomains: e.target.checked });
          }),
          // only where the server allows testing on localhost (development); never in production
          s.localhost_testing ? switchEl("Allow testing on localhost" + (s.dev_mode ? "" : " (turn off when you're live)"), flags.allow_localhost, function (e) {
            save({ allow_localhost: e.target.checked });
          }) : null)));
    }
    draw(s);
    return wrap;
  }

  function renderSecurity(box, s) {
    clear(box);
    var domains = (s.domains || []).filter(function (d) { return d.indexOf("www.") !== 0; });
    function save(body, msg) {
      return api("PUT", "/api/admin/security", body).then(function (s2) { toast(msg || "Saved"); renderSecurity(box, s2); });
    }

    var ids = { msg: uid(), min: uid(), calls: uid(), ipMsg: uid(), ipMin: uid() };
    var msgs = h("input", { id: ids.msg, type: "number", min: 10, max: 200000, value: s.daily_messages });
    var mins = h("input", { id: ids.min, type: "number", min: 0, max: 20000, value: s.daily_call_minutes });
    var atOnce = h("input", { id: ids.calls, type: "number", min: 1, max: 50, value: s.calls_at_once });
    var ipMsgs = h("input", { id: ids.ipMsg, type: "number", min: 5, max: 5000, value: s.ip_daily_messages || 50 });
    var ipMins = h("input", { id: ids.ipMin, type: "number", min: 1, max: 1000, value: s.ip_daily_call_minutes || 10 });
    var saveLimits = h("button.btn.primary", { type: "submit" }, "Save limits");


    function meter(label, used, limit) {
      var pct = limit ? Math.min(100, Math.round((used || 0) / limit * 100)) : 0;
      return h("div.meter", h("div.spread", h("span.small", label), h("span.small.muted", (used || 0).toLocaleString() + " of " + (limit || 0).toLocaleString())),
        h("div.bar" + (pct >= 90 ? ".hot" : ""), h("i", { style: "width:" + Math.max(pct, used ? 2 : 0) + "%" })));
    }
    function limitField(id, label, unit, input) {
      return h("div.field", h("label", { for: id }, label), h("div.unit-input", input, h("span.unit", unit)));
    }
    box.appendChild(h("form.card.sec-card", { onsubmit: function (e) {
      e.preventDefault();
      busy(saveLimits, save({
        daily_messages: +msgs.value, daily_call_minutes: +mins.value, calls_at_once: +atOnce.value,
        ip_daily_messages: +ipMsgs.value, ip_daily_call_minutes: +ipMins.value
      }, "Limits saved"));
    } },
      h("div.card-head", h("div", h("h2", "Usage limits & credit protection"),
        h("p.muted.small", "Daily caps and per-visitor IP limits prevent bot attacks and DDoS floods from exhausting your business's credit pool."))),
      h("div.sec-meters", meter("Messages today", s.usage_today.messages, s.daily_messages),
        meter("Call minutes today", s.usage_today.call_minutes, s.daily_call_minutes)),
      h("div.sec-limits",
        limitField(ids.msg, "Messages per day", "messages", msgs),
        limitField(ids.min, "Call minutes per day", "minutes", mins),
        limitField(ids.calls, "Calls at the same time", "calls", atOnce),
        limitField(ids.ipMsg, "Max messages per visitor/IP daily", "messages/IP", ipMsgs),
        limitField(ids.ipMin, "Max call minutes per visitor/IP daily", "minutes/IP", ipMins)),
      h("p.small.muted", { style: "margin:0" }, "Credit guard: Visitor IP limits protect your pool of credits against single-IP script floods. Rapid bursts are automatically throttled and debounced."),
      h("div.card-foot", h("span"), saveLimits)));

    var events = s.events || [];
    box.appendChild(h("section.card.sec-card",
      h("div.card-head", h("div", h("h2", "Blocked and limited requests"), h("p.muted.small", "The last 7 days."))),
      events.length ? h("ul.sec-list", events.map(function (ev) {
        var allow = ev.kind === "origin_blocked" && ev.detail && ev.detail !== "(none)" && ev.detail !== "localhost" && ev.detail !== "127.0.0.1"
          ? h("button.btn.sm", { type: "button", onclick: function (e) {
              var b = e.currentTarget;
              ask({ title: "Allow " + ev.detail + "?", icon: "shield", ok: "Allow it",
                text: "Your assistant will work on " + ev.detail + ", the same as on your own website.",
                note: "Only do this if it's your website. Anyone else could run up your usage."
              }).then(function (ok) { if (ok) busy(b, save({ domains: domains.concat([ev.detail]) }, ev.detail + " allowed")); });
            } }, "This is my website: allow it") : null;
        return h("li.sec-row", h("div", h("b", EVENT_KINDS[ev.kind] || humanise(ev.kind)),
          h("div.small.muted", (ev.detail || "") + " · " + ev.count + (ev.count === 1 ? " time" : " times") + " · last " + when(ev.last_at))), allow);
      })) : h("p.sec-ok", icon("check", 16), "Nothing blocked. All good.")));
  }

  // ---------- Calls ----------
  var END_REASONS = { hangup: "Caller hung up", goodbye: "Said goodbye", forward: "Passed to the team", silence: "No response",
    max_duration: "Time limit", busy: "Lines busy", error: "Connection problem", disconnect: "Connection dropped" };
  var CALL_OUTCOME = { booked: ["Booked", "ok"], lead: ["Lead", "ok"], forwarded: ["Forwarded", "violet"] };
  function mmss(s) { s = Math.max(0, s || 0); return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2); }

  function viewCalls() {
    var calls = [], serverCounts = null, hasMore = false, loadErr = null, moreErr = null;
    var tab = "all", query = "", openId = null, reqSeq = 0, inflight = false, moreInflight = false;
    var page = 1, pageSize = 25;
    var nextCursor = null, moreObserver = null;
    cleanups.push(function () { if (moreObserver) moreObserver.disconnect(); });
    var kpiBox = h("div"), tabsBox = h("div"), tableBox = h("div");
    var dateCtrl = dateRangeControl({ onChange: function () { load(true); } });
    main.appendChild(h("div",
      header("Calls", "Every live call made with the Call button on your website, newest first."),
      skFill(kpiBox, skKpis(4, true)),
      h("div.card.table-card", h("div.toolbar", skFill(tabsBox, skTabs(5)),
        h("div.tb-row", searchBox("Search caller, phone or what they said", function (q) { page = 1; query = q; draw(); }), dateCtrl.el)),
        skFill(tableBox, skTable(6)))));
    function outcomeOf(c) { return CALL_OUTCOME[c.outcome] ? c.outcome : "other"; }
    function load(reset) {
      if (!main.contains(tableBox)) return;
      if (!reset && inflight) return;
      var seq = ++reqSeq;
      inflight = true;
      loadErr = null;
      if (reset) { moreInflight = false; moreErr = null; nextCursor = null; }
      var qp = dateCtrl.queryParams();
      var lim = !reset && calls.length > 200 ? Math.min(2000, calls.length) : 200;
      var url = "/api/admin/calls?limit=" + lim + (qp ? "&" + qp : "");
      api("GET", url).then(function (d) {
        if (seq !== reqSeq || !main.contains(tableBox)) return;
        calls = d.calls || [];
        serverCounts = d.counts || null;
        hasMore = Boolean(d.has_more);
        nextCursor = d.next_cursor || null;
        inflight = false;
        draw();
        if (calls.some(function (c) { return c.live; })) {
          if (!timers.length) timers.push(setInterval(function () { if (!document.hidden) load(false); }, 5000));
        } else {
          timers.forEach(clearInterval); timers = [];
        }
      }).catch(function (e) {
        if (seq !== reqSeq || !main.contains(tableBox)) return;
        loadErr = e;
        inflight = false;
        draw();
      });
    }
    function loadMore() {
      if (moreInflight || inflight || !hasMore || !nextCursor || !main.contains(tableBox)) return;
      var seq = reqSeq, qp = dateCtrl.queryParams();
      var url = "/api/admin/calls?limit=200&before_at=" + encodeURIComponent(nextCursor.before_at)
        + "&before_id=" + encodeURIComponent(nextCursor.before_id) + (qp ? "&" + qp : "");
      moreInflight = true;
      moreErr = null;
      draw();
      api("GET", url).then(function (d) {
        if (seq !== reqSeq || !main.contains(tableBox)) return;
        var seen = {};
        calls.forEach(function (x) { seen[x._id] = true; });
        var added = (d.calls || []).filter(function (x) { return !seen[x._id]; });
        calls = calls.concat(added);
        serverCounts = d.counts || serverCounts;
        hasMore = Boolean(d.has_more && (d.calls || []).length);
        nextCursor = d.next_cursor || null;
        moreInflight = false;
        draw();
      }).catch(function (e) {
        if (seq !== reqSeq || !main.contains(tableBox)) return;
        moreInflight = false;
        moreErr = e || new Error("Couldn't load older calls.");
        draw();
      });
    }
    function draw() {
      if (moreObserver) { moreObserver.disconnect(); moreObserver = null; }
      var sc = (!hasMore || !serverCounts) ? null : serverCounts;
      var totalCalls = sc ? sc.total : calls.length;
      var liveCalls = sc ? sc.live : calls.filter(function (c) { return c.live; }).length;
      var leadsFromCalls = sc ? sc.leads_from_calls : calls.filter(function (c) { return c.outcome === "lead" || c.outcome === "booked"; }).length;
      var bookedCalls = sc ? sc.booked : calls.filter(function (c) { return c.outcome === "booked"; }).length;
      var talk = sc ? sc.talk_seconds : calls.reduce(function (n, c) { return n + (c.duration_s || 0); }, 0);
      var endedCount = sc ? sc.ended : calls.filter(function (c) { return !c.live; }).length;
      clear(kpiBox).appendChild(kpiRow([
        ["Calls", totalCalls, "phone", liveCalls ? liveCalls + " live now" : "answered by your assistant"],
        ["Leads from calls", leadsFromCalls, "lead",
          totalCalls ? Math.round(leadsFromCalls / totalCalls * 100) + "% of calls" : "—"],
        ["Booked", bookedCalls, "cal", "appointments"],
        ["Talk time", mmss(talk), "clock", endedCount ? "avg " + mmss(Math.round(talk / endedCount)) + " per call" : "—"]
      ]));
      var n = function (k) {
        return sc && sc.by_outcome ? (sc.by_outcome[k] || 0) : calls.filter(function (c) { return outcomeOf(c) === k; }).length;
      };
      clear(tabsBox).appendChild(filterTabs([["all", "All", totalCalls], ["lead", "Leads", n("lead")], ["booked", "Booked", n("booked")],
        ["forwarded", "Forwarded", n("forwarded")], ["other", "No outcome", n("other")]], tab, function (t) { page = 1; tab = t; draw(); }));
      var rows = calls.filter(function (c) {
        var hay = [c.caller, c.phone, c.first_question, c.summary].join(" ").toLowerCase();
        return (tab === "all" || outcomeOf(c) === tab) && (!query || hay.indexOf(query) !== -1);
      });
      clear(tableBox);
      if (loadErr) {
        tableBox.appendChild(emptyState("alert", "Couldn't load calls", (loadErr && loadErr.message) || "Please try again.",
          h("button.btn.sm.primary", { type: "button", onclick: function () { load(true); } }, "Try again")));
        return;
      }
      if (!rows.length) {
        if (calls.length && hasMore) {
          if (moreErr) {
            tableBox.appendChild(emptyState("alert", "Couldn't load older calls",
              (moreErr && moreErr.message) || "Please try again.",
              h("button.btn.sm.primary", { type: "button", onclick: loadMore }, "Retry")));
          } else {
            tableBox.appendChild(emptyState("search", "No matches in " + calls.length + " loaded calls",
              "Older calls haven't been loaded yet (" + totalCalls + " total in this range).",
              h("span.small.muted", moreInflight ? "Loading older calls…" : "Loading older calls…")));
            if (!moreInflight && nextCursor) setTimeout(loadMore, 0);
          }
        } else if (!calls.length && dateCtrl.isActive()) {
          tableBox.appendChild(emptyState("cal", "No calls in this date range",
            "No calls were recorded for " + dateCtrl.label() + ".",
            h("button.btn.sm", { type: "button", onclick: function () { dateCtrl.reset(); } }, "Show all time")));
        } else {
          tableBox.appendChild(calls.length ? emptyState("search", "No calls match", "Try another filter or search.")
            : emptyState("phone", "No calls yet", "When a visitor presses Call on your website, the call and its transcript show up here.",
              h("a.btn.sm", { href: "#/test" }, "Try a call in the playground")));
        }
        return;
      }
      var pages = Math.max(1, Math.ceil(rows.length / pageSize));
      page = Math.min(page, pages);
      var visibleRows = rows.slice((page - 1) * pageSize, page * pageSize);
      tableBox.appendChild(h("div.table-wrap", h("table.dt",
        h("thead", h("tr", h("th", "Caller"), h("th", "What they asked"), h("th", "Outcome"), h("th", "Length"), h("th", "Ended"), h("th", "When"))),
        h("tbody", visibleRows.map(function (c) {
          var o = CALL_OUTCOME[c.outcome];
          return h("tr", { tabindex: "0", class: c._id === openId ? "on" : "", onclick: function () { openCall(c); }, onkeydown: function (e) { if (e.key === "Enter") openCall(c); } },
            h("td", h("div.cell-person", avatarEl(c.caller), h("div", h("b", c.caller || "Unknown caller"),
              c.phone ? h("span.small.muted", c.phone) : h("span.small.muted", "No number given")))),
            h("td.cell-job", h("div.clamp1", c.first_question ? "“" + c.first_question + "”" : h("span.muted", "—"))),
            h("td", c.live ? h("span.path-pill.live", "Live now") : o ? h("span.status-pill." + o[1], o[0]) : h("span.status-pill.muted", humanise(c.outcome || "none"))),
            h("td.nowrap.num", c.live ? "—" : mmss(c.duration_s)),
            h("td.small.muted", END_REASONS[c.end_reason] || humanise(c.end_reason || "—")),
            h("td.nowrap", h("span", { title: when(c.started_at) }, ago(c.started_at))));
        })))));
      tableBox.appendChild(h("div.table-more.pagination", { role: "navigation", "aria-label": "Calls pages" },
        h("button.btn.sm", { type: "button", disabled: page <= 1, onclick: function () { page -= 1; draw(); } }, "Previous"),
        h("span.small.muted", "Page " + page + " of " + pages),
        h("button.btn.sm", { type: "button", disabled: page >= pages, onclick: function () { page += 1; draw(); } }, "Next")));
      if (hasMore) {
        var more = h("div.table-more", { role: "status", "aria-live": "polite" },
          moreErr
            ? h("span.small.bad-text", (moreErr && moreErr.message) || "Couldn't load older calls.")
            : moreInflight ? h("span.row.small.muted", h("span.vp-spin", { "aria-hidden": "true" }), "Loading older calls…")
              : h("span.small.muted", "Showing " + calls.length + " of " + totalCalls + " calls"),
          moreErr ? h("button.btn.sm", { type: "button", onclick: loadMore }, "Retry") : null);
        tableBox.appendChild(more);
        if (!moreErr && !moreInflight && nextCursor && window.IntersectionObserver) {
          moreObserver = new IntersectionObserver(function (entries) {
            if (entries[0].isIntersecting) loadMore();
          }, { rootMargin: "400px" });
          moreObserver.observe(more);
        } else if (!moreErr && !moreInflight && nextCursor) {
          more.appendChild(h("button.btn.sm", { type: "button", onclick: loadMore }, "Load more"));
        }
      } else if (calls.length) {
        tableBox.appendChild(h("div.table-more", { role: "status" }, "All calls loaded"));
      }
    }
    function openCall(c) {
      openId = c._id;
      var o = CALL_OUTCOME[c.outcome];
      var d = drawer(h("div.dr-title", avatarEl(c.caller, "lg"), h("div", h("h2", c.caller || "Unknown caller"),
        h("div.row", c.live ? h("span.path-pill.live", "Live now") : o ? h("span.status-pill." + o[1], o[0]) : null,
          h("span.muted.small", dayAndTime(c.started_at))))));
      var b = d.body;
      if (c.phone) b.appendChild(h("div.dr-section", h("div.quick", h("a.btn.primary", { href: "tel:" + c.phone }, icon("phone", 15), "Call back"),
        h("a.btn", { href: "sms:" + c.phone }, icon("chat", 15), "Text"))));
      b.appendChild(h("div.dr-section", h("div.stat-grid",
        [["Length", c.live ? "In progress" : mmss(c.duration_s)], ["Turns", c.turns || 0], ["Ended", END_REASONS[c.end_reason] || humanise(c.end_reason || "—")],
         ["Phone", c.phone]].filter(function (s) { return s[1] != null && s[1] !== ""; }).map(function (s) { return h("div", h("span.muted.small", s[0]), h("b", String(s[1]))); }))));
      if ((c.recordings || []).length) b.appendChild(h("div.dr-section", h("h3", "Recording"),
        c.recordings.map(function (r, i) {
          return h("div.stack", c.recordings.length > 1 ? h("span.small.muted", "Part " + (i + 1)) : null,
            h("audio", { controls: true, preload: "none", src: r.url, style: "width:100%" }),
            h("span.small.muted", "Caller on the left, your assistant on the right · " + mmss(Math.round(r.seconds || 0))));
        })));
      if (c.summary) b.appendChild(h("div.dr-section", h("h3", "Summary"), h("p.lead-summary", c.summary)));
      b.appendChild(h("div.dr-section", h("div.spread", h("h3", "Transcript"), h("a.small", { href: "#/conversations/" + c.conversation_id }, "Open conversation")),
        transcriptEl(c.transcript, { who: c.caller || "Caller" })));
      draw();
    }
    load();
  }

  // ---------- Conversations ----------
  function viewConversations(args) {
    var convs = [], query = "", sortBy = "all", currentId = args[0] || null, requestSeq = 0, searchTimer = null, initialized = false;
    var page = 1, PAGE_SIZE = 20;
    var listBox = h("div.ib-list", { role: "list" }), pager = h("div.ib-pager", { hidden: true }), detail = h("section.ib-detail", { "aria-label": "Conversation" });
    function applyFilter(value) { fSel.value = sortBy = value; page = 1; refresh(true); }
    var fSel = h("select", { id: "conversation-sort", "aria-label": "Sort and filter conversations", "data-select-only": "", onchange: function () { applyFilter(fSel.value); } },
      [["all", "All conversations"], ["needs_response", "Needs response"], ["longest_waiting", "Longest waiting"],
       ["recently_responded", "Recently responded"], ["newest", "Newest first"], ["oldest", "Oldest first"]].map(function (o) {
        return h("option", { value: o[0] }, o[1]);
      }));
    function listUrl() { return "/api/admin/conversations?sort_by=" + sortBy + "&q=" + encodeURIComponent(query); }
    var waitingText = h("span");
    var waiting = h("button.ib-live-h", { type: "button", hidden: true, onclick: function () { applyFilter("needs_response"); } },
      h("span.live-pulse", { "aria-hidden": "true" }), waitingText);
    var shell = h("div.inbox" + (currentId ? ".show-detail" : ""),
      h("aside.ib-side", h("div.ib-tools", searchBox("Search messages", function (q) {
        query = q; page = 1; requestSeq++; clearTimeout(searchTimer);
        searchTimer = setTimeout(function () { refresh(true); }, 250);
      }), h("div.tb-select", fSel)),
        waiting, skFill(listBox, skInboxList(7)), pager),
      currentId || window.innerWidth > 900 ? skFill(detail, skTranscript()) : detail);
    main.appendChild(h("div.inbox-page", header("Conversations", "Every chat and call with your customers."), shell));

    function drawList() {
      var scroll = listBox.scrollTop;
      clear(listBox);
      var total = convs.length, totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
      if (page > totalPages) page = totalPages;
      if (page < 1) page = 1;
      var start = (page - 1) * PAGE_SIZE;
      var rows = convs.slice(start, start + PAGE_SIZE);
      if (!rows.length) {
        pager.hidden = true;
        listBox.appendChild((query || sortBy !== "all") ? emptyState("search", "No matches", "Try another search or filter.")
          : emptyState("chat", "No conversations yet", "Chats and calls with your customers show up here.", h("a.btn.sm", { href: "#/test" }, "Try it in the playground")));
        return;
      }
      clear(pager);
      if (total > PAGE_SIZE) {
        pager.hidden = false;
        pager.appendChild(h("span.small.muted", (start + 1) + "–" + Math.min(start + PAGE_SIZE, total) + " of " + total));
        pager.appendChild(h("div.row",
          h("button.btn.sm.ghost", { type: "button", disabled: page <= 1, onclick: function () { if (page > 1) { page--; drawList(); listBox.scrollTop = 0; } } }, "Prev"),
          h("button.btn.sm.ghost", { type: "button", disabled: page >= totalPages, onclick: function () { if (page < totalPages) { page++; drawList(); listBox.scrollTop = 0; } } }, "Next")));
      } else {
        pager.hidden = true;
      }
      rows.forEach(function (c) {
        var handed = me && me.conversation_diagnostics ? (c.paths || {}).fallback || 0 : 0;
        listBox.appendChild(h("button.ib-item", { type: "button", role: "listitem", "data-conversation-id": c._id, "aria-current": String(c._id === currentId), onclick: function () { openConv(c._id, true); } },
          h("span.ib-av", icon((CHANNEL[c.channel] || CHANNEL.chat)[1], 15)),
          h("div.grow",
            h("div.ib-row1", h("b", c.name || ((CHANNEL[c.channel] || CHANNEL.chat)[0] + " visitor")), h("span.muted.small", ago(c.activity_at || c.updated_at))),
            h("div.ib-prev", c.preview || "No messages"),
            h("div.ib-badges",
              h("span.muted.small", c.turns + " message" + (c.turns === 1 ? "" : "s")),
              handovers[c._id] ? h("span.status-pill." + (handovers[c._id].status === "active" ? "violet" : "bad"),
                handovers[c._id].status === "active" ? "You're chatting" : "Waiting " + ago(handovers[c._id].waiting_since).replace(" ago", "")) : null,
              c.lead_id ? h("span.status-pill.ok", "Lead") : null,
              c.recorded ? h("span.status-pill.muted", { title: "This call was recorded" }, icon("wave", 12), "Recording") : null,
              c.privacy_request ? h("span.status-pill.bad", "Deletion requested") : null,
              handed && !handovers[c._id] ? h("span.status-pill.muted", handed + " handed over") : null))));
      });
      listBox.scrollTop = scroll;
    }
    var drawnAt = null;   // updated_at of the open conversation as last drawn (refresh() redraws it when it changes)
    function openConv(id, push, quiet) {
      currentId = id;
      if (push && location.hash !== "#/conversations/" + id) history.replaceState(null, "", "#/conversations/" + id);
      shell.classList.add("show-detail");
      listBox.querySelectorAll(".ib-item").forEach(function (b) { b.setAttribute("aria-current", String(b.dataset.conversationId === id)); });
      var listed = convs.filter(function (x) { return x._id === id; })[0];
      drawnAt = listed ? listed.updated_at : null;
      var old = quiet ? detail.querySelector(".ib-tx") : null;     // a redraw with new messages: keep the reader's place
      var oldRec = quiet ? detail.querySelector(".ib-rec") : null;  // ...and don't stop a recording that's playing
      var atBottom = !old || old.scrollHeight - old.scrollTop - old.clientHeight < 40, oldTop = old ? old.scrollTop : 0;
      if (!quiet) skFill(detail, skTranscript());
      api("GET", "/api/admin/conversations/" + encodeURIComponent(id)).then(function (c) {
        if (currentId !== id) return;                                // another one was opened meanwhile
        var msgs = c.messages || [], counts = {};
        var ho = handovers[id];
        if (me && me.conversation_diagnostics) msgs.forEach(function (m) { if (m.role !== "user" && m.path) { var k = pathInfo(m.path); counts[k[0]] = counts[k[0]] || [k[1], 0]; counts[k[0]][1]++; } });
        var name = ((c.state || {}).lead || {}).name;
        clear(detail).appendChild(h("div.ib-head",
          h("button.icon-btn.ib-back", { type: "button", "aria-label": "Back to list", onclick: function () { shell.classList.remove("show-detail"); } }, icon("back", 18)),
          h("span.ib-av.lg", icon((CHANNEL[c.channel] || CHANNEL.chat)[1], 17)),
          h("div.grow", h("h2", name || ((CHANNEL[c.channel] || CHANNEL.chat)[0] + " visitor")),
            h("div.muted.small", dayAndTime(c.created_at) + " · " + (function (n) { return n + " message" + (n === 1 ? "" : "s") + " from the customer"; })(msgs.filter(function (m) { return m.role === "user"; }).length))),
          c.lead_id ? h("a.btn.sm", { href: "#/leads" }, icon("lead", 14), "View lead") : null,
          !ho && me && me.conversation_diagnostics ? h("button.btn.sm.primary", { type: "button", onclick: function () {
            api("POST", "/api/admin/conversations/" + encodeURIComponent(id) + "/handover").then(function () {
              return loadHandovers().then(function () { openConv(id, false); });
            }).catch(fail);
          } }, "Hand over to human") : null,
          (!me || me.role !== "rep") ? h("button.btn.sm.ghost", { type: "button", onclick: function () { deleteConv(); } }, "Delete") : null));
        if (Object.keys(counts).length) detail.appendChild(h("div.ib-paths", h("span.muted.small", "Replies:"),
          Object.keys(counts).map(function (k) { return h("span.path-pill." + counts[k][0], k + " · " + counts[k][1]); })));
        function deleteConv() {
          ask({ title: "Delete this conversation?", tone: "danger", icon: "chat", ok: "Delete for good",
            text: "The conversation, its lead and notifications, and the customer's details on any booking are all removed.",
            note: "This can't be undone.",
            action: function () { return api("POST", "/api/admin/conversations/" + encodeURIComponent(id) + "/delete"); }
          }).then(function (ok) {
            if (!ok) return;
            convs = convs.filter(function (x) { return x._id !== id; });
            currentId = null; shell.classList.remove("show-detail");
            clear(detail).appendChild(emptyState("chat", "Conversation deleted", "Let the customer know it's done."));
            drawList(); toast("Conversation deleted");
          });
        }
        var pr = c.privacy_request;
        if (pr && pr.status === "open") detail.appendChild(h("div.ho-bar.waiting",
          h("div.grow", h("b", "The customer asked for their details to be deleted"),
            h("div.small", "“" + (pr.said || "") + "” · " + ago(pr.at))),
          h("button.btn.sm.primary", { type: "button", onclick: deleteConv }, "Delete conversation")));
        if ((c.recordings || []).length) detail.appendChild(recBox(c.recordings, oldRec));
        var tx = h("div.ib-tx", transcriptEl(msgs, { who: name || "Customer", inBubbleTime: true }));
        detail.appendChild(tx);
        tx.scrollTop = atBottom ? tx.scrollHeight : oldTop;
        if (ho) takeover(ho, tx, name);
      }).catch(fail);
    }
    /** The call's recording(s), to play back. keep: the box already on screen (a redraw keeps it, so playback carries on). */
    function recBox(recs, keep) {
      var key = recs.map(function (r) { return r.url.split("?")[0]; }).join("|");
      if (keep && keep.getAttribute("data-key") === key) {
        // same recordings: keep the player (so playback isn't cut off), but give one not yet played the fresh link (links last an hour)
        keep.querySelectorAll("audio").forEach(function (a, i) { if (a.paused && !a.currentTime && recs[i]) a.src = recs[i].url; });
        return keep;
      }
      return h("div.ib-rec", { "data-key": key },
        recs.map(function (r, i) {
          return h("div.ib-rec-row",
            h("span.ib-rec-label", icon("wave", 15), h("b", recs.length > 1 ? "Call recording, part " + (i + 1) : "Call recording"),
              h("span.muted.small", mmss(Math.round(r.seconds || 0)))),
            h("audio", { controls: true, preload: "none", src: r.url, "aria-label": "Play the call recording" }));
        }),
        h("p.small.muted", "Caller on the left, your assistant on the right."));
    }
    var handovers = {};   // conversation_id -> open handover (waiting or active)
    function loadHandovers() {
      return Promise.all(["waiting", "active"].map(function (st) { return api("GET", "/api/admin/handover?status=" + st).catch(function () { return { items: [] }; }); }))
        .then(function (rs) {
          handovers = {};
          rs.forEach(function (r) { (r.items || []).forEach(function (it) { handovers[it.conversation_id] = it; }); });
        });
    }
    /** New chats and calls, and new messages in the open one, without a reload: every 5 s while the page is in view.
     *  The open conversation is left alone while you're chatting in it yourself (takeover() keeps that one up to date). */
    function refresh(force, initial) {
      if ((!force && document.hidden) || !document.body.contains(shell)) return;
      var seq = ++requestSeq;
      Promise.all([api("GET", listUrl()), loadHandovers()]).then(function (all) {
        if (seq !== requestSeq || !document.body.contains(shell)) return;
        convs = all[0].conversations;
        var count = all[0].needs_response_count;
        waiting.hidden = !count;
        waitingText.textContent = count + (count === 1 ? " customer wants" : " customers want") + " a person";
        drawList();
        var cur = currentId && convs.filter(function (c) { return c._id === currentId; })[0];
        if (initial || !initialized) {
          initialized = true;
          if (currentId) openConv(currentId);
          else if (convs[0] && window.innerWidth > 900) openConv(convs[0]._id);
          else clear(detail).appendChild(emptyState("chat", "Pick a conversation", "Choose one on the left to read it."));
        } else if (cur && cur.updated_at !== drawnAt && !handovers[currentId]) openConv(currentId, false, true);
      }).catch(function (e) {
        if (seq !== requestSeq || !document.body.contains(shell)) return;
        if (initial) fail(e); else if (force) toast(e.message || "Couldn't refresh conversations");
      });
    }
    timers.push(setInterval(function () { refresh(); }, 5000));
    cleanups.push(function () { clearTimeout(searchTimer); requestSeq++; });

    /** Live handover: the owner takes over the chat, replies as themselves, then hands back or closes. */
    function takeover(ho, tx, name) {
      var bar = h("div.ho-bar"), composer = h("form.ho-compose", { hidden: true }), last = null, poll = null;
      var input = h("textarea", { rows: 1, placeholder: "Reply to " + (name || "the customer") + "…", "aria-label": "Your reply",
        onkeydown: function (e) { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); composer.requestSubmit(); } } });
      composer.appendChild(input);
      composer.appendChild(h("button.tc-send", { type: "submit", "aria-label": "Send", html: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>' }));
      composer.addEventListener("submit", function (e) {
        e.preventDefault();
        var text = input.value.trim(); if (!text) return;
        input.value = "";
        api("POST", "/api/admin/handover/" + ho.id + "/message", { text: text }).then(function () { pull(); refresh(true); }).catch(fail);
      });
      function act(path, msg) {
        return api("POST", "/api/admin/handover/" + ho.id + "/" + path).then(function (it) {
          Object.assign(ho, it || {}); if (path !== "claim") { delete handovers[ho.conversation_id]; stop(); }
          else handovers[ho.conversation_id] = ho;
          toast(msg); drawBar(); refresh(true);
        }).catch(fail);
      }
      function drawBar() {
        clear(bar);
        var status = ho.status;
        bar.className = "ho-bar " + (status === "active" ? "active" : status === "waiting" ? "waiting" : "done");
        if (status === "waiting") {
          bar.appendChild(h("div.grow", h("b", (name || "The customer") + " wants to talk to a person"),
            h("div.small", (ho.reason ? ho.reason + " · " : "") + "waiting " + ago(ho.waiting_since).replace(" ago", ""))));
          if (ho.customer && ho.customer.phone) bar.appendChild(h("a.btn.sm", { href: "tel:" + ho.customer.phone }, icon("phone", 14), "Call them"));
          bar.appendChild(h("button.btn.sm.primary", { type: "button", onclick: function () { act("claim", "You're now chatting. The assistant has stopped replying."); } }, "Take over chat"));
        } else if (status === "active") {
          bar.appendChild(h("div.grow", h("b", "You're chatting with " + (name || "the customer")), h("div.small", "The assistant won't reply until you hand back.")));
          bar.appendChild(h("button.btn.sm", { type: "button", onclick: function () { act("release", "Returned to the assistant"); } }, "Return to AI"));
          bar.appendChild(h("button.btn.sm.ghost", { type: "button", onclick: function () { act("close", "Conversation closed"); } }, "Close"));
        } else bar.appendChild(h("div.grow", h("b", "Handover ended")));
        composer.hidden = status !== "active";
        if (status === "active") { if (!poll) { poll = setInterval(pull, 2500); timers.push(poll); } input.focus(); }
      }
      function pull() {
        api("GET", "/api/admin/handover/" + ho.id + "/messages" + (last ? "?after=" + encodeURIComponent(last) : "")).then(function (r) {
          (r.messages || []).forEach(function (m) {
            if (last && m.at <= last) return;
            var box = tx.querySelector(".tx") || tx.appendChild(h("div.tx"));
            box.appendChild(h("div.tx-row" + (m.role === "user" ? ".user" : ".agent") + (m.role === "human" ? ".human" : ""),
              h("div.tx-bubble", m.text), h("div.tx-meta", m.role === "user" ? (name || "Customer") : m.role === "human" ? "You" : "Assistant", " · " + timeOnly(m.at))));
            last = m.at;
          });
          if (r.status && r.status !== ho.status) { ho.status = r.status; drawBar(); }
          tx.scrollTop = tx.scrollHeight;
        }).catch(function () {});
      }
      function stop() { if (poll) { clearInterval(poll); poll = null; } }
      last = ho.last_message && ho.last_message.at || null;
      detail.insertBefore(bar, tx);
      detail.appendChild(composer);
      drawBar();
    }
    refresh(true, true);
  }

  // ---------- Forwarding (shape: industry pack FORWARDING_DEFAULT) ----------
  var WHEN = { any: "Any time", office_hours: "Office hours", after_hours: "After hours" };
  var ACTION = { forward: "Put the call through", message: "Take a message", none: "Do nothing" };

  function viewForwarding() {
    clear(main);
    var headWrap = h("div");
    headWrap.appendChild(header("Call forwarding", "Who gets the call, and when. Emergencies go straight to your on-call phone."));
    var box = h("div");
    main.appendChild(headWrap);
    main.appendChild(box);
    skFill(box, skForwarding());
    Promise.all([api("GET", "/api/admin/forwarding"), api("GET", "/api/admin/profile")])
      .then(function (r) { fwTransfers = r[0].transfers || null; renderForwarding(r[0].forwarding || {}, r[0]["default"], r[1].fields || {}, box, headWrap); }).catch(fail);
  }
  // app/transfers.py: when calls can't be put through (not on this plan, or paused for everyone), the rules below
  // still decide who is told, but the caller is promised a call back instead of being put through
  var fwTransfers = null;
  function transfersNotice() {
    if (!fwTransfers || fwTransfers.allowed) return null;
    return fwTransfers.reason === "plan"
      ? h("div.notice", icon("lock", 16), h("span", "Your plan doesn\u2019t include transferring calls: your assistant answers, books and takes details, and anyone who asks for a person is promised a call back. ",
          h("a", { href: "#/billing" }, "See plans")))
      : h("div.notice", icon("phone", 16), h("span", "Calls aren\u2019t being put through right now. Anyone who asks for a person is promised a call back, and you get their details straight away."));
  }

  function selectEl(id, options, value, onchange) {
    var s = h("select", { id: id, onchange: function () { onchange(s.value); } },
      Object.keys(options).map(function (k) { return h("option", { value: k }, options[k]); }));
    s.value = value in options ? value : Object.keys(options)[0];
    return s;
  }

  function renderForwarding(fw, defaults, profile, target, headWrap) {
    var root = target || main;
    clear(root);
    var model = JSON.parse(JSON.stringify(fw || {}));
    model.numbers = model.numbers || {};
    model.rules = model.rules || [];
    var hoursEdit = null;
    var save = h("button.btn.primary", { type: "button", onclick: function (e) {
      var jobs = [api("PUT", "/api/admin/forwarding", model)];
      if (hoursEdit !== null) jobs.push(api("PATCH", "/api/admin/profile", { office_hours: hoursEdit }));
      busy(e.currentTarget, Promise.all(jobs).then(function () { hoursEdit = null; toast("Forwarding saved"); }));
    } }, "Save");
    var reset = defaults ? h("button.btn", { type: "button", onclick: function () {
      ask({ title: "Use the recommended rules?", tone: "warn", icon: "refresh", ok: "Replace my rules",
        text: "Your forwarding rules are replaced with the recommended ones. Nothing is saved until you press Save.",
        note: "Your phone numbers are kept."
      }).then(function (ok) {
        if (ok) renderForwarding(Object.assign({}, defaults, { numbers: Object.assign({}, defaults.numbers, model.numbers) }), defaults, profile, target, headWrap);
      });
    } }, "Use recommended rules") : null;
    if (headWrap) {
      clear(headWrap).appendChild(header("Call forwarding", "Who gets the call, and when. Emergencies go straight to your on-call phone.", [reset]));
    } else if (!target) {
      main.appendChild(header("Call forwarding", "Who gets the call, and when. Emergencies go straight to your on-call phone.", [reset]));
    }

    var numbers = h("div.grid2", Object.keys(model.numbers).map(function (k) {
      var id = uid();
      return h("div.field", h("label", { for: id }, humanise(k) + (k === "on_call" ? " mobile" : " number")),
        h("input", { id: id, type: "tel", value: model.numbers[k] || "", oninput: function (e) { model.numbers[k] = e.target.value.trim(); } }));
    }));
    var secsId = uid();
    var hours = hoursField({ key: "office_hours", label: "Office hours" }, profile.office_hours);
    var extras = Object.keys(model).filter(function (k) { return ["numbers", "rules", "no_answer_seconds", "live_hot_leads", "live_chat"].indexOf(k) < 0; });
    var tn = transfersNotice();
    if (tn) root.appendChild(tn);
    root.appendChild(h("section.card",
      h("h2", { style: "margin-top:0" }, "When a website visitor asks for a person"),
      h("p.muted.small", { style: "margin:-4px 0 12px" }, "Off (recommended when you're out on jobs): the visitor is offered a call on your website. They tap Call, hold, and your phone rings. On: you're sent a text and join the chat from your dashboard."),
      switchEl("I'm available to chat with visitors", !!model.live_chat, function (e) { model.live_chat = e.target.checked; }),
      h("p.small.muted", { style: "margin:10px 0 0" }, "Ringing your phone from the website needs a phone number here (Phone number page). Without one, visitors who ask for a person are still passed to the chat.")));
    root.appendChild(h("section.card",
      h("h2", { style: "margin-top:0" }, "Phone numbers"), numbers,
      hours,
      h("p.small.muted", { style: "margin:-6px 0 14px" }, "\u201cOffice hours\u201d rules below use these times. They're the same hours as in your Business profile."),
      "no_answer_seconds" in model ? h("div.field", { style: "max-width:240px" },
        h("label", { for: secsId }, "Ring for (seconds)", h("span.help", "Then take a message and text you")),
        h("input", { id: secsId, type: "number", min: 5, max: 60, value: String(model.no_answer_seconds),
          oninput: function (e) { model.no_answer_seconds = Number(e.target.value) || 20; } })) : null,
      "live_hot_leads" in model ? switchEl("Put hot leads (new roofs, insurance) straight through in office hours", model.live_hot_leads,
        function (e) { model.live_hot_leads = e.target.checked; }) : null,
      extras.map(function (k) { return scalarInput(model, k); })));

    var rules = h("section.card", h("h2", { style: "margin-top:0" }, "Rules"),
      h("p.muted.small", "Checked top to bottom. The first rule that matches is used."));
    model.rules.forEach(function (rule) { rules.appendChild(ruleRow(rule, model.numbers)); });
    root.appendChild(rules);
    root.appendChild(h("div.sticky-save", h("span.muted.small", "Changes apply to new calls."), save));
  }

  function ruleRow(rule, numbers) {
    var on = rule.enabled !== false;
    var toOptions = {}; Object.keys(numbers).forEach(function (k) { toOptions[k] = humanise(k); });
    var whenId = uid(), actId = uid(), toId = uid();
    var toWrap = h("div", { hidden: rule.action !== "forward" },
      h("label", { for: toId }, "To"), selectEl(toId, toOptions, rule.to, function (v) { rule.to = v; }));
    var intents = (rule.intents || []).map(function (i) { return h("span.badge", i === "*" ? "Anything else" : humanise(i)); });
    var label = h("span", on ? "On" : "Off");
    return h("div", { style: "padding:12px 0;border-top:1px solid var(--line)" },
      h("div.spread", h("div", h("h3", rule.reason || "Rule"), h("div.badges", intents,
          rule.min_human_requests ? h("span.badge", "after " + rule.min_human_requests + " requests") : null)),
        h("label.switch", h("input", { type: "checkbox", role: "switch", checked: on, "aria-label": "Rule on",
          onchange: function (e) { rule.enabled = e.target.checked; label.textContent = e.target.checked ? "On" : "Off"; } }), label)),
      h("div.grid2", { style: "margin-top:8px" },
        h("div", h("label", { for: whenId }, "When"), selectEl(whenId, WHEN, rule.when, function (v) { rule.when = v; })),
        h("div", h("label", { for: actId }, "Then"), selectEl(actId, ACTION, rule.action, function (v) {
          rule.action = v; toWrap.hidden = v !== "forward";
          if (v === "forward" && !rule.to) rule.to = Object.keys(numbers)[0];
        })),
        toWrap));
  }

  function scalarInput(obj, k) {
    var v = obj[k], id = uid();
    if (typeof v === "boolean") return h("div.field", switchEl(humanise(k), v, function (e) { obj[k] = e.target.checked; }));
    if (v && typeof v === "object") return null;   // unknown structured keys are kept as they are
    var input = h("input", { id: id, type: typeof v === "number" ? "number" : "text" });
    input.value = v == null ? "" : String(v);
    input.addEventListener("input", function () {
      obj[k] = typeof v === "number" ? (input.value === "" ? null : Number(input.value)) : (input.value || null);
    });
    return h("div.field", h("label", { for: id }, humanise(k)), input);
  }

  // ---------- Install ----------
  var PLATFORMS = {
    HTML: ["Paste the line just before </body> on every page (or in your site's shared footer)."],
    WordPress: ["Install the free “WPCode” (Insert Headers and Footers) plugin.", "Go to Code Snippets → Header & Footer.", "Paste the line into “Footer” and save."],
    Shopify: ["Online Store → Themes → … → Edit code.", "Open layout/theme.liquid.", "Paste the line just before </body> and save."],
    Wix: ["Settings → Custom code (Advanced) → Add custom code.", "Paste the line, choose “All pages”, place it in “Body – end”.", "Apply (needs a Premium plan with a connected domain)."],
    "Google Tag Manager": ["Tags → New → Custom HTML.", "Paste the line, trigger: All Pages.", "Save, then Submit to publish the container."]
  };
  var platform = "HTML";

  function viewInstall() {
    main.appendChild(header("Install on your website", "One line of code adds the chat button to every page."));
    var box = h("div");
    main.appendChild(box);
    skFill(box, skInstall());
    api("GET", "/api/admin/install").then(function (d) { renderInstall(d, box); }).catch(fail);
  }

  /** One step of a set-up: its number (a tick once done), title, a line under it, then what to do. */
  function stepCard(n, done, title, sub) {
    return h("section.card.ins-step" + (done ? ".done" : ""),
      h("span.ins-num", { "aria-label": done ? "Step " + n + ", done" : "Step " + n }, done ? icon("check", 16) : String(n)),
      h("div.ins-body", h("h2", title), sub ? h("p.ins-sub", sub) : null, Array.prototype.slice.call(arguments, 4)));
  }

  function renderInstall(d, target) {
    var root = target || main;
    clear(root);
    if (!target) {
      main.appendChild(header("Install on your website", "One line of code adds the chat button to every page."));
      root = h("div");
      main.appendChild(root);
    }
    var seen = d.install && d.install.seen_at;
    var sites = (d.domains || []).filter(function (x) { return x.indexOf("www.") !== 0; });

    // at a glance: is it on the website, and is the website proven to be theirs
    function stat(ok, label, value, note) {
      return h("div.ins-stat" + (ok ? ".ok" : ".warn"),
        h("span.ins-stat-ic", icon(ok ? "check" : "alert", 16)),
        h("div", h("span.small.muted", label), h("b", value), note ? h("span.small.muted", note) : null));
    }
    var summary = h("section.card.ins-summary",
      stat(!!seen, "On your website", seen ? "Installed" : "Not seen yet",
        seen ? (d.install.page || "your site") + " · " + when(d.install.seen_at) : "It shows here a few seconds after a page with the code is opened."),
      stat(!!d.verified, "Website ownership", d.verified ? "Verified" : "Not verified",
        d.verified ? (d.verified_at ? "Found on your home page · " + when(d.verified_at) : "Found on your home page") : "Add the tag in step 3, then press “Check now”."),
      stat(sites.length > 0, "Works on", sites.length ? sites.join(", ") : "No websites yet", sites.length ? "and their www. addresses" : "Add your website in step 1."));

    // 1. the websites it works on: the owner can change them; anyone else sees the list
    var sitesBox = h("div");
    if (!me || !me.role || me.role === "owner") {
      sitesBox.appendChild(h("p.small.muted", "Loading…"));
      api("GET", "/api/admin/security").then(function (s) { clear(sitesBox).appendChild(allowedSitesCard(s)); }).catch(fail);
    } else {
      sitesBox.appendChild(h("ul.sec-list", sites.map(function (x) { return h("li.sec-row.domain", h("div", h("b", x), h("span.small.muted", " and www." + x))); })));
      sitesBox.appendChild(h("p.small.muted", "Only the owner can change these."));
    }

    // 2. the code, and where to paste it on their kind of website
    var guide = h("div.ins-guide"), tabs = h("div.tabs", { role: "tablist", "aria-label": "Your website is made with" });
    function drawTabs() {
      clear(tabs); clear(guide);
      Object.keys(PLATFORMS).forEach(function (p) {
        tabs.appendChild(h("button", { type: "button", role: "tab", "aria-selected": String(p === platform), onclick: function () { platform = p; drawTabs(); } }, p));
      });
      guide.appendChild(h("ol", PLATFORMS[platform].map(function (x) { return h("li", x); })));
    }
    drawTabs();

    // 3. the ownership tag; once verified they can check it's still there (a rebuilt website can drop it)
    var verifyBtn = h("button.btn" + (d.verified ? "" : ".primary"), { type: "button", onclick: function (e) {
      busy(e.currentTarget, api("POST", "/api/admin/verify").then(function (r) {
        if (r.result === "found") toast(r.was_verified ? "Still verified: the tag is on your home page" : "Website verified");
        else toast(r.message || "Not verified yet", true);
        if (r.result === "found" || r.verified !== d.verified) route();
      }));
    } }, d.verified ? "Check again" : "Check now");

    root.appendChild(h("div.ins",
      summary,
      stepCard(1, sites.length > 0, "Choose the websites it works on",
        "The chat window, voice and Call button only work on these websites. Requests from anywhere else are refused.", sitesBox),
      stepCard(2, !!seen, "Add the code to every page", "Copy this line, then paste it into your website.",
        h("div.ins-code", h("pre", d.snippet), copyBtn(function () { return d.snippet; })),
        h("p.ins-label", "Where to paste it"), tabs, guide),
      stepCard(3, !!d.verified, "Prove you own the website",
        d.verified ? "Keep this tag on your home page. Moved or rebuilt your website? Press “Check again” to make sure it's still there."
          : "Paste this tag inside <head> on your home page, then press “Check now”.",
        h("div.ins-code", h("pre", d.meta_tag), copyBtn(function () { return d.meta_tag; })),
        h("div.row", verifyBtn))));
  }

  // ---------- Branding ----------
  var CHAT_ICON = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M4 4h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H8l-4 4V6a2 2 0 0 1 2-2z"/></svg>';
  var CLOSE_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';

  function normHex(v) {
    var m = /^\s*#?([0-9a-f]{3}|[0-9a-f]{6})\s*$/i.exec(v || "");
    if (!m) return null;
    var x = m[1].toLowerCase();
    return "#" + (x.length === 3 ? x.replace(/./g, "$&$&") : x);
  }
  /** Same rule as the server: white or #111111, whichever has the higher WCAG contrast. */
  function textColorFor(hex) {
    function lum(c) {
      var rgb = [1, 3, 5].map(function (i) {
        var v = parseInt(c.slice(i, i + 2), 16) / 255;
        return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
      });
      return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
    }
    function ratio(a, b) { var x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }
    return ratio(hex, "#ffffff") >= ratio(hex, "#111111") ? "#ffffff" : "#111111";
  }
  /** WCAG contrast ratio of two "#rrggbb" colours (1 to 21). */
  function contrastRatio(a, b) {
    function lum(c) {
      var rgb = [1, 3, 5].map(function (i) {
        var v = parseInt(c.slice(i, i + 2), 16) / 255;
        return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
      });
      return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
    }
    var x = lum(a), y = lum(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  }

  /** Logo editor: the logo inside the round badge. Zoom (slider, wheel/pinch), drag to move, Fit / Fill,
   *  and a background (white, transparent or the brand colour). Exports a 512×512 image; outside the circle
   *  is trimmed off. done(blob) uploads it. */
  function logoEditor(src, brand, done) {
    var dlg = document.getElementById("dialog"), body = clear(document.getElementById("dialog-body"));
    var S = 300, OUT = 512, img = new Image(), z = 1, base = 1, x = 0, y = 0, bg = "white", drag = null;
    var cv = h("canvas.le-canvas", { width: S * 2, height: S * 2, "aria-label": "Logo preview. Drag to move it." });
    var ctx = cv.getContext("2d");
    var zoom = h("input", { type: "range", min: "0.3", max: "4", step: "0.01", value: "1", "aria-label": "Zoom" });
    function paint(c, size) {
      var k = size / S, g = c.getContext("2d");
      g.clearRect(0, 0, size, size);
      g.save(); g.beginPath(); g.arc(size / 2, size / 2, size / 2, 0, Math.PI * 2); g.clip();
      if (bg !== "none") { g.fillStyle = bg === "brand" ? brand : "#fff"; g.fillRect(0, 0, size, size); }
      var s = base * z * k, w = img.width * s, hh = img.height * s;
      g.drawImage(img, size / 2 - w / 2 + x * k, size / 2 - hh / 2 + y * k, w, hh);
      g.restore();
    }
    function draw() { paint(cv, S * 2); }
    function setZoom(v) { z = Math.max(0.3, Math.min(4, v)); zoom.value = String(z); draw(); }
    zoom.addEventListener("input", function () { setZoom(+zoom.value); });
    cv.addEventListener("pointerdown", function (e) { drag = { px: e.clientX, py: e.clientY, x: x, y: y }; cv.setPointerCapture(e.pointerId); cv.classList.add("grabbing"); });
    cv.addEventListener("pointermove", function (e) {
      if (!drag) return;
      var r = S / cv.getBoundingClientRect().width;
      x = drag.x + (e.clientX - drag.px) * r; y = drag.y + (e.clientY - drag.py) * r; draw();
    });
    cv.addEventListener("pointerup", function () { drag = null; cv.classList.remove("grabbing"); });
    cv.addEventListener("wheel", function (e) { e.preventDefault(); setZoom(z * (e.deltaY < 0 ? 1.06 : 1 / 1.06)); }, { passive: false });
    cv.tabIndex = 0;
    cv.addEventListener("keydown", function (e) {
      var step = e.shiftKey ? 10 : 2, m = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
      if (m) { e.preventDefault(); x += m[0]; y += m[1]; draw(); }
      if (e.key === "+" || e.key === "=") setZoom(z * 1.06);
      if (e.key === "-") setZoom(z / 1.06);
    });
    function fit() { x = 0; y = 0; setZoom(1); }
    var fill = function () {};   // set once the image has loaded
    var bgSeg = h("div.seg.sm", { role: "group", "aria-label": "Background" }, [["white", "White"], ["none", "Transparent"], ["brand", "Brand colour"]].map(function (o) {
      return h("button", { type: "button", "aria-pressed": String(o[0] === bg), "data-v": o[0], onclick: function () {
        bg = o[0]; bgSeg.querySelectorAll("button").forEach(function (bt) { bt.setAttribute("aria-pressed", String(bt.dataset.v === bg)); }); draw();
      } }, o[1]);
    }));
    var save = h("button.btn.primary", { type: "button" }, "Save logo");
    save.addEventListener("click", function () {
      var out = h("canvas", { width: OUT, height: OUT });
      paint(out, OUT);
      out.toBlob(function (blob) {
        if (!blob) return toast("Couldn't prepare the logo. Try another image.", true);
        var go = function (bl) { busy(save, done(bl).then(function () { dlg.close(); })); };
        if (blob.size <= 1000 * 1000) return go(blob);
        out.toBlob(function (w) { go(w); }, "image/webp", 0.9);   // big photos: a smaller file
      }, "image/png");
    });
    body.appendChild(h("div.stack.le",
      h("h2", { id: "dialog-title", style: "margin-top:0" }, "Position your logo"),
      h("p.small.muted", "Drag to move it, and zoom to fit it nicely inside the circle. Anything outside the circle is trimmed."),
      h("div.le-stage", cv),
      h("div.le-zoom", h("span.small.muted", "Zoom"), zoom,
        h("button.btn.sm", { type: "button", onclick: function () { fit(); } }, "Fit"), h("button.btn.sm", { type: "button", onclick: function () { fill(); } }, "Fill")),
      h("div.field", h("label", null, "Background"), bgSeg),
      h("div.row.end", h("button.btn.ghost", { type: "button", onclick: function () { dlg.close(); } }, "Cancel"), save)));
    img.onload = function () {
      base = (S * 0.68) / Math.max(img.width, img.height);   // "Fit": the whole logo inside the circle with a margin
      fill = function () { x = 0; y = 0; setZoom((S / Math.min(img.width, img.height)) / base); };   // "Fill": the circle fully covered
      draw();
    };
    img.onerror = function () { toast("That image couldn't be opened.", true); dlg.close(); };
    img.src = src;
    if (!dlg.open) dlg.showModal();
    setTimeout(function () { cv.focus(); }, 50);
  }

  function viewBranding() {
    main.appendChild(header("Branding", "Make the chat button and window look like your business."));
    var box = h("div");
    main.appendChild(box);
    skFill(box, skBranding());
    Promise.all([api("GET", "/api/admin/branding"), refreshMe()]).then(function (res) {
      renderBranding(res[0], res[1], box);
    }).catch(fail);
  }

  function renderBranding(saved, t, target) {
    var root = target || main;
    clear(root);
    var b = Object.assign({}, saved);
    var ids = { color: uid(), hex: uid(), name: uid(), file: uid(), avatar: uid() };
    var bizName = t.display_name || t.name || "Your business";

    // --- form controls ---
    var picker = h("input.color-swatch", { type: "color", id: ids.color, value: b.color, "aria-describedby": ids.hex + "-help" });
    var hex = h("input.mono", { type: "text", id: ids.hex, value: b.color, maxlength: 7, spellcheck: "false",
      autocomplete: "off", "aria-label": "Colour as a hex code", style: "max-width:120px" });
    var hexHelp = h("span.help", { id: ids.hex + "-help" }, "Used for the chat button, the header and your customer's messages.");
    picker.addEventListener("input", function () { setColor(picker.value, picker); });
    hex.addEventListener("input", function () {
      var c = normHex(hex.value);
      hex.setAttribute("aria-invalid", c ? "false" : "true");
      if (c) setColor(c, hex);
    });
    hex.addEventListener("blur", function () { hex.value = b.color; hex.setAttribute("aria-invalid", "false"); });
    function setColor(c, from) {
      b.color = c; b.text_color = textColorFor(c);
      if (from !== picker) picker.value = c;
      if (from !== hex) hex.value = c;
      draw();
    }

    var found = h("ul.small.found", { "aria-live": "polite" });
    var detectBtn = h("button.btn", { type: "button", onclick: function (e) {
      clear(found);
      busy(e.currentTarget, api("POST", "/api/admin/branding/detect").then(function (r) {
        var s = r.suggested || {};
        if (s.color) setColor(s.color);
        if (s.logo_url) b.logo_url = s.logo_url;
        (r.found || []).forEach(function (n) { found.appendChild(h("li", n)); });
        drawLogo(); draw();
        toast("Filled in from your website. Check the preview, then save.");
      }));
    } }, "Get colours and logo from my website");

    // logo
    var logoBox = h("div.logo-pick");
    var file = h("input", { type: "file", id: ids.file, accept: "image/png,image/jpeg,image/webp", class: "sr-only" });
    var uploadBtn = h("label.btn", { for: ids.file }, "Upload logo");
    function sendLogo(blob) {
      uploadBtn.setAttribute("aria-disabled", "true");
      return upload("/api/admin/branding/logo", new File([blob], "logo.png", { type: blob.type || "image/png" })).then(function (r) {
        b.logo_url = r.logo_url; saved.logo_url = r.logo_url;
        b.launcher = r.launcher; saved.launcher = r.launcher;
        drawLogo(); draw(); toast("Logo saved");
      }).catch(fail).then(function () { uploadBtn.removeAttribute("aria-disabled"); });
    }
    file.addEventListener("change", function () {
      var f = file.files[0]; file.value = "";
      if (!f) return;
      if (!/^image\/(png|jpeg|webp)$/.test(f.type)) return toast("Please choose a PNG, JPG or WEBP image.", true);
      if (f.size > 10 * 1024 * 1024) return toast("That image is over 10 MB. Please use a smaller one.", true);
      var rd = new FileReader();
      rd.onload = function () { logoEditor(rd.result, b.color, sendLogo); };
      rd.readAsDataURL(f);
    });
    var adjustBtn = h("button.btn", { type: "button", onclick: function () { if (b.logo_url) logoEditor(b.logo_url, b.color, sendLogo); } }, "Adjust");
    var removeBtn = h("button.btn.danger", { type: "button", onclick: function (e) {
      busy(e.currentTarget, api("DELETE", "/api/admin/branding/logo").then(function () {
        b.logo_url = null; saved.logo_url = null;
        if (b.launcher === "logo") b.launcher = "icon";
        drawLogo(); draw(); toast("Logo removed");
      }));
    } }, "Remove");
    function drawLogo() {
      clear(logoBox);
      logoBox.classList.toggle("has-logo", !!b.logo_url);
      if (b.logo_url) {
        logoBox.appendChild(h("figure.lp-tile.white", h("img", { src: b.logo_url, alt: "Your logo on white" }), h("figcaption", "On white")));
        logoBox.appendChild(h("figure.lp-tile.brand", h("img", { src: b.logo_url, alt: "Your logo on your brand colour" }), h("figcaption", "On your colour")));
      } else {
        logoBox.appendChild(h("label.lp-empty", { for: ids.file },
          h("span.lp-ic", { "aria-hidden": "true" }, icon("brush", 20)),
          h("b", "No logo yet"), h("span", "PNG, JPG or WEBP, up to 1 MB")));
      }
      uploadBtn.textContent = b.logo_url ? "Replace" : "Upload logo";
      removeBtn.hidden = !b.logo_url;
      adjustBtn.hidden = !b.logo_url;
      launcherRadios.logo.disabled = !b.logo_url;
      if (!b.logo_url && b.launcher === "logo") { b.launcher = "icon"; }
      launcherRadios.icon.checked = b.launcher !== "logo";
      launcherRadios.logo.checked = b.launcher === "logo";
    }

    var avatarFile = h("input", { type: "file", id: ids.avatar, accept: "image/png,image/jpeg,image/webp", class: "sr-only" });
    var avatarUpload = h("label.btn", { for: ids.avatar }, "Upload avatar");
    var avatarRemove = h("button.btn.danger", { type: "button", onclick: function (e) {
      busy(e.currentTarget, api("DELETE", "/api/admin/branding/avatar").then(function (r) {
        b.avatar_url = r.avatar_url; saved.avatar_url = r.avatar_url; drawAvatar(); draw();
      }));
    } }, "Remove avatar");
    var avatarPreview = h("div.logo-pick");
    function drawAvatar() {
      clear(avatarPreview);
      if (b.avatar_url) avatarPreview.appendChild(h("img", { src: b.avatar_url, alt: "Welcome message avatar", style: "width:72px;height:72px;object-fit:cover;border-radius:50%" }));
      else avatarPreview.appendChild(h("span.small.muted", "No avatar selected"));
      avatarUpload.textContent = b.avatar_url ? "Replace avatar" : "Upload avatar";
      avatarRemove.hidden = !b.avatar_url;
    }
    avatarFile.addEventListener("change", function () {
      var chosen = avatarFile.files[0]; avatarFile.value = "";
      if (!chosen) return;
      if (!/^image\/(png|jpeg|webp)$/.test(chosen.type) || chosen.size > 10 * 1024 * 1024) return toast("Choose a PNG, JPG or WEBP under 10 MB.", true);
      var reader = new FileReader();
      reader.onload = function () { logoEditor(reader.result, b.color, function (blob) {
        return upload("/api/admin/branding/avatar", new File([blob], "avatar.png", { type: blob.type || "image/png" })).then(function (r) {
          b.avatar_url = r.avatar_url; saved.avatar_url = r.avatar_url; drawAvatar(); draw(); toast("Avatar saved");
        }).catch(fail);
      }); };
      reader.readAsDataURL(chosen);
    });

    function radios(group, label, options, key) {
      var inputs = {};
      var row = h("div.radio-row", { role: "radiogroup", "aria-label": label }, options.map(function (o) {
        inputs[o[0]] = h("input", { type: "radio", name: group, value: o[0], checked: b[key] === o[0],
          onchange: function () { b[key] = o[0]; draw(); } });
        return h("label.inline", inputs[o[0]], o[1]);
      }));
      return { row: row, inputs: inputs };
    }
    var launcher = radios("br-launcher", "Chat button", [["icon", "Chat icon"], ["logo", "My logo"]], "launcher");
    var launcherRadios = launcher.inputs;
    var position = radios("br-position", "Button position", [["right", "Bottom right"], ["left", "Bottom left"]], "position");
    b.theme = b.theme || "site";
    var theme = radios("br-theme", "Light or dark", [["site", "Match my website"], ["auto", "Follow visitor's device"],
      ["light", "Always light"], ["dark", "Always dark"]], "theme");

    // --- attention: an animation around the chat button and a message above it (widget.js "attention") ---
    var ATT = { animate: true, style: "ripple", message_on: true, message: "Have a question? Chat with us.", text_color: "#1b1f24", bg_color: "#ffffff" };
    b.attention = Object.assign({}, ATT, b.attention || {});
    function A() { return b.attention; }
    function showClosed() { previewOpen(false); }
    var animSw = switchEl("Animate the chat button", A().animate, function (e) { A().animate = e.target.checked; showClosed(); draw(); });
    var styleIn = {};
    var styleRow = h("div.radio-row", { role: "radiogroup", "aria-label": "Animation style" },
      [["ripple", "Soft ripple"], ["pulse", "Gentle pulse"], ["float", "Floating"], ["glow", "Soft glow"], ["bounce", "Gentle bounce"]].map(function (o) {
        styleIn[o[0]] = h("input", { type: "radio", name: "br-att-style", value: o[0], checked: A().style === o[0],
          onchange: function () { A().style = o[0]; showClosed(); draw(); } });
        return h("label.inline", styleIn[o[0]], o[1]);
      }));
    ids.msg = uid(); ids.tc = uid(); ids.bg = uid();
    var msgSw = switchEl("Show a message above the chat button", A().message_on, function (e) { A().message_on = e.target.checked; showClosed(); draw(); });
    var msgIn = h("input", { type: "text", id: ids.msg, value: A().message, maxlength: 80, placeholder: "e.g. Need help? Chat with us!" });
    msgIn.addEventListener("input", function () { A().message = msgIn.value; showClosed(); draw(); });
    function colorField(id, label, key) {
      var pick = h("input.color-swatch", { type: "color", id: id, value: A()[key] });
      var code = h("input.mono", { type: "text", value: A()[key], maxlength: 7, spellcheck: "false", autocomplete: "off",
        "aria-label": label + " as a hex code", style: "max-width:110px" });
      pick.addEventListener("input", function () { A()[key] = pick.value; code.value = pick.value; showClosed(); draw(); });
      code.addEventListener("input", function () {
        var c = normHex(code.value);
        code.setAttribute("aria-invalid", c ? "false" : "true");
        if (c) { A()[key] = c; pick.value = c; showClosed(); draw(); }
      });
      code.addEventListener("blur", function () { code.value = A()[key]; code.setAttribute("aria-invalid", "false"); });
      return h("div.att-color", h("label", { for: id }, label), h("div.row", pick, code));
    }
    var lowContrast = h("p.small.warn-text", { role: "status" });
    var msgBox = h("div.stack.att-msg", msgIn,
      h("div.row.att-colors", colorField(ids.tc, "Text colour", "text_color"), colorField(ids.bg, "Background colour", "bg_color")),
      lowContrast);

    var save = h("button.btn.primary", { type: "submit" }, "Save branding");
    var form = h("form.card.stack", { onsubmit: function (e) {
      e.preventDefault();
      busy(save, api("PUT", "/api/admin/branding", {
        color: b.color, logo_url: b.logo_url || null, avatar_url: b.avatar_url || null,
        launcher: b.launcher, position: b.position, theme: b.theme,
        attention: { animate: !!A().animate, style: A().style, message_on: !!A().message_on, message: (A().message || "").trim(),
          text_color: A().text_color, bg_color: A().bg_color }
      }).then(function (r) { saved = r; b = Object.assign({}, r); drawLogo(); draw(); toast("Branding saved. It shows on your site within a few minutes."); }));
    } },
      h("div.field", h("label", null, "Start from your website",
        h("span.help", "We look at your home page for your brand colour and logo. Nothing changes until you save.")),
        h("div.row", detectBtn), found),
      h("div.field", h("label", { for: ids.color }, "Brand colour", hexHelp), h("div.row", picker, hex)),
      h("div.field", h("label", { for: ids.file }, "Logo", h("span.help", "PNG, JPG or WEBP, up to 10 MB. After choosing it you can zoom, move and trim it to fit the round badge.")),
        h("div.lp-row", logoBox, h("div.lp-actions", file, adjustBtn, uploadBtn, removeBtn))),
      h("div.field", h("label", { for: ids.avatar }, "Welcome message avatar", h("span.help", "This image appears in the chat window and is separate from the floating button logo.")),
        h("div.lp-row", avatarPreview, h("div.lp-actions", avatarFile, avatarUpload, avatarRemove))),
      h("div.field", h("label", null, "Chat button"), launcher.row),
      h("div.field", h("label", null, "Button position"), position.row),
      h("div.field", h("label", null, "Light or dark", h("span.help",
        "“Match my website” picks light or dark from your page's background, so the chat always fits in.")), theme.row),
      h("div.field", h("label", null, "Attention effect", h("span.help",
        "A gentle animation around the chat button so visitors notice it. It stops while the chat is open, and visitors whose device asks for less motion don't see it.")),
        animSw, styleRow),
      h("div.field", h("label", { for: ids.msg }, "Message above the button", h("span.help",
        "A short note in a bubble pointing at the chat button. Clicking it opens the chat; visitors can close it, and it stays closed for the rest of their visit.")),
        msgSw, msgBox),
      h("div.row.end", save));

    // --- live preview (plain DOM, mirrors widget.js) ---
    var pv = {
      stage: h("div.bp-stage", { "aria-hidden": "true" }),
      head: h("div.bp-head"), logo: h("img.bp-logo", { alt: "" }), title: h("b"),
      user: h("div.bp-m.bp-user", "Do you do free quotes?"),
      launch: h("div.bp-launch"),
      att: h("div.bp-att", h("i"), h("i")),
      tip: h("div.bp-tip", h("span"), h("span.bp-tip-x", { html: CLOSE_ICON }))
    };
    var close = h("span.bp-x", { html: CLOSE_ICON });
    pv.sub = h("small");
    pv.head.appendChild(pv.logo); pv.head.appendChild(h("div.bp-title", pv.title, pv.sub)); pv.head.appendChild(close);
    pv.greet = h("div.bp-m.bp-agent", "Hi! How can I help with your roof or gutters today?");
    var panel = h("div.bp-panel", pv.head,
      h("div.bp-log", pv.greet, pv.user,
        h("div.bp-m.bp-agent", "Yes, quotes are free and there's no obligation.")),
      h("div.bp-bar", h("span.bp-in", "Type your message…"), h("span.bp-send")));
    pv.stage.appendChild(panel); pv.stage.appendChild(pv.att); pv.stage.appendChild(pv.launch); pv.stage.appendChild(pv.tip);
    var desc = h("p.small.muted", { "aria-live": "polite" });
    // the preview shows the chat window open, or closed (just the button, its effect and the message)
    var pvOpen = true, pvBtns = {};
    var pvToggle = h("div.seg.bp-seg", { role: "group", "aria-label": "Preview" }, [["open", "Chat open"], ["closed", "Chat closed"]].map(function (o) {
      pvBtns[o[0]] = h("button", { type: "button", "aria-pressed": String((o[0] === "open") === pvOpen),
        onclick: function () { previewOpen(o[0] === "open"); } }, o[1]);
      return pvBtns[o[0]];
    }));
    function previewOpen(open) {
      pvOpen = open;
      pvBtns.open.setAttribute("aria-pressed", String(open)); pvBtns.closed.setAttribute("aria-pressed", String(!open));
      pv.stage.classList.toggle("closed", !open);
    }

    function draw() {
      var c = b.color, tc = b.text_color || textColorFor(c);
      pv.stage.style.setProperty("--c", c); pv.stage.style.setProperty("--tc", tc);
      logoBox.style.setProperty("--brand", c);   // the "On your colour" preview
      pv.stage.classList.toggle("left", b.position === "left");
      pv.title.textContent = bizName;
      pv.sub.textContent = (b.assistant_name || "").trim();
      pv.sub.hidden = !pv.sub.textContent;
      pv.logo.hidden = !b.avatar_url;
      if (b.avatar_url) pv.logo.src = b.avatar_url;
      clear(pv.greet);
      if (b.avatar_url) pv.greet.appendChild(h("img", { src: b.avatar_url, alt: "", style: "width:24px;height:24px;flex:none;border-radius:50%;object-fit:cover;margin-right:6px" }));
      pv.greet.appendChild(h("span", "Hi! How can I help with your roof or gutters today?"));
      pv.greet.style.display = b.avatar_url ? "flex" : "";
      clear(pv.launch);
      if (b.launcher === "logo" && b.logo_url) pv.launch.appendChild(h("img", { src: b.logo_url, alt: "" }));
      else pv.launch.appendChild(h("span", { html: CHAT_ICON }));
      var a = A(), msgOn = a.message_on && (a.message || "").trim();
      pv.att.className = "bp-att" + (a.animate && (a.style === "ripple" || a.style === "pulse") ? " " + a.style : "");
      ["float", "glow", "bounce"].forEach(function (style) {
        pv.stage.classList.toggle(style, !!(a.animate && a.style === style));
      });
      pv.tip.hidden = !msgOn;
      pv.tip.firstChild.textContent = (a.message || "").trim();
      pv.tip.style.setProperty("--tb", a.bg_color); pv.tip.style.setProperty("--tt", a.text_color);
      styleRow.hidden = !a.animate;
      msgBox.hidden = !a.message_on;
      var cr = contrastRatio(a.text_color, a.bg_color);
      lowContrast.textContent = a.message_on && cr < 4.5 ? "The text and background colours are hard to tell apart (contrast "
        + cr.toFixed(1) + ":1). Pick colours further apart so every visitor can read the message." : "";
      desc.textContent = "Preview: " + (b.launcher === "logo" && b.logo_url ? "logo" : "chat icon") + " button, bottom "
        + b.position + ", colour " + c + " with " + (tc === "#ffffff" ? "white" : "dark") + " text"
        + (a.animate ? ", " + { ripple: "soft ripple", pulse: "gentle pulse", float: "floating", glow: "soft glow", bounce: "gentle bounce" }[a.style] + " effect" : "")
        + (msgOn ? ", message “" + a.message.trim() + "”" : "") + ".";
    }

    var demo = "/demo/?key=" + encodeURIComponent(t.public_key || "") + "&open=1";
    var grid = h("div.brand-grid", form,
      h("section.card.stack.bp-card", h("div.row.between", h("h2", { style: "margin:0" }, "Live preview"), pvToggle), pv.stage, desc,
        h("p.small", h("a", { href: demo, target: "_blank", rel: "noopener" }, "Try it on the demo page"),
          h("span.muted", " (save first: the demo page shows your saved branding)"))));
    if (target) {
      root.appendChild(grid);
    } else {
      root.appendChild(h("div", header("Branding", "Make the chat button and window look like your business."), grid));
    }
    drawLogo(); drawAvatar(); draw();
  }

  // ---------- Test playground ----------
  var PATHS = {
    bank: ["Approved answer", "ok", "Your exact approved answer from the Answer Bank. This is the safest kind of reply."],
    fact: ["From your profile", "ok", "Built from a fact in your Business profile, quoted as written."],
    llm: ["AI-written", "warn", "Written by AI from your website pages, then checked against them. If it matters, save a fixed answer below so it's always worded your way."],
    fallback: ["Handed to your team", "bad", "It didn't have an approved answer, so it offered a callback instead of guessing. Add an answer so it can reply next time."],
    flow: ["Taking details", "info", "Part of the lead or booking questions (name, phone, postcode, a time)."],
    safety: ["Safety rule", "bad", "Emergency or safety wording. It follows your call forwarding rules and never gives safety advice."],
    greeting: ["Greeting", "info", "A standard greeting line in your chosen tone."],
    smalltalk: ["Small talk", "info", "A polite standard line, e.g. thanks or hello."],
    goodbye: ["Goodbye", "info", "A standard closing line."],
    handover: ["Waiting for the team", "violet", "A person from your team has the conversation, so the assistant stays quiet."],
    released: ["Back with the assistant", "info", "Your team handed the conversation back to the assistant."],
    voicemail: ["Voicemail", "warn", "The caller left a voicemail after nobody answered."]
  };
  var SCENARIOS = [
    ["Emergency", "Water is coming through my ceiling right now"],
    ["Prices", "How much does a new roof cost?"],
    ["Area", "Do you cover my area?"],
    ["Booking", "Can I book a roof inspection?"],
    ["Insurance", "Will you help with an insurance claim?"],
    ["Guarantee", "Do you give a guarantee on your work?"],
    ["Gutters", "How much is gutter cleaning?"],
    ["Off-topic", "Can you service my boiler?"]
  ];
  function pathInfo(p) { return PATHS[p] || [humanise(p || "reply"), "info", ""]; }

  function viewTest() {
    if (!me) {
      clear(main);
      skFill(main, skTest());
      refreshMe().then(viewTest).catch(fail);
      return;
    }
    var body = h("div");
    main.appendChild(h("div.test-page",
      h("div.ov-head",
        h("div", h("h1", "Test playground"),
          h("p.muted", "Talk to your assistant and inspect how it answers."))),
      body));
    body.classList.add("test-combined");
    testPreview(body);
  }

  function testPreview(box) {
    var device = read("va_test_device") || "desktop", dark = read("va_test_dark") === "1";
    var stage = h("div.tp-stage");
    function url() { return "/demo/?key=" + encodeURIComponent(me.public_key) + "&open=1" + (dark ? "&dark=1" : "&light=1"); }
    function segOf(label, opts, cur, on) {
      var g = h("div.seg.sm", { role: "group", "aria-label": label }, opts.map(function (o) {
        return h("button", { type: "button", "aria-pressed": String(o[0] === cur), onclick: function () {
          g.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.textContent === o[1])); });
          on(o[0]);
        } }, o[1]);
      }));
      return g;
    }
    function drawStage() {
      clear(stage);
      stage.className = "tp-stage " + device;
      stage.appendChild(h("div.tp-frame." + device,
        device === "desktop" ? h("div.tp-bar", h("i"), h("i"), h("i"), h("span", "yourwebsite.co.uk")) : h("div.tp-notch"),
        h("iframe", { src: url(), title: "Your assistant on a demo page", allow: "microphone; autoplay", style: "color-scheme:" + (dark ? "dark" : "light") })));
    }
    var open = h("a.btn.sm", { href: url(), target: "_blank", rel: "noopener" }, "Open in new tab");
    box.appendChild(h("div.card.tp",
      h("div.tp-tools",
        segOf("Device", [["desktop", "Desktop"], ["phone", "Phone"]], device, function (v) { device = v; store("va_test_device", v); drawStage(); }),
        segOf("Website colours", [["light", "Light website"], ["dark", "Dark website"]], dark ? "dark" : "light", function (v) {
          dark = v === "dark"; store("va_test_dark", dark ? "1" : "0"); open.href = url(); drawStage();
        }),
        h("span.grow"),
        h("span.muted.small", "Exactly what visitors see, using your saved branding."),
        open),
      stage));
    drawStage();
  }

  function testSimulator(box) {
    var session = null, selected = null, voiceMode = false, sending = false, turns = [];
    var msgs = h("div.tc-msgs", { role: "log", "aria-live": "polite", "aria-label": "Test conversation" });
    var input = h("textarea.tc-input", { rows: 1, placeholder: "Type a message as a customer…", "aria-label": "Message",
      oninput: grow, onkeydown: function (e) { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input.value); } } });
    var sendBtn = h("button.tc-send", { type: "submit", "aria-label": "Send", html:
      '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>' });
    var chips = h("div.tc-chips");
    var inspector = h("aside.card.tc-inspect", { "aria-label": "Reply details" });
    var player = new Audio(), playing = null;
    cleanups.push(function () { player.pause(); });
    var modeSeg = h("div.seg.sm", { role: "group", "aria-label": "Channel" }, [["chat", "Chat"], ["voice", "Voice"]].map(function (m) {
      return h("button", { type: "button", "aria-pressed": String(m[0] === "chat"), onclick: function () {
        voiceMode = m[0] === "voice";
        modeSeg.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.textContent === m[1])); });
        toast(voiceMode ? "Voice mode: replies are read out, using your phone rules" : "Chat mode");
      } }, m[1]);
    }));
    var resetBtn = h("button.icon-btn", { type: "button", title: "Start a new conversation", "aria-label": "Start a new conversation", onclick: reset }, icon("refresh", 17));
    var avatar = h("span.tc-av", ((me && me.display_name) || "A").charAt(0).toUpperCase());

    function grow() { input.style.height = "auto"; input.style.height = Math.min(140, input.scrollHeight) + "px"; }
    function scroll() { msgs.scrollTop = msgs.scrollHeight; }

    function bubbleAgent(t) {
      var info = me && me.conversation_diagnostics ? pathInfo(t.reply.path) : null;
      var play = h("button.tc-play", { type: "button", title: "Hear it", "aria-label": "Hear this reply", onclick: function (e) { e.stopPropagation(); speak(t, play); } }, icon("volume", 14));
      var el = h("div.tc-row.agent",
        h("div.tc-bubble", { tabindex: "0", role: "button", "aria-pressed": "false", onclick: function () { select(t); },
          onkeydown: function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(t); } } },
          h("div.tc-text", t.reply.text),
          info || voiceAvailable ? h("div.tc-meta",
            info ? h("span.path-pill." + info[1], info[0]) : null,
            h("span.grow"),
            voiceAvailable ? play : null) : null));
      t.el = el; return el;
    }
    function bubbleUser(text) { return h("div.tc-row.user", h("div.tc-bubble", h("div.tc-text", text))); }

    function select(t) {
      selected = t;
      msgs.querySelectorAll(".tc-row.agent .tc-bubble").forEach(function (b) { b.setAttribute("aria-pressed", "false"); b.classList.remove("sel"); });
      if (t && t.el) { var b = t.el.querySelector(".tc-bubble"); b.classList.add("sel"); b.setAttribute("aria-pressed", "true"); }
      drawInspector();
    }

    function speak(t, btn) {
      if (playing === t) { player.pause(); playing = null; btn.classList.remove("on"); return; }
      msgs.querySelectorAll(".tc-play.on").forEach(function (b) { b.classList.remove("on"); });
      btn.classList.add("on", "wait");
      (t.audio ? Promise.resolve(t.audio) : api("POST", "/api/admin/test/speak", { text: t.reply.text }).then(function (r) { t.audio = r.audio_url; return t.audio; }))
        .then(function (url) {
          btn.classList.remove("wait");
          player.src = url; playing = t;
          player.onended = function () { btn.classList.remove("on"); playing = null; };
          return player.play();
        }).catch(function (e) { btn.classList.remove("on", "wait"); playing = null; fail(e); });
    }

    function send(text) {
      text = (text || "").trim();
      if (!text || sending) return;
      sending = true; sendBtn.disabled = true;
      input.value = ""; grow();
      msgs.appendChild(bubbleUser(text));
      var typing = h("div.tc-row.agent", h("div.tc-bubble.typing", { "aria-label": "Assistant is typing" }, h("i"), h("i"), h("i")));
      msgs.appendChild(typing); scroll();
      api("POST", "/api/admin/test/chat", { session_id: session, text: text, channel: voiceMode ? "voice" : "chat" }).then(function (r) {
        session = r.session_id;
        var t = { asked: text, reply: r.reply, ms: r.ms, answer: r.answer, sources: r.sources || [] };
        turns.push(t);
        typing.replaceWith(bubbleAgent(t));
        scroll(); select(t);
        if (voiceMode && voiceAvailable) speak(t, t.el.querySelector(".tc-play"));
      }).catch(function (e) { typing.remove(); fail(e); })
        .then(function () { sending = false; sendBtn.disabled = false; input.focus(); });
    }

    function reset() {
      if (session) api("POST", "/api/admin/test/reset", { session_id: session }).catch(function () {});
      session = null; turns = []; selected = null; player.pause(); playing = null;
      clear(msgs); greet(); drawInspector(); input.focus();
    }

    var greeting = "", voiceAvailable = false;
    function greet() {
      msgs.appendChild(bubbleAgent({ asked: null, reply: { text: greeting, path: "greeting" }, ms: null, sources: [] }));
    }

    function drawInspector() {
      clear(inspector);
      if (!selected || !selected.asked) {
        var counts = {}; turns.forEach(function (t) { var k = pathInfo(t.reply.path)[1]; counts[k] = (counts[k] || 0) + 1; });
        var groups = [["ok", "Approved or fact"], ["warn", "AI-written"], ["bad", "Handed over"], ["info", "Details, small talk"]];
        inspector.appendChild(h("div.stack",
          h("h2", "How it answered"),
          h("p.muted.small", turns.length ? "Click any reply to see where it came from and improve it."
            : "Send a message or pick a scenario below. Each reply shows where it came from, so you can fix anything before customers see it."),
          turns.length ? h("div.tc-summary",
            h("div.tc-total", h("b", String(turns.length)), h("span.muted.small", turns.length === 1 ? "reply" : "replies")),
            h("div.tc-bars", groups.map(function (g) {
              var n = counts[g[0]] || 0;
              return h("div.tc-bar-row", h("span.small", g[1]), h("span.tc-bar", h("i." + g[0], { style: "width:" + (turns.length ? n / turns.length * 100 : 0) + "%" })), h("b.small", String(n)));
            }))) : null,
          h("div.tc-legend", Object.keys(PATHS).filter(function (k) { return ["bank", "fact", "llm", "fallback", "safety"].indexOf(k) !== -1; }).map(function (k) {
            var p = PATHS[k];
            return h("div", h("span.path-pill." + p[1], p[0]), h("span.muted.small", p[2]));
          })),
          h("p.tc-note", icon("shield", 15), h("span", "Test mode: no leads, bookings, alerts or unanswered questions are saved."))));
        return;
      }
      var t = selected, info = pathInfo(t.reply.path);
      var qIn = h("input", { type: "text", value: t.asked, "aria-label": "Customer question" });
      var aIn = h("textarea", { rows: 4, "aria-label": "Your answer" }); aIn.value = t.reply.path === "fallback" ? "" : t.reply.text;
      aIn.placeholder = "Write the answer you want customers to get…";
      var saveBtn = h("button.btn.primary.sm", { type: "button", onclick: function (e) {
        if (!aIn.value.trim()) return toast("Write the answer first", true);
        busy(e.currentTarget, api("POST", "/api/admin/answers", { questions: [qIn.value.trim() || t.asked], answer: aIn.value.trim(), status: "approved" })
          .then(function () {
            improve.hidden = true;
            toast("Answer saved. Publish to make it live.");
            refreshMe().catch(function () {});
          }));
      } }, "Save as approved answer");
      var improve = h("div.tc-improve", { hidden: true },
        h("label.small", "Customer asks"), qIn, h("label.small", "Your answer"), aIn,
        h("div.row.end", h("button.btn.sm.ghost", { type: "button", onclick: function () { improve.hidden = true; openImprove.hidden = false; } }, "Cancel"), saveBtn));
      var openImprove = h("button.btn.sm" + (info[1] === "ok" ? "" : ".primary"), { type: "button", onclick: function () { improve.hidden = false; openImprove.hidden = true; aIn.focus(); } },
        icon("edit", 14), info[1] === "ok" ? "Write a different answer" : "Write a better answer");

      inspector.appendChild(h("div.stack",
        h("div.spread", h("h2", "How it answered"), h("button.icon-btn", { type: "button", "aria-label": "Close details", onclick: function () { select(null); } }, icon("x", 16))),
        h("div.tc-verdict." + info[1], h("span.path-pill." + info[1], info[0]), h("p.small", info[2])),
        h("dl.tc-kv",
          h("dt", "Customer asked"), h("dd", "“" + t.asked + "”"),
          h("dt", "Response time"), h("dd", t.ms < 1000 ? t.ms + " ms" : (t.ms / 1000).toFixed(1) + " s",
            h("span.muted.small", t.ms <= 300 ? " · instant" : t.ms <= 1500 ? " · fast" : " · AI took a moment")),
          t.answer ? [h("dt", "Matched answer"), h("dd", h("a", { href: "#/answers" }, "“" + t.answer.question + "”"),
            t.answer.status && t.answer.status !== "approved" ? h("span.badge.warn", { style: "margin-left:6px" }, humanise(t.answer.status)) : null)] : null,
          (t.reply.actions || []).length ? [h("dt", "Next step"), h("dd", t.reply.actions.map(function (a) { return humanise(a.type || "action"); }).join(", "))] : null),
        t.sources.length ? h("div", h("h3", "Where it came from"), h("ul.tc-sources", t.sources.map(function (s) {
          return s.kind === "fact"
            ? h("li", h("span.src-ic", icon("profile", 14)), h("div", h("b.small", s.label), h("div.small.muted", s.value == null ? "Not set" : s.value)),
                h("a.small", { href: "#/profile" }, "Edit"))
            : h("li", h("span.src-ic", icon("globe", 14)), h("div.grow", h("b.small", s.title || s.url), h("div.small.muted.clamp", s.text)),
                s.url ? h("a.small", { href: s.url, target: "_blank", rel: "noopener" }, "Open") : null);
        }))) : null,
        ["flow", "greeting", "smalltalk", "goodbye"].indexOf(t.reply.path) !== -1
          ? h("p.tc-note", icon("help", 15), h("span", "It's asking for details now, so new questions are read as answers. ",
              h("button.link-btn", { type: "button", onclick: reset }, "Start a new conversation"), " to test another question."))
          : h("div", openImprove, improve)));
    }

    function drawChips(qr) {
      clear(chips);
      var seen = {};
      (qr || []).map(function (q) { return [null, q]; }).concat(SCENARIOS).forEach(function (s) {
        if (seen[s[1].toLowerCase()]) return; seen[s[1].toLowerCase()] = true;
        chips.appendChild(h("button.tc-chip", { type: "button", title: s[1], onclick: function () { send(s[1]); } },
          s[0] ? h("b", s[0]) : null, s[0] ? " " : null, s[1]));
      });
    }

    box.appendChild(h("div.tc",
      h("section.card.tc-chat",
        h("div.tc-head", avatar, h("div.grow", h("b", (me && me.display_name) || "Your assistant"),
          h("div.small.muted", h("span.live-dot"), "Test mode · nothing is saved")), modeSeg, resetBtn),
        msgs,
        h("div.tc-foot", chips,
          h("form.tc-compose", { onsubmit: function (e) { e.preventDefault(); send(input.value); } }, input, sendBtn),
          h("p.tc-hint", "Enter to send · Shift+Enter for a new line"))),
      me && me.conversation_diagnostics ? inspector : null));

    skFill(msgs, h("div", { style: "padding:14px" },
      h("div.tc-row.agent", sk("40px", 40, "round"), h("div.tc-bubble", { style: "width:65%" }, sk("100%", 38, "bubble")))));
    chips.appendChild(skWrap(h("div.row", { style: "gap:6px" }, [sk("110px", 28, "bubble"), sk("140px", 28, "bubble"), sk("120px", 28, "bubble")])));

    api("GET", "/api/admin/test/start").then(function (s) {
      clear(msgs);
      greeting = s.greeting; voiceAvailable = !!s.voice;
      if (!s.voice) modeSeg.hidden = true;
      greet(); drawChips(s.quick_replies);
    }).catch(fail);
    drawInspector();
    input.focus({ preventScroll: true });
  }

  // ---------- Phone number (Twilio) ----------
  // The assistant's number, missed calls from the business's own line, and what happens when a caller asks for a
  // person: who to ring and how (the ring plan), and what the assistant does when nobody is free.
  function viewPhone() {
    var box = h("div");
    main.appendChild(h("div", header("Phone number", "Let the assistant answer a real phone number and put callers through to your team."), box));
    skFill(box, skPhone());
    api("GET", "/api/admin/telephony").then(draw).catch(function (e) { if (unavailable(e)) comingSoon(box, "Phone calls"); else fail(e); });
    function draw(t) {
      clear(box);
      if (!t.feature) box.appendChild(h("div.notice", icon("lock", 16), h("span", "Phone numbers are part of the Pro plan. ", h("a", { href: "#/billing" }, "See plans"))));
      if (!t.configured) {
        box.appendChild(h("section.card", emptyState("phone", "Phone calls aren't connected on this server",
          "Whoever runs this platform needs to connect a phone provider (Twilio or SignalWire under Platform admin → Phone calls). Website chat, voice and website calls work without it.")));
        return;
      }
      var f = JSON.parse(JSON.stringify(t.flow || {}));
      var on = !!t.enabled;
      var save = h("button.btn.primary", { type: "button", disabled: !t.feature }, "Save");
      save.addEventListener("click", function () {
        busy(save, api("PUT", "/api/admin/telephony", { enabled: on, flow: f }).then(function (t2) {
          if (t2.notice) toast(t2.notice, true);
          else toast(on && t2.phone_number && !t.phone_number ? "Your number is " + t2.phone_number : "Phone settings saved");
          clear(box); draw(t2);
        }));
      });
      var choice = function (name, value, opts, onpick) {
        return h("div.cal-modes", { role: "radiogroup" }, opts.map(function (o) {
          var lab = h("label.cal-mode" + (value === o[0] ? ".on" : ""),
            h("input", { type: "radio", name: name, value: o[0], checked: value === o[0], onchange: function () {
              lab.parentNode.querySelectorAll(".cal-mode").forEach(function (x) { x.classList.remove("on"); });
              lab.classList.add("on"); onpick(o[0]);
            } }), h("div", h("b", o[1]), h("p.small.muted", o[2])));
          return lab;
        }));
      };

      // 1. the number
      box.appendChild(h("section.card.stack",
        h("div.spread", h("h2", "Your assistant's number"), h("span.status-pill." + (t.enabled && t.phone_number ? "ok" : "muted"), t.enabled && t.phone_number ? "Answering calls" : "Off")),
        t.phone_number
          ? h("div.field", h("label", null, "Phone number"), h("b.mono", t.phone_number))
          : h("p.muted.small", "You get a number automatically when you turn this on and save."),
        switchEl("Answer calls to this number with the assistant", on, function (e) { on = e.target.checked; }),
        t.phone_number ? h("p.small " + (t.connected ? "ok-text" : "muted"), t.connected ? "Connected: calls to this number come to the assistant." :
          "Not connected yet. Contact support and we'll connect it.") : null));

      // 2. missed calls from their own line
      var gsm = t.phone_number || "<assistant number>";
      var missedBody = h("div.stack", { hidden: !f.missed_calls },
        h("div.field", h("label", { for: "tel-main" }, "Your main number", h("span.help", "The number your customers call today.")),
          h("input", { id: "tel-main", type: "tel", value: f.business_number || "", placeholder: "+44 113 496 0001", oninput: function (e) { f.business_number = e.target.value.trim(); } })),
        h("div.ph-steps",
          h("b", "Then tell your phone to send unanswered calls to the assistant"),
          h("p.small.muted", "On most mobiles, dial these from the phone itself (the same codes work on EE, Vodafone, O2, Three and most US carriers on GSM, such as AT&T and T-Mobile):"),
          h("ul.ph-codes",
            h("li", h("code", "**61*" + gsm + "*11*20#"), h("span.small.muted", " not answered within 20 seconds")),
            h("li", h("code", "**67*" + gsm + "#"), h("span.small.muted", " when you're on another call")),
            h("li", h("code", "**62*" + gsm + "#"), h("span.small.muted", " when the phone is off or has no signal"))),
          h("p.small.muted", "Verizon: dial *71 followed by the number. Landlines and office phone systems: turn on “forward when not answered” in their settings, or ask your provider to set it up.")),
        h("div.field", h("label", { for: "tel-greet" }, "What the assistant says first (optional)",
          h("span.help", "Leave empty for: “Thanks for calling, and sorry we couldn't get to the phone…”")),
          h("textarea", { id: "tel-greet", rows: 2, maxlength: 400, value: f.missed_greeting || "", oninput: function (e) { f.missed_greeting = e.target.value; } })));
      box.appendChild(h("section.card.stack",
        h("h2", "Missed calls"),
        h("p.muted.small", "When nobody picks up on your main number, the call comes to the assistant instead of voicemail. It opens with an apology for the wait and helps from there."),
        switchEl("Send calls we miss on our main number to the assistant", f.missed_calls, function (e) { f.missed_calls = e.target.checked; missedBody.hidden = !f.missed_calls; }),
        missedBody));

      // 3. ringing the team
      var rings = h("div.stack");
      function drawRings() {
        clear(rings);
        (f.ring_numbers || []).forEach(function (n, i) {
          rings.appendChild(h("div.row.ph-ring", h("span.ph-n", String(i + 2)),
            h("input", { type: "tel", value: n, placeholder: "+44 7700 900123", "aria-label": "Team number " + (i + 2),
              oninput: function (e) { f.ring_numbers[i] = e.target.value.trim(); } }),
            h("button.btn.sm.ghost", { type: "button", "aria-label": "Remove", onclick: function () { f.ring_numbers.splice(i, 1); drawRings(); } }, icon("x", 14))));
        });
        if ((f.ring_numbers || []).length < 5) rings.appendChild(h("button.btn.sm", { type: "button", onclick: function () {
          f.ring_numbers = (f.ring_numbers || []).concat([""]); drawRings(); var ins = rings.querySelectorAll("input"); ins[ins.length - 1].focus();
        } }, icon("plus", 14), " Add a number"));
      }
      drawRings();
      var secs = h("select", { id: "tel-secs", onchange: function (e) { f.ring_seconds = Number(e.target.value); } },
        [10, 15, 20, 25, 30, 45].map(function (n) { return h("option", { value: n }, n + " seconds"); }));
      secs.value = String(f.ring_seconds || 20);
      var rounds = h("select", { id: "tel-rounds", "aria-describedby": "tel-rounds-help", onchange: function (e) { f.rounds = Number(e.target.value); } },
        [[1, "Once"], [2, "Twice"], [3, "Three times"]].map(function (o) { return h("option", { value: o[0] }, o[1]); }));
      rounds.value = String(f.rounds || 2);
      var known = Object.keys(t.team_numbers || {});
      box.appendChild(h("section.card.stack",
        h("h2", "When a caller asks for a person"),
        h("p.muted.small", "The caller stays on the line while the assistant rings your team. ",
          "It rings first the number your ", h("a", { href: "#/forwarding" }, "Call forwarding"), " rules pick" + (known.length ? " (" + known.map(humanise).join(", ").toLowerCase() + ")" : "") + ", then these:"),
        rings,
        choice("ring-mode", f.ring_mode, [
          ["in_turn", "One at a time", "Each number rings in turn. Good when one person usually takes calls."],
          ["all_at_once", "Everyone at once", "All the numbers ring together; the first to pick up gets the call."]], function (v) { f.ring_mode = v; }),
        h("div.grid2.ph-timing", h("div.field", h("label", { for: "tel-secs" }, "Ring each for"), secs),
          h("div.field", h("label", { for: "tel-rounds" }, "Go round the list"), rounds,
            h("span.help", { id: "tel-rounds-help" }, "Between rounds the caller hears “Still trying to reach someone for you”."))),
        switchEl("Ask whoever answers to press 1 to take the call", f.screening, function (e) { f.screening = e.target.checked; }),
        h("p.small.muted", "They hear who's calling and why first. If a voicemail picks up or they're busy, the next number is tried, so a customer is never left talking to a voicemail.")));

      // 4. nobody free
      var when = h("select", { id: "tel-within", onchange: function (e) { f.callback_within_minutes = Number(e.target.value); } },
        [[30, "Within 30 minutes"], [60, "Within the hour"], [120, "Within 2 hours"], [240, "Within 4 hours"]].map(function (o) { return h("option", { value: o[0] }, o[1]); }));
      when.value = String(f.callback_within_minutes || 60);
      var cb = h("div.stack", { hidden: f.fallback !== "ai_callback" },
        h("div.grid2",
          h("div.field", h("label", { for: "tel-within" }, "During office hours, promise a call back", h("span.help", "Outside office hours it promises the next time you open.")), when),
          h("div.field", h("label", { for: "tel-promise" }, "Or always say (optional)", h("span.help", "e.g. “by the end of the day”")),
            h("input", { id: "tel-promise", type: "text", maxlength: 120, value: f.callback_promise || "", oninput: function (e) { f.callback_promise = e.target.value; } }))),
        h("div.ph-say", icon("phone", 14), h("span", "Right now it would say: “Sorry, our experts are all with customers right now. I'll make sure one of them calls you back ",
          h("b", t.callback_example), ".” Then it takes their details and sends them to you.")));
      box.appendChild(h("section.card.stack",
        h("h2", "If nobody can take it"),
        choice("fallback", f.fallback, [
          ["ai_callback", "The assistant promises a call back (recommended)", "It comes back on the line, says when your team will call, and takes their details for you."],
          ["voicemail", "Voicemail", "The caller leaves a message after the tone, and it's emailed to you."]], function (v) { f.fallback = v; cb.hidden = v !== "ai_callback"; }),
        cb));

      box.appendChild(h("div.sticky-save", h("span.muted.small", "Changes apply to the next call."), save));
    }
  }

  // ---------- Team ----------
  var ROLE_LABEL = { owner: "Owner", manager: "Manager", rep: "Rep" };
  function viewTeam() {
    var box = h("div");
    main.appendChild(h("div", header("Team", "Who can use this dashboard, and what they can do."), box));
    function load() { api("GET", "/api/admin/team").then(draw).catch(fail); }
    function draw(t) {
      clear(box);
      if (me && !me.has_login) box.appendChild(ownerLoginCard());
      var multiSwitch = switchEl("Let your team use this dashboard", t.multi_user, function (e) {
        var on = e.target.checked;
        var sw = e.target;
        function apply() { api("PUT", "/api/admin/team/settings", { multi_user: on }).then(function (t2) { toast(on ? "Team members turned on" : "Team members turned off"); draw(t2); }).catch(function (err) { sw.checked = !on; fail(err); }); }
        if (!on) return apply();
        sw.checked = false;
        ask({ title: "Turn on team members?", icon: "users", ok: "Turn on",
          text: "You'll be able to invite people and choose what each of them can do.",
          note: "Nobody is added until you invite them."
        }).then(function (ok) { if (ok) { sw.checked = true; apply(); } });
      });
      box.appendChild(h("section.card", h("div.spread", h("div", h("h2", "Team members"),
        h("p.muted.small", t.multi_user ? "Invite people and pick a role for each. You can change it any time."
          : "Off by default: most small businesses just need one login. Turn it on when you want to add someone.")), multiSwitch)));
      if (!t.multi_user) return;
      var email = h("input", { type: "email", placeholder: me && me.region === "us" ? "name@yourcompany.com" : "name@yourcompany.co.uk", "aria-label": "Email", required: true });
      var name = h("input", { type: "text", placeholder: "Name (optional)", "aria-label": "Name" });
      var role = h("select", { "aria-label": "Role" }, ["rep", "manager", "owner"].map(function (r) { return h("option", { value: r }, ROLE_LABEL[r]); }));
      var inviteBtn = h("button.btn.primary", { type: "submit" }, "Invite");
      box.appendChild(h("section.card.table-card",
        h("form.invite", { onsubmit: function (e) {
          e.preventDefault();
          busy(inviteBtn, api("POST", "/api/admin/team/invite", { email: email.value, name: name.value, role: role.value }).then(function (r) {
            draw(r); if (r.temp_password) showTempPassword(r.email, r.temp_password); else toast(r.message);
          }));
        } }, email, name, h("div.tb-select", role), inviteBtn,
          t.limit ? h("span.muted.small", (t.members.length + (t.invites || []).length) + " of " + t.limit + " users on your plan") : null),
        h("div.table-wrap", h("table.dt.static",
          h("thead", h("tr", h("th", "Person"), h("th", "Role"), h("th", "Status"), h("th", "Last login"), h("th", ""))),
          h("tbody", t.members.map(function (m) {
            var sel = h("select", { "aria-label": "Role for " + m.email, onchange: function () {
              api("PATCH", "/api/admin/team/" + m.id, { role: sel.value }).then(function (t2) { toast("Role updated"); draw(t2); }).catch(function (e) { fail(e); load(); });
            } }, ["owner", "manager", "rep"].map(function (r) { return h("option", { value: r }, ROLE_LABEL[r]); }));
            sel.value = m.role;
            var isMe = me && me.user && me.user.id === m.user_id;
            return h("tr",
              h("td", h("div.cell-person", avatarEl(m.name || m.email), h("div", h("b", (m.name || m.email.split("@")[0]) + (isMe ? " (you)" : "")), h("span.small.muted", m.email)))),
              h("td", h("div.tb-select", sel)),
              h("td", m.pending ? h("span.status-pill.warn", "Invited") : h("span.status-pill.ok", "Active")),
              h("td.small.muted", m.last_login_at ? ago(m.last_login_at) : "Never"),
              h("td", { style: "text-align:right" }, isMe ? null : h("button.btn.sm.ghost.danger", { type: "button", onclick: function (e) {
                var t2;
                ask({ title: "Remove " + (m.name || m.email) + "?", tone: "danger", icon: "userx", ok: "Remove",
                  text: m.email + " loses access to this business straight away.",
                  note: "You can invite them again later.",
                  action: function () { return api("DELETE", "/api/admin/team/" + m.id).then(function (r) { t2 = r; }); }
                }).then(function (ok) { if (ok) { toast(m.email + " removed"); draw(t2); } });
              } }, "Remove")));
          }).concat((t.invites || []).map(function (inv) {
            return h("tr",
              h("td", h("div.cell-person", avatarEl(inv.name || inv.email), h("div", h("b", inv.name || inv.email.split("@")[0]), h("span.small.muted", inv.email)))),
              h("td", h("span.small", ROLE_LABEL[inv.role])),
              h("td", h("span.status-pill.warn", { title: "They already have an account: they join when they accept" }, "Invitation sent")),
              h("td.small.muted", "Sent " + ago(inv.sent_at)),
              h("td", { style: "text-align:right" }, h("button.btn.sm.ghost", { type: "button", onclick: function (e) {
                busy(e.currentTarget, api("DELETE", "/api/admin/team/invites/" + encodeURIComponent(inv.id)).then(function (t2) { toast("Invitation cancelled"); draw(t2); }));
              } }, "Cancel")));
          })))))));
      box.appendChild(h("section.card", h("h2", "What each role can do"), h("div.roles", Object.keys(t.roles).map(function (r) {
        return h("div.role-card", h("span.status-pill." + ({ owner: "violet", manager: "info", rep: "muted" })[r], ROLE_LABEL[r]), h("p.small", t.roles[r]));
      }))));
    }
    load();
  }
  function showTempPassword(email, pw) {
    var body = clear(document.getElementById("dialog-body")), dlg = document.getElementById("dialog");
    var text = "Log in at " + location.origin + "/login\nEmail: " + email + "\nOne-time password: " + pw;
    body.appendChild(h("div.stack",
      h("h2", { id: "dialog-title", style: "margin-top:0" }, "Invitation ready"),
      h("p", "Send these details to " + email + ". They'll choose their own password when they first log in. The one-time password is shown only now."),
      h("pre", text),
      h("div.row.end", copyBtn(function () { return text; }), h("button.btn.primary", { type: "button", onclick: function () { dlg.close(); } }, "Done"))));
    if (!dlg.open) dlg.showModal();
  }
  function ownerLoginCard() {
    var email = h("input", { type: "email", id: "ol-email", autocomplete: "email", required: true });
    var pw = h("input", { type: "password", id: "ol-pw", autocomplete: "new-password", minlength: 10, required: true });
    var btn = h("button.btn.primary", { type: "submit" }, "Save my login");
    return h("form.card.stack", { onsubmit: function (e) {
      e.preventDefault();
      busy(btn, api("POST", "/api/admin/account/login", { email: email.value, password: pw.value }).then(function () {
        toast("Login saved. Use your email and password next time."); return refreshMe();
      }).then(function () { go("team"); }));
    } },
      h("h2", "Log in with email instead of a key"),
      h("p.muted.small", "You're using your dashboard key. Add an email and password for yourself; the key keeps working as a backup."),
      h("div.grid2.tight", h("div.field", h("label", { for: "ol-email" }, "Email"), email),
        h("div.field", h("label", { for: "ol-pw" }, "Password", h("span.help", "At least 10 characters.")), withPasswordToggle(pw))),
      h("div.row.end", btn));
  }

  // ---------- Plan & billing ----------
  var BILL_STATUS = { pending: ["Not live yet", "warn"], trialing: ["Free trial", "info"], active: ["Active", "ok"], past_due: ["Payment due", "bad"], paused: ["Paused", "warn"], canceled: ["Cancelled", "muted"], none: ["No plan", "muted"] };
  function money(cents, cur) {
    if (cents == null) return "";
    try { return new Intl.NumberFormat(undefined, { style: "currency", currency: (cur || "gbp").toUpperCase(), maximumFractionDigits: cents % 100 ? 2 : 0 }).format(cents / 100); }
    catch (e) { return (cents / 100).toFixed(2); }
  }
  function comingSoon(box, what) {
    box.appendChild(h("div.card", emptyState("card", what + " is being set up", "This part of your account isn't switched on on this server yet.")));
  }
  // ---------- pause, and the cancel steps ----------
  // Cancelling is always 3 short steps at most (why → an offer that fits → confirm), with "Continue to cancel"
  // visible at every step. Clicking outside or pressing Esc just closes it; nothing changes until they confirm.
  function day(d) { return d ? new Date(d).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" }) : ""; }
  var CANCEL_REASONS = [
    ["too_expensive", "It costs too much right now"], ["not_enough_use", "I'm not getting enough calls or chats"],
    ["seasonal", "It's a quiet time of year"], ["wrong_answers", "It gave answers I wasn't happy with"],
    ["missing_feature", "It's missing something I need"], ["switching", "I'm moving to another tool"], ["other", "Something else"]];

  function flowDialog() {
    var dlg = document.getElementById("dialog"), body = clear(document.getElementById("dialog-body"));
    dlg.classList.add("flow");
    function outside(e) { if (e.target === dlg) dlg.close(); }
    function closed() { dlg.removeEventListener("click", outside); dlg.removeEventListener("close", closed); dlg.classList.remove("flow"); }
    dlg.addEventListener("click", outside);
    dlg.addEventListener("close", closed);
    if (!dlg.open) dlg.showModal();
    return { dlg: dlg, body: body };
  }
  function monthsPicker(months, cur, on) {
    var g = h("div.seg.pause-len", { role: "radiogroup", "aria-label": "How long" }, months.map(function (m) {
      return h("button", { type: "button", role: "radio", "aria-checked": String(m === cur), onclick: function () {
        g.querySelectorAll("button").forEach(function (x, i) { x.setAttribute("aria-checked", String(months[i] === m)); }); on(m);
      } }, m + (m === 1 ? " month" : " months"));
    }));
    return g;
  }
  function pauseOffer(b, done, dlg, compact) {
    var months = b.pause_months || [1, 2, 3], m = months[0];
    var start = b.current_period_end && new Date(b.current_period_end) > new Date() ? new Date(b.current_period_end) : new Date();
    var info = h("p.small.muted");
    function upd() { info.textContent = "Pauses on " + day(start.toISOString()) + ", restarts on " + day(new Date(+start + m * 30 * 864e5).toISOString()) + "."; }
    upd();
    var go = h("button.btn.primary", { type: "button", onclick: function (e) {
      busy(e.currentTarget, api("POST", "/api/admin/billing/pause", { months: m }).then(function (b2) {
        dlg.close(); toast("Your plan will pause on " + day(start.toISOString()) + ". Nothing is charged while it's paused."); done(b2);
      }));
    } }, "Pause my plan");
    return h("div.offer" + (compact ? ".compact" : ""),
      h("div.offer-ic", icon("clock", 18)),
      h("div.grow",
        h("b", compact ? "Or take a break" : "Take a break instead"),
        h("p.small", "Pause for up to 3 months. You're not charged while it's paused, and your answers, leads and settings stay just as they are. It switches back on by itself."),
        monthsPicker(months, m, function (v) { m = v; upd(); }), info,
        h("div.row", go)));
  }

  /** Plan settings (the gear on the plan card): billing details, pause (recommended) and, last, ending the plan. */
  function managePlan(b, done) {
    var f = flowDialog();
    var canCancel = !b.cancel_at_period_end && !b.pause && (b.status === "active" || b.status === "trialing" || b.status === "past_due");
    f.body.appendChild(h("div.stack.manage",
      h("h2", { id: "dialog-title", style: "margin-top:0" }, "Plan settings"),
      h("div.mp-row", h("div.grow", h("b", (b.plan && b.plan.name) || "Your plan"),
        h("span.small.muted", b.pause ? "Paused until " + day(b.pause.resumes_at)
          : b.cancel_at_period_end ? "Ends on " + day(b.current_period_end)
          : b.status === "trialing" ? "Free trial until " + day(b.trial_ends_at)
          : b.current_period_end ? "Renews on " + day(b.current_period_end) + (b.interval === "year" ? " · billed yearly" : " · billed monthly") : "")),
        b.provider && b.provider !== "manual" ? h("button.btn.sm", { type: "button", onclick: function (e) {
          busy(e.currentTarget, api("POST", "/api/admin/billing/portal").then(function (r) { if (r.url) location.href = r.url; else toast(r.message || "Not available"); }));
        } }, "Invoices & payment") : null),
      b.can_pause ? h("div.mp-row.rec", h("div.offer-ic", icon("clock", 18)), h("div.grow",
          h("b", "Pause your plan ", h("span.rec-tag", "Recommended")),
          h("span.small.muted", "Take 1 to 3 months off. Nothing is charged, nothing is deleted, and it switches back on by itself.")),
        h("button.btn.primary.sm", { type: "button", onclick: function () { pauseDialog(b, done); } }, "Pause")) : null,
      canCancel ? h("div.mp-row.end-zone", h("div.grow",
          h("b", "End your plan"),
          h("span.small.muted", "We recommend pausing instead, so you can come back and see how it's doing without setting anything up again.")),
        h("button.btn.sm.ghost.danger", { type: "button", onclick: function () { cancelFlow(b, done); } }, "Cancel plan")) : null,
      h("div.row.end", h("button.btn.ghost", { type: "button", onclick: function () { f.dlg.close(); } }, "Close"))));
  }

  function pauseDialog(b, done) {
    var f = flowDialog(), months = b.pause_months || [1, 2, 3], m = months[0], step = 1;
    var start = b.current_period_end && new Date(b.current_period_end) > new Date() ? new Date(b.current_period_end) : new Date();
    function back() { return new Date(+start + m * 30 * 864e5); }
    function draw() {
      clear(f.body);
      var box = h("div.stack", h("div.flow-steps", [1, 2].map(function (n) { return h("i", { class: n <= step ? "on" : "" }); }), h("span.small.muted", "Step " + step + " of 2")));
      if (step === 1) {
        var info = h("p.small.muted");
        function upd() { info.textContent = "Pauses on " + day(start) + ", back on " + day(back()) + "."; }
        upd();
        box.appendChild(h("h2", { id: "dialog-title", style: "margin:0" }, "How long do you need?"));
        box.appendChild(h("p.small", "Your plan keeps running until the end of what you've paid for, then takes a break."));
        box.appendChild(monthsPicker(months, m, function (v) { m = v; upd(); }));
        box.appendChild(info);
        box.appendChild(h("div.row.flow-foot", h("button.btn.ghost", { type: "button", onclick: function () { f.dlg.close(); } }, "Not now"), h("span.grow"),
          h("button.btn.primary", { type: "button", onclick: function () { step = 2; draw(); } }, "Continue")));
      } else {
        box.appendChild(h("h2", { id: "dialog-title", style: "margin:0" }, "Pause for " + m + (m === 1 ? " month?" : " months?")));
        box.appendChild(h("ul.flow-facts",
          h("li", icon("check", 15), h("span", "Everything keeps working until ", h("b", day(start)), ".")),
          h("li", icon("clock", 15), h("span", "From then until ", h("b", day(back())), ", you're not charged and only website chat keeps answering.")),
          h("li", icon("shield", 15), h("span", "Your answers, leads, settings and phone number are kept.")),
          h("li", icon("refresh", 15), h("span", "It switches back on by itself on ", h("b", day(back())), ", or restart it sooner from this page."))));
        box.appendChild(h("div.row.flow-foot", h("button.btn.ghost", { type: "button", onclick: function () { step = 1; draw(); } }, "Back"), h("span.grow"),
          h("button.btn.primary", { type: "button", onclick: function (e) {
            busy(e.currentTarget, api("POST", "/api/admin/billing/pause", { months: m }).then(function (b2) {
              f.dlg.close(); toast("Your plan will pause on " + day(start) + "."); done(b2);
            }));
          } }, "Confirm pause")));
      }
      f.body.appendChild(box);
    }
    draw();
  }

  function cancelFlow(b, done) {
    var f = flowDialog(), step = 1, reason = null, details = "";
    var ends = day(b.current_period_end || b.trial_ends_at), u = b.usage || {};
    function steps() {
      return h("div.flow-steps", [1, 2, 3].map(function (n) { return h("i", { class: n <= step ? "on" : "" }); }),
        h("span.small.muted", "Step " + step + " of 3"));
    }
    function keep() { return h("button.btn.ghost", { type: "button", onclick: function () { f.dlg.close(); toast("Glad you're staying"); } }, "Keep my plan"); }
    function draw() {
      clear(f.body);
      var box = h("div.stack", steps());
      if (step === 1) {
        var cont = h("button.btn", { type: "button", disabled: !reason, onclick: function () { step = 2; draw(); } }, "Continue");
        box.appendChild(h("h2", { id: "dialog-title", style: "margin:0" }, "Before you go, can we ask why?"));
        box.appendChild(h("p.muted.small", "Pick the closest one. It helps us make Reyoz better."));
        box.appendChild(h("div.reasons", { role: "radiogroup", "aria-label": "Reason" }, CANCEL_REASONS.map(function (r) {
          return h("label.reason", h("input", { type: "radio", name: "cancel-reason", value: r[0], checked: reason === r[0], onchange: function () {
            reason = r[0]; cont.disabled = false;
          } }), h("span", r[1]));
        })));
        box.appendChild(h("div.row.flow-foot", keep(), h("span.grow"), cont));
      } else if (step === 2) {
        var txt = h("textarea", { rows: 3, placeholder: reason === "missing_feature" ? "What do you need it to do?" : "Anything else we should know? (optional)", maxlength: 1000 });
        txt.value = details; txt.addEventListener("input", function () { details = txt.value; });
        box.appendChild(h("h2", { id: "dialog-title", style: "margin:0" }, "We recommend pausing, not cancelling"));
        if (u.messages || u.call_minutes) box.appendChild(h("div.mp-stat", icon("chat", 16), h("span", "This period your assistant has answered ",
          h("b", (u.messages || 0).toLocaleString() + " messages"), u.call_minutes ? h("span", " and ", h("b", u.call_minutes + " call minutes")) : null,
          ". Cancelling stops the calls, bookings and alerts.")));
        if (reason === "wrong_answers") {
          box.appendChild(h("div.offer.compact", h("div.offer-ic", icon("book", 18)), h("div.grow",
            h("b", "Every answer can be changed"),
            h("p.small", "Set the exact wording in the Answer Bank. It only ever uses answers you approve."),
            h("div.row", h("a.btn.sm", { href: "#/answers", onclick: function () { f.dlg.close(); } }, "Open Answer Bank")))));
        }
        if (b.can_pause) box.appendChild(h("div.offer", h("div.offer-ic", icon("clock", 18)), h("div.grow",
          h("b", "Pause instead ", h("span.rec-tag", "Recommended")),
          h("p.small", "Take 1 to 3 months off. You're not charged, nothing is deleted, and when it's back on you can see how it's doing with no setting up."),
          h("div.row", h("button.btn.primary", { type: "button", onclick: function () { pauseDialog(b, done); } }, "Pause my plan")))));
        if (b.status === "trialing") box.appendChild(h("p.small.muted", "You're on a free trial, so cancelling costs nothing."));
        box.appendChild(h("div.field", h("label", null, reason === "missing_feature" ? "What's missing?" : "Anything else? ", h("span.help", "We read every one.")), txt));
        box.appendChild(h("div.row.flow-foot", keep(), h("span.grow"),
          h("button.btn", { type: "button", onclick: function () { step = 3; draw(); } }, "Continue to cancel")));
      } else {
        var word = "CANCEL";
        var typed = h("input", { type: "text", autocomplete: "off", spellcheck: "false", "aria-label": "Type " + word + " to confirm", placeholder: word });
        var go = h("button.btn.danger-solid", { type: "button", disabled: true, onclick: function (e) {
          busy(e.currentTarget, api("POST", "/api/admin/billing/cancel", { reason: reason, details: details || null }).then(function (b2) {
            f.dlg.close(); toast("Your plan will end on " + ends + ". You can keep it any time before then."); done(b2);
          }));
        } }, "Cancel my plan");
        typed.addEventListener("input", function () { go.disabled = typed.value.trim().toUpperCase() !== word; });
        box.appendChild(h("h2", { id: "dialog-title", style: "margin:0" }, "Cancel your plan?"));
        box.appendChild(h("ul.flow-facts",
          h("li", h("span.flow-fact-ic.ok", icon("check", 14)), h("span", "Everything keeps working until ", h("b", ends), ". You won't be charged again.")),
          h("li", h("span.flow-fact-ic.bad", icon("x", 14)), h("span", "After that, calls, bookings, alerts and your phone line stop. Website chat keeps answering.")),
          h("li", h("span.flow-fact-ic.info", icon("shield", 14)), h("span", "Your answers, leads and settings are kept, so you can restart any time.")),
          b.can_pause ? h("li", h("span.flow-fact-ic.warn", icon("clock", 14)), h("span", "Not sure? ", h("a", { href: "#", onclick: function (e) { e.preventDefault(); pauseDialog(b, done); } }, "Pause instead"), ", and decide later.")) : null));
        box.appendChild(h("div.field", h("label", null, "Type ", h("b", word), " to confirm"), typed));
        box.appendChild(h("div.row.flow-foot", keep(), h("span.grow"), go));
        setTimeout(function () { typed.focus(); }, 30);
      }
      f.body.appendChild(box);
    }
    draw();
  }

  function viewBilling(args) {
    var pick = planPick(), box = h("div"), interval = pick && pick.interval === "year" ? "year" : "month", coupon = null, couponDesc = "", couponDraft = "", back = (args || [])[0];
    main.appendChild(h("div", header("Plan & billing", "Your plan, what's included, and how much you've used."), box));
    if (back === "done") {   // back from checkout; the payment provider's webhook can land a few seconds later
      toast("Thanks! Your plan is being switched on.");
      [3000, 8000].forEach(function (ms) { timers.push(setTimeout(function () { load(); refreshMe().catch(function () {}); }, ms)); });
    } else if (back === "cancelled") toast("Checkout cancelled. Nothing was charged.");
    if (back) history.replaceState(null, "", "#/billing");
    function load() {
      api("GET", "/api/admin/billing").then(draw).catch(function (e) { clear(box); if (unavailable(e)) comingSoon(box, "Billing"); else fail(e); });
    }
    function draw(b) {
      clear(box);
      var st = BILL_STATUS[b.status] || BILL_STATUS.none, labels = b.feature_labels || {};
      if (b.test_mode) box.appendChild(h("div.notice", icon("alert", 16), h("span", "Test mode: plans switch on straight away and nothing is charged.")));
      if (b.needs_card) {
        box.appendChild(h("section.card.trial-start",
          h("span.trial-ic", icon("card", 22)),
          h("div.grow", h("h2", "Put your assistant live"),
            h("p", "Choose a plan below. Your assistant starts answering on your website as soon as your payment goes through. "
              + "Until then you can keep testing it for free in the Test playground."),
            h("ul.trial-points",
              h("li", icon("check", 15), "Card details are handled securely by our payment provider"),
              h("li", icon("check", 15), "Change, pause or cancel your plan from this page")))));
      }
      if (b.must_move && b.plan && b.plan.id) {   // their payment provider was retired (app/billing/service.py must_move)
        box.appendChild(h("section.card.trial-start",
          h("span.trial-ic", icon("card", 22)),
          h("div.grow", h("h2", "Please re-enter your card to keep your plan"),
            h("p", "We've moved to a new payment provider. Your plan and everything in it stay exactly the same."
              + (b.current_period_end ? " You won't be charged until " + day(b.current_period_end) + ", when your current period ends." : "")),
            h("ul.trial-points",
              h("li", icon("check", 15), "Same plan, same price"),
              h("li", icon("check", 15), "Your old payment method is cancelled automatically, so you're never charged twice")),
            h("button.btn.primary", { type: "button", style: "margin-top:12px", onclick: function (e) {
              busy(e.currentTarget, api("POST", "/api/admin/billing/checkout", { plan_id: b.plan.id, interval: b.interval || "month" })
                .then(function (r) { if (r.url) location.href = r.url; else load(); }));
            } }, "Re-enter card"))));
      }
      var daysLeft = b.trial_ends_at ? Math.max(0, Math.ceil((new Date(b.trial_ends_at) - Date.now()) / 864e5)) : null;
      var actions = h("div.row",
        b.provider && b.provider !== "manual" && b.status !== "none" ? h("button.btn", { type: "button", onclick: function (e) {
          busy(e.currentTarget, api("POST", "/api/admin/billing/portal").then(function (r) { if (r.url) location.href = r.url; else toast(r.message || "Not available"); }));
        } }, "Invoices & payment method") : null,
        b.pause ? h("button.btn.primary", { type: "button", onclick: function (e) {
          busy(e.currentTarget, api("POST", "/api/admin/billing/unpause").then(function (b2) {
            toast(new Date(b.pause.starts_at) > new Date() ? "Pause cancelled. Your plan carries on as normal." : "Welcome back! Your plan is running again."); draw(b2);
          }));
        } }, new Date(b.pause.starts_at) > new Date() ? "Don't pause" : "Restart now") : null,
        b.cancel_at_period_end && (b.status === "active" || b.status === "trialing" || b.status === "past_due")
          ? h("button.btn.primary", { type: "button", onclick: function (e) {
            busy(e.currentTarget, api("POST", "/api/admin/billing/resume").then(function (b2) { toast("Your plan will continue"); draw(b2); }));
          } }, "Keep my plan") : null,
        null);
      box.appendChild(h("div.bill-top",
        h("section.card.bill-plan",
          h("div.spread", h("div", h("span.muted.small", "Current plan"),
            h("div.row", { style: "gap:8px;align-items:center" },
              h("h2.bill-name", b.needs_card ? "No plan yet" : (b.plan && b.plan.name) || "No plan"),
              !b.needs_card && b.plan && b.plan.id === "business" ? h("span.badge.ok", { style: "font-size:11px;font-weight:600" }, "All features unlocked") : null)),
            h("div.row", h("span.status-pill." + st[1], st[0]),
              (b.status === "active" || b.status === "trialing" || b.status === "past_due" || b.status === "paused")
                ? h("button.icon-btn.manage-plan", { type: "button", "aria-label": "Manage plan", title: "Manage plan", onclick: function () { managePlan(b, draw); } }, icon("gear", 18)) : null)),
          b.needs_card ? h("p.muted.small", "You're testing for free. Choose a plan below to put your assistant live on your website.") : null,
          !b.needs_card && b.plan && b.plan.id === "business" ? h("p.muted.small", "You're on our most complete tier with live phone calls, voice cloning, and custom chat memory.") : null,
          !b.needs_card && b.plan && b.plan.price ? h("p.bill-price", money(b.plan.price[b.interval || "month"], b.plan.currency), h("span.muted", " / " + (b.interval === "year" ? "year" : "month"))) : null,
          h("p.muted.small", b.pause ? (new Date(b.pause.starts_at) > new Date()
              ? "Pauses on " + day(b.pause.starts_at) + " and restarts on " + day(b.pause.resumes_at) + ". Nothing is charged while paused."
              : "Paused until " + day(b.pause.resumes_at) + ". It restarts on its own, or restart now. Nothing is charged while paused.")
            : b.status === "trialing" && daysLeft != null ? daysLeft + " day" + (daysLeft === 1 ? "" : "s") + " left in your free trial."
            : b.cancel_at_period_end ? "Ends on " + day(b.current_period_end) + "."
            : b.current_period_end ? "Renews on " + day(b.current_period_end) + "." : ""),
          b.discount ? h("div.discount", icon("gift", 14), h("span", b.discount.description + (b.discount.ends_at ? " · until " + when(b.discount.ends_at) : ""))) : null,
          actions),
        h("section.card.bill-usage", h("h3", "This month"), usageBar("Messages", b.usage.messages, b.plan && b.plan.limits.messages_per_month),
          usageBar("Call minutes", b.usage.call_minutes, b.plan && b.plan.limits.call_minutes_per_month),
          usageBar("Team members", b.usage.seats, b.plan && b.plan.limits.seats),
          b.credits && b.credits.balance_cents ? h("div.credit", h("span.muted.small", "Account credit"), h("b", money(b.credits.balance_cents, b.credits.currency))) : null)));
      // plans
      var codeIds = { input: uid(), msg: uid() };
      var couponSubmitting = false, couponReqSeq = 0;
      var codeIn = h("input.coupon-input", {
        id: codeIds.input,
        type: "text",
        placeholder: "Enter code",
        autocomplete: "off",
        spellcheck: "false",
        "aria-describedby": codeIds.msg,
        value: coupon || couponDraft || "",
        oninput: function () {
          couponReqSeq++;
          couponSubmitting = false;
          couponDraft = codeIn.value;
          if (coupon && codeIn.value.trim().toUpperCase() !== coupon) {
            coupon = null;
            couponDesc = "";
            setCodeFeedback("", "");
          } else if (!coupon) {
            setCodeFeedback("", "");
          }
          syncApplyState();
        }
      });
      var codeMsg = h("div.coupon-msg.small", { id: codeIds.msg, role: "status", "aria-live": "polite" });
      var codeBtn = h("button.coupon-apply", { type: "submit" }, "Apply");
      function setCodeFeedback(kind, text) {
        codeMsg.textContent = text || "";
        codeMsg.className = "coupon-msg small" + (kind === "ok" ? " ok-text" : kind === "bad" ? " bad-text" : "");
        if (kind === "bad") codeIn.setAttribute("aria-invalid", "true");
        else codeIn.removeAttribute("aria-invalid");
      }
      function syncApplyState() {
        codeBtn.disabled = couponSubmitting || !codeIn.value.trim();
        codeBtn.textContent = couponSubmitting ? "Applying…" : "Apply";
      }
      if (coupon && couponDesc) setCodeFeedback("ok", "✓ " + coupon + " · " + couponDesc);
      syncApplyState();

      var couponForm = h("form.coupon-form", {
        onsubmit: function (e) {
          e.preventDefault();
          if (couponSubmitting) return;
          var raw = codeIn.value.trim();
          if (!raw) { syncApplyState(); codeIn.focus(); return; }
          var normalized = raw.toUpperCase(), seq = ++couponReqSeq;
          couponSubmitting = true;
          syncApplyState();
          api("POST", "/api/admin/billing/coupon", { code: raw }).then(function (r) {
            if (seq !== couponReqSeq || !main.contains(box)) return;
            if (r && r.valid) {
              coupon = normalized;
              couponDesc = r.description || "Discount applied";
              couponDraft = normalized;
              codeIn.value = normalized;
              setCodeFeedback("ok", "✓ " + coupon + " · " + couponDesc);
            } else {
              coupon = null;
              couponDesc = "";
              setCodeFeedback("bad", (r && r.error) || "That code isn't valid.");
            }
          }).catch(function () {
            if (seq !== couponReqSeq || !main.contains(box)) return;
            coupon = null;
            couponDesc = "";
            setCodeFeedback("bad", "Couldn't check that code right now. Please try again.");
          }).then(function () {
            if (seq !== couponReqSeq || !main.contains(box)) return;
            couponSubmitting = false;
            syncApplyState();
          });
        }
      },
        h("label.coupon-label", { for: codeIds.input }, "Discount code"),
        h("div.coupon-row", codeIn, codeBtn),
        codeMsg);
      var seg = h("div.seg", { role: "group", "aria-label": "Billing period" }, [["month", "Monthly"], ["year", "Yearly"]].map(function (o) {
        return h("button", { type: "button", "aria-pressed": String(interval === o[0]), onclick: function (e) {
          if (interval === o[0]) return;
          // redraw in place: hold the page's height while it's rebuilt and keep the toggle where it was on screen,
          // so switching Monthly/Yearly never jumps to the top
          var before = e.currentTarget.getBoundingClientRect().top, y = window.scrollY;
          box.style.minHeight = box.offsetHeight + "px";
          interval = o[0]; draw(b);
          box.style.minHeight = "";
          var now = box.querySelector('.seg[aria-label="Billing period"] button[aria-pressed="true"]');
          window.scrollTo(0, now ? y + now.getBoundingClientRect().top - before : y);
          if (now) now.focus({ preventScroll: true });
        } }, o[1],
          o[0] === "year" ? h("span.save", "2 months free") : null);
      }));
      var currentPlanId = b.plan && b.plan.id;
      var hasActivePlan = !b.needs_card && b.status !== "none" && b.status !== "canceled" && b.status !== "pending" && !!currentPlanId;
      function planTier(p) {
        if (!p) return 0;
        if (p.contact_sales || p.id === "enterprise") return 99;
        if (p.sort != null) return p.sort;
        if (p.id === "starter") return 1;
        if (p.id === "pro") return 2;
        if (p.id === "business") return 3;
        return (p.price && p.price.month) || 0;
      }
      var currentTier = hasActivePlan ? planTier(b.plan) : 0;
      var daysSinceBought = null;
      if (hasActivePlan && b.subscribed_at) {
        var subTime = new Date(b.subscribed_at).getTime();
        if (!isNaN(subTime)) daysSinceBought = Math.max(0, Math.floor((Date.now() - subTime) / 864e5));
      }
      var nextUpgrades = hasActivePlan ? b.plans.filter(function (x) {
        return !x.contact_sales && x.id !== "enterprise" && planTier(x) > currentTier;
      }).sort(function (a, b) { return planTier(a) - planTier(b); }) : [];
      var nextUpgradePlan = nextUpgrades.length ? nextUpgrades[0] : null;
      var showUpgradeBadge = hasActivePlan && nextUpgradePlan && (daysSinceBought === null || daysSinceBought <= 7);

      box.appendChild(h("div.plans-head", h("h2", "Plans"), h("div.plans-controls", seg, couponForm)));
      box.appendChild(h("div.plans", b.plans.map(function (p) {
        var current = hasActivePlan && currentPlanId === p.id;
        var pTier = planTier(p);
        var isEnterprise = !!p.contact_sales || p.id === "enterprise";
        var isNextUpgrade = showUpgradeBadge && nextUpgradePlan && p.id === nextUpgradePlan.id;
        var isBusiness = p.id === "business";
        var picked = pick && pick.plan === p.id && !current;

        var badge = null;
        var cardClass = "article.plan";
        if (current) {
          cardClass += ".current";
          if (isBusiness) {
            cardClass += ".vip-current";
            badge = h("span.plan-badge.vip", "Top tier · Active");
          } else {
            badge = h("span.plan-badge.current-badge", "Your plan");
          }
        } else if (picked) {
          cardClass += ".hl";
          badge = h("span.plan-badge", "Your pick");
        } else if (!hasActivePlan) {
          if (p.highlighted && !isEnterprise) {
            cardClass += ".hl";
            badge = h("span.plan-badge", "Most popular");
          }
        } else {
          if (isNextUpgrade) {
            cardClass += ".hl";
            badge = h("span.plan-badge.upgrade", "Most popular upgrade");
          }
        }

        var price = p.price && p.price[interval];
        var btnText = b.needs_card
          ? "Choose " + p.name
          : current
            ? (isBusiness ? "Active · Top tier" : "Your plan")
            : (hasActivePlan && pTier > currentTier)
              ? "Upgrade to " + p.name
              : (hasActivePlan && pTier < currentTier)
                ? "Switch to " + p.name
                : b.status === "trialing" || b.status === "none" || b.status === "canceled"
                  ? "Choose " + p.name
                  : "Switch to " + p.name;

        var btn = isEnterprise
          ? h("a.btn.block", { href: "mailto:" + ((b.contact && b.contact.sales) || "hello@reyoz.com") + "?subject=" + encodeURIComponent("Enterprise plan for " + ((me && me.display_name) || "my business")) }, "Talk to us")
          : h("button.btn.block" + ((isNextUpgrade || (p.highlighted && !hasActivePlan)) && !current ? ".primary" : ""), {
              type: "button",
              disabled: current || !b.can_checkout,
              onclick: function (e) {
                planPick(true);
                busy(e.currentTarget, api("POST", "/api/admin/billing/checkout", { plan_id: p.id, interval: interval, coupon: coupon }).then(function (r) {
                  if (r.url) location.href = r.url; else { toast("You're now on " + p.name); load(); refreshMe().catch(function () {}); }
                }));
              }
            }, btnText);

        return h(cardClass,
          badge,
          h("h3", p.name), h("p.muted.small.plan-tag", p.tagline || ""),
          h("div.plan-price", isEnterprise ? h("b", "Custom") : [
            interval === "year" && p.price && p.price.month * 12 > price ? h("s.plan-was", { "aria-label": "was " + money(p.price.month * 12, p.currency) }, money(p.price.month * 12, p.currency)) : null,
            h("b", money(price, p.currency)), h("span.muted", interval === "year" ? " / year" : " / month"),
            interval === "year" && p.price && p.price.month * 12 > price ? h("span.plan-save", "You save " + money(p.price.month * 12 - price, p.currency)) : null]),
          btn,
          h("ul.plan-feats", (p.features || []).map(function (f) { return h("li", icon("check", 14), labels[f] || humanise(f)); }),
            limitLine("messages a month", p.limits.messages_per_month), limitLine("call minutes a month", p.limits.call_minutes_per_month),
            limitLine(p.limits.seats === 1 ? "user" : "users", p.limits.seats)));
      })));
    }
    function limitLine(what, n) { return n === undefined ? null : h("li.lim", icon("check", 14), (n == null ? "Unlimited " : n.toLocaleString() + " ") + what); }
    function usageBar(label, used, limit) {
      var pct = limit ? Math.min(100, Math.round((used || 0) / limit * 100)) : 0;
      return h("div.meter", h("div.spread", h("span.small", label), h("span.small.muted", (used || 0).toLocaleString() + (limit ? " of " + limit.toLocaleString() : " · unlimited"))),
        h("div.bar" + (pct >= 90 ? ".hot" : ""), h("i", { style: "width:" + (limit ? pct : 4) + "%" })));
    }
    load();
  }

  // ---------- Referrals ----------
  var REF_STATUS = { signed_up: ["Signed up", "info"], converted: ["Subscribed", "ok"], rewarded: ["Rewarded", "violet"], void: ["Not eligible", "muted"] };
  function viewReferrals() {
    var box = h("div");
    main.appendChild(h("div", header("Refer a business", "Know another roofer or gutter firm? Share your link and you both benefit."), box));
    api("GET", "/api/admin/referrals").then(function (r) {
      var share = "I use this AI receptionist for my business. Try it with my link: " + r.link;
      box.appendChild(h("section.card.ref-hero",
        h("div.ref-terms",
          r.terms.referee ? h("div", h("span.ref-ic", icon("gift", 18)), h("div", h("b", "They get"), h("p", r.terms.referee))) : null,
          r.terms.referrer ? h("div", h("span.ref-ic", icon("spark", 18)), h("div", h("b", "You get"), h("p", r.terms.referrer))) : null),
        h("div.ref-link", h("input", { type: "text", readonly: true, value: r.link, "aria-label": "Your referral link", onfocus: function (e) { e.target.select(); } }),
          copyBtn(function () { return r.link; })),
        h("div.row", h("span.muted.small", "Your code: "), h("b.mono", r.code), h("span.grow"),
          h("a.btn.sm", { href: "https://wa.me/?text=" + encodeURIComponent(share), target: "_blank", rel: "noopener" }, "Share on WhatsApp"),
          h("a.btn.sm", { href: "mailto:?subject=" + encodeURIComponent("An AI receptionist for your business") + "&body=" + encodeURIComponent(share) }, "Email it"))));
      box.appendChild(kpiRow([["Signed up", r.stats.signed_up, "users"], ["Subscribed", r.stats.converted, "check"], ["Rewarded", r.stats.rewarded, "gift"],
        ["Your credit", money(r.credits_balance_cents || 0, r.currency), "card", "taken off your next bill"]]));
      box.appendChild(h("section.card.table-card", h("div.toolbar", h("h2", "Your referrals")),
        r.referrals.length ? h("div.table-wrap", h("table.dt.static", h("thead", h("tr", h("th", "Business"), h("th", "Status"), h("th", "Signed up"), h("th", "Your reward"))),
          h("tbody", r.referrals.map(function (x) {
            var s = REF_STATUS[x.status] || [humanise(x.status), "muted"];
            return h("tr", h("td", h("b", x.name || "A business")), h("td", h("span.status-pill." + s[1], s[0])), h("td.small.muted", ago(x.signed_up_at)), h("td.small", x.reward || "—"));
          }))))
          : emptyState("gift", "No referrals yet", "Share your link. When a business signs up and subscribes, it shows here with your reward.")));
    }).catch(function (e) { if (unavailable(e)) comingSoon(box, "Referrals"); else fail(e); });
  }

  // ---------- Settings ----------
  function viewSettings() {
    clear(main);
    main.appendChild(header("Settings"));
    var box = h("div");
    main.appendChild(box);
    skFill(box, skSettings());
    refreshMe().then(function (t) {
      clear(box);
      box.appendChild(h("div",
        leadAlertsCard(t),
        webhookCard(t),
        appearanceCard(),
        t.user ? passwordCard(t.user) : null));
    }).catch(fail);
  }

  function webhookCard(t) {
    var presets = [["zapier", "Zapier"], ["make", "Make"], ["hubspot", "HubSpot"], ["zoho", "Zoho CRM"],
      ["salesforce", "Salesforce"], ["jobber", "Jobber"], ["jobnimbus", "JobNimbus"], ["servicetitan", "ServiceTitan"],
      ["housecall_pro", "Housecall Pro"], ["gohighlevel", "GoHighLevel"], ["custom", "Custom CRM"]];
    var rows = (t.webhooks || (t.webhook && t.webhook.url ? [t.webhook] : [])).map(function (w) { return Object.assign({ id: "wh_" + Math.random().toString(36).slice(2), name: "Custom", provider: "custom", enabled: true, url: "", secret: "" }, w); });
    var list = h("div.stack");
    function wf(label, el) { var id = uid(); el.id = id; return h("div.field", h("label", { for: id }, label), el); }
    function secretValue() { var a = new Uint8Array(24); crypto.getRandomValues(a); return Array.from(a).map(function (x) { return x.toString(16).padStart(2, "0"); }).join(""); }
    function draw() {
      clear(list);
      rows.forEach(function (w, i) {
        var provider = h("select", { onchange: function () { w.provider = provider.value; w.name = presets.filter(function (x) { return x[0] === provider.value; })[0][1]; } },
          presets.map(function (p) { return h("option", { value: p[0], selected: p[0] === w.provider }, p[1]); }));
        var name = h("input", { type: "text", value: w.name || "", maxlength: 80 });
        var url = h("input", { type: "url", value: w.url || "", maxlength: 500, placeholder: "https://..." });
        var secret = h("input", { type: "password", value: w.secret || "", maxlength: 200, placeholder: "Signing secret" });
        var rotate = h("button.btn.sm", { type: "button", onclick: function () { secret.value = secretValue(); w.secret = secret.value; toast("Secret regenerated — save to apply it"); } }, "Rotate secret");
        var remove = h("button.btn.sm", { type: "button", onclick: function () { rows.splice(i, 1); draw(); } }, "Remove");
        list.appendChild(h("section.card.stack", h("div.row", h("h3", { style: "margin:0" }, w.name || "Integration"), h("span.grow"), remove),
          h("div.pf-grid2", wf("Provider", provider), wf("Connection name", name)), wf("Webhook URL", url),
          h("div.row", h("div.grow", wf("Signing secret", secret)), rotate),
          null));
        w._inputs = { name: name, url: url, secret: secret, provider: provider };
      });
    }
    var add = h("button.btn.sm", { type: "button", onclick: function () { rows.push({ id: "wh_" + Math.random().toString(36).slice(2), name: "Custom CRM", provider: "custom", enabled: true, url: "", secret: secretValue() }); draw(); } }, "Add integration");
    var save = h("button.btn.primary", { type: "button", onclick: function () {
      var data = rows.map(function (w) { return { id: w.id, name: w._inputs.name.value, provider: w._inputs.provider.value, enabled: true, url: w._inputs.url.value, secret: w._inputs.secret.value }; });
      busy(save, api("PATCH", "/api/admin/settings", { webhooks: data }).then(function () { toast("Integrations saved"); return refreshMe(); }));
    } }, "Save integrations");
    draw();
    return h("div.stack", h("section.card.stack", h("h2", { style: "margin-top:0" }, "CRM & automation integrations"),
      h("p.muted.small", "Connect multiple systems through Zapier, Make, HubSpot, Zoho CRM, Salesforce, Jobber, JobNimbus, ServiceTitan, Housecall Pro, GoHighLevel, or any custom CRM."),
      h("div.row", add, h("span.grow"), save)), list);
  }

  /** The email about each new lead: on or off, and the address it goes to (empty: the email in the business profile). */
  function leadAlertsCard(t) {
    var a = Object.assign({ email_on: true, email: "" }, t.lead_alerts || {});
    var email = h("input", { type: "email", value: a.email || "", maxlength: 254, placeholder: "leads@yourbusiness.com", autocomplete: "email" });
    var id = uid(); email.id = id;
    var to = h("div.field", h("label", { for: id }, "Send them to", h("span.help", "Leave empty to use the email in your business profile.")), email);
    var on = switchEl("Email me when a new lead comes in", a.email_on !== false, function (e) { a.email_on = e.target.checked; to.hidden = !a.email_on; });
    to.hidden = a.email_on === false;
    var save = h("button.btn.primary", { type: "submit" }, "Save lead emails");
    return h("form.card.stack", { onsubmit: function (e) {
      e.preventDefault();
      busy(save, api("PATCH", "/api/admin/settings", { lead_alerts: { email_on: a.email_on !== false, email: email.value.trim() } }).then(function () {
        toast(a.email_on !== false ? "Lead emails are on" : "Lead emails are off"); return refreshMe();
      }));
    } },
      h("h2", { style: "margin-top:0" }, "New lead emails"),
      h("p.muted.small", "An email with the customer's details each time the assistant takes an enquiry, a message or a booking. Every lead is on your Leads page whether this is on or off, and urgent jobs are still texted to your on-call number."),
      on, to, h("div.row.end", save));
  }

  /** Appearance: Dark (default), Light or follow the device. Picking one previews it; Save keeps it on this device.
   *  Leaving the page without saving goes back to the saved choice. */
  function appearanceCard() {
    var saved = read("va_theme") || "dark", cur = saved;
    function preview(kind) {
      function pane(k) { return h("span.thp." + k, h("span.thp-side", h("i"), h("i"), h("i"), h("i")), h("span.thp-main", h("i"), h("i"), h("i"))); }
      return kind === "system" ? h("span.thp.s", pane("l"), pane("d")) : pane(kind === "light" ? "l" : "d");
    }
    var opts = [["dark", "Dark", "Matches the website (default)"], ["light", "Light", "Always light"], ["system", "System", "Follows your device"]];
    var save = h("button.btn.primary", { type: "button", disabled: true, onclick: function () {
      store("va_theme", cur === "dark" ? null : cur);
      saved = cur; save.disabled = true; note.textContent = "";
      toast(opts.filter(function (o) { return o[0] === cur; })[0][1] + " appearance saved");
    } }, "Save appearance");
    var note = h("span.small.muted");
    var btns = opts.map(function (o) {
      return h("button.theme-opt", { type: "button", role: "radio", "aria-checked": String(cur === o[0]), "aria-label": o[1] + ": " + o[2],
        onclick: function () {
          cur = o[0]; applyTheme(cur);
          btns.forEach(function (b, i) { b.setAttribute("aria-checked", String(opts[i][0] === cur)); });
          save.disabled = cur === saved;
          note.textContent = cur === saved ? "" : "Previewing. Save to keep it.";
        } },
        preview(o[0]), h("b", o[1], h("i")), h("span.small.muted", { style: "padding:0 4px 2px" }, o[2]));
    });
    function revert() { window.removeEventListener("hashchange", revert); if (cur !== saved) applyTheme(saved); }
    window.addEventListener("hashchange", revert);
    return h("section.card.stack", h("h2", { style: "margin-top:0" }, "Appearance"),
      h("p.muted.small", "Choose how the dashboard looks on this device."),
      h("div.theme-pick", { role: "radiogroup", "aria-label": "Theme" }, btns),
      h("div.row.end", note, save));
  }
  function applyTheme(t) {
    if (t === "light" || t === "dark") document.documentElement.setAttribute("data-theme", t);
    else document.documentElement.removeAttribute("data-theme");
  }

  /** Change password in place: current password, then the new one twice. */
  function passwordCard(user) {
    var ids = { cur: "pw-cur-s", nw: uid(), again: uid() }, err = h("p.small.bad-text", { hidden: true });
    var cur = h("input", { id: ids.cur, type: "password", autocomplete: "current-password", required: true });
    var nw = h("input", { id: ids.nw, type: "password", autocomplete: "new-password", minlength: 10, required: true });
    var again = h("input", { id: ids.again, type: "password", autocomplete: "new-password", minlength: 10, required: true });
    var pwHint = passwordStrengthHint(nw);
    var btn = h("button.btn.primary", { type: "submit" }, "Change password");
    var form = h("form.card", { id: "password", onsubmit: function (e) {
      e.preventDefault();
      err.hidden = true;
      if (nw.value !== again.value) { err.textContent = "The new passwords don't match."; err.hidden = false; return again.focus(); }
      if (nw.value === cur.value) { err.textContent = "Choose a password that's different from your current one."; err.hidden = false; return nw.focus(); }
      busy(btn, api("POST", "/api/auth/password", { current: cur.value, new: nw.value }).then(function (r) {
        toast(r && r.other_sessions_ended ? "Password changed. You're logged out everywhere else." : "Password changed"); form.reset();
      }));
    } },
      h("h2", { style: "margin-top:0" }, "Password"),
      h("p.muted.small", "You log in as " + user.email + "."),
      h("input", { type: "email", autocomplete: "username", value: user.email, hidden: true, readonly: true }),   // for password managers
      h("div.pw-grid",
        h("div.field", h("label", { for: ids.cur }, "Current password"), withPasswordToggle(cur)),
        h("div.field", h("label", { for: ids.nw }, "New password", h("span.help", "At least 10 characters.")), withPasswordToggle(nw), pwHint),
        h("div.field", h("label", { for: ids.again }, "New password again"), withPasswordToggle(again))),
      err,
      h("div.row.end", btn));
    return form;
  }

  function outboxList() {
    var box = h("div.outbox-wrap"), page = 1, pageSize = 10, reqSeq = 0, loading = false;
    var listEl = h("div.outbox-list"), footEl = h("div.outbox-foot");
    var liveEl = h("span.sr-only", { "aria-live": "polite" });
    skFill(listEl, skWrap(h("div.stack", [0, 1, 2].map(function () {
      return h("div.spread", { style: "padding:10px 0;border-top:1px solid var(--line)" },
        skLines("180px", "140px"),
        sk("60px", 20, "bubble"));
    }))));
    box.appendChild(listEl);
    box.appendChild(footEl);
    box.appendChild(liveEl);

    function load(targetPage) {
      page = Math.max(1, targetPage || 1);
      var seq = ++reqSeq;
      loading = true;
      var btns = footEl.querySelectorAll("button");
      btns.forEach(function (b) { b.disabled = true; });

      api("GET", "/api/admin/outbox?page=" + page + "&page_size=" + pageSize).then(function (d) {
        if (seq !== reqSeq) return;
        loading = false;
        var total = d.total || 0;
        var totalPages = d.total_pages || 0;
        if (total > 0 && !(d.outbox || []).length && totalPages > 0 && page > totalPages) {
          return load(totalPages);
        }
        clear(listEl);
        clear(footEl);
        if (!total || !(d.outbox || []).length) {
          listEl.appendChild(h("p.muted.small", "Nothing sent yet. Lead cards and emergency alerts appear here."));
          liveEl.textContent = "";
          return;
        }
        (d.outbox || []).forEach(function (o) {
          var stClass = o.status === "error" ? "bad" : o.status === "sent" ? "ok" : "";
          listEl.appendChild(h("div.outbox-row",
            h("div.outbox-head",
              h("b.outbox-subj", o.subject || "(no subject)"),
              h("span.badges",
                h("span.badge", o.channel || "email"),
                h("span", { class: "badge " + stClass }, o.status || "pending"))),
            h("div.small.muted.outbox-meta", "To " + (o.to || "(not set)") + " · " + when(o.at))));
        });
        var start = (page - 1) * pageSize + 1;
        var end = start + (d.outbox || []).length - 1;
        var rangeText = "Showing " + start + "–" + end + " of " + total;
        var pageText = "Page " + page + " of " + totalPages;
        liveEl.textContent = rangeText + ", " + pageText;
        footEl.appendChild(h("div.outbox-range.small.muted", rangeText + " · " + pageText));
        footEl.appendChild(h("div.outbox-nav",
          h("button.btn.sm", {
            type: "button",
            disabled: !d.has_prev,
            onclick: function () { if (!loading && d.has_prev) load(page - 1); }
          }, "Previous"),
          h("button.btn.sm", {
            type: "button",
            disabled: !d.has_next,
            onclick: function () { if (!loading && d.has_next) load(page + 1); }
          }, "Next")));
      }).catch(function (e) {
        if (seq !== reqSeq) return;
        loading = false;
        clear(listEl);
        clear(footEl);
        listEl.appendChild(h("div.outbox-err",
          h("p.small.bad-text", { style: "margin:0" }, (e && e.message) || "Couldn't load notification history."),
          h("button.btn.sm", { type: "button", onclick: function () { load(page); } }, "Retry")));
      });
    }

    load(1);
    return box;
  }

  // ---------- Assistant identity (app/identity.py) ----------
  /** Who the assistant says it is. The business fills in what the platform leaves to it (like its name);
   *  the rest is the same for every business and shown here so the owner knows how it will answer. */
  function viewIdentity() {
    var box = h("div");
    skFill(box, skIdentity());
    main.appendChild(h("div", header("Assistant identity", "How your assistant talks about itself. This is separate from your business profile: it's who the assistant is, not what your business does."), box));
    api("GET", "/api/admin/identity").then(draw).catch(fail);
    function draw(d) {
      clear(box);
      var vals = {}, dirty = false;
      var save = h("button.btn.primary", { type: "button", disabled: true }, "Save changes");
      var note = h("span.small.muted", "No changes");
      if (d.yours.length) {
        box.appendChild(h("section.card.stack", h("h2", { style: "margin-top:0" }, "Yours to set"),
          d.yours.map(function (it) {
            var inp;
            if (it.choices && it.choices.length) {
              inp = h("select", { id: "idn-" + it.key }, it.choices.map(function (c) { return h("option", { value: c }, c); }));
              inp.value = it.value || it.default || it.choices[0];
              if (!it.value) vals[it.key] = inp.value;
            } else {
              inp = h("input", { type: "text", id: "idn-" + it.key, value: it.value || "", placeholder: it.default ? "Default: " + it.default : "", maxlength: 200 });
            }
            inp.addEventListener(it.choices && it.choices.length ? "change" : "input", function () { vals[it.key] = inp.value; dirty = true; save.disabled = false; note.textContent = "Unsaved changes"; });
            var lab = h("label", { for: "idn-" + it.key }, it.label,
              it.required ? h("span.req-badge" + (!it.value ? ".missing" : ""), !it.value ? "Required · missing" : "Required") : null,
              it.hint ? h("span.help", it.hint) : null);
            return h("div.field", lab, inp, h("p.small.muted", { style: "margin:6px 0 0" }, "Asked “" + it.example + "”, it says: “" + it.answer + "”"));
          })));
      }
      box.appendChild(h("section.card.stack", h("h2", { style: "margin-top:0" }, "How it answers about itself"),
        h("p.small.muted", "These are set for every business so assistants are always honest about being an AI. Ask your provider if one should change."),
        h("div.idn-fixed", d.platform.map(function (it) {
          return h("div.idn-row", h("b", "“" + it.example + "”"), h("span", it.answer));
        }))));
      if (d.yours.length) box.appendChild(h("div.sticky-save", note, save));
      save.addEventListener("click", function () {
        var all = {}; d.yours.forEach(function (it) { all[it.key] = it.key in vals ? vals[it.key] : (it.value || ""); });
        busy(save, api("PUT", "/api/admin/identity", { values: all }).then(function (nd) {
          toast("Saved. Your assistant will introduce itself this way."); dirty = false; draw(nd); refreshMe().catch(function () {});
        }));
      });
    }
  }

  // ---------- More about your business (app/business_facts.py) ----------
  /** Questions callers ask that the profile doesn't cover ("how big is your team?"). Answer once; until then the
   *  assistant says it doesn't have that to hand and offers a call back. "Asked N times" comes from real callers. */
  function viewFacts() {
    var box = h("div");
    skFill(box, skFacts());
    main.appendChild(h("div", header("More about your business", "Things callers ask that your details don't cover. Answer the ones that apply, in your own words. Leave one empty and your assistant says it doesn't have that to hand and offers a call back. It never guesses."), box));
    api("GET", "/api/admin/business-facts").then(draw).catch(fail);
    var filter = "all";
    function draw(d) {
      clear(box);
      var vals = {}, dirty = false;
      var save = h("button.btn.primary", { type: "button", disabled: true }, "Save answers");
      var note = h("span.small.muted", "No changes");
      if (!d.items.length) { box.appendChild(h("section.card", emptyState("list", "Nothing to answer", "There are no extra questions to fill in right now."))); return; }
      // what needs you first: required and empty, then asked by real callers, then the rest; answered ones last
      function rank(it) { return it.value ? 3 : it.required ? 0 : it.asked ? 1 : 2; }
      var items = d.items.slice().sort(function (a, b) { return rank(a) - rank(b) || (b.asked || 0) - (a.asked || 0); });
      var total = items.length, done = items.filter(function (i) { return i.value; }).length;
      var reqMissing = items.filter(function (i) { return i.required && !i.value; }).length;
      var waiting = items.filter(function (i) { return i.asked && !i.value; }).length;
      var pct = Math.round(done * 100 / total);

      box.appendChild(h("section.card.pfx-sum" + (reqMissing ? ".warn" : ""),
        h("div.pfx-ring", { style: "--p:" + pct, role: "img", "aria-label": done + " of " + total + " answered" }, h("b", pct + "%")),
        h("div.pfx-sum-main",
          h("h2", reqMissing ? reqMissing + (reqMissing === 1 ? " required answer is" : " required answers are") + " missing"
            : waiting ? "Callers asked " + (waiting === 1 ? "one thing" : waiting + " things") + " you haven't answered"
            : done === total ? "Every question is answered" : "Your assistant can answer " + done + " of " + total),
          h("p.muted", reqMissing ? "Your assistant can't go live until " + (reqMissing === 1 ? "it's" : "they're") + " filled in. " + (reqMissing === 1 ? "It's" : "They're") + " first in the list."
            : waiting ? "They were told you'd call back. Answer these and next time your assistant handles it."
            : "Each answer here is one less question passed to your team.")),
        h("div.pfx-sum-facts",
          h("div", h("b", done + "/" + total), h("span", "Answered")),
          h("div" + (waiting ? ".warn" : ""), h("b", String(waiting)), h("span", "Asked by callers")),
          h("div" + (reqMissing ? ".bad" : ""), h("b", String(reqMissing)), h("span", "Required missing")))));

      var rows = [], count = h("span.pfx-count");
      var tabsBox = h("div.mf-tabs");
      function apply() {
        rows.forEach(function (r) { r.el.hidden = filter === "todo" ? !!r.it.value : filter === "done" ? !r.it.value : false; });
        var shown = rows.filter(function (r) { return !r.el.hidden; }).length;
        empty.hidden = shown > 0;
        clear(tabsBox).appendChild(filterTabs([["all", "All", total], ["todo", "To answer", total - done], ["done", "Answered", done]], filter,
          function (k) { filter = k; apply(); }));
      }
      var empty = h("div", { hidden: true }, emptyState("check", filter === "done" ? "Nothing answered yet" : "All answered", "Nothing to show in this list."));
      count.textContent = done + " of " + total + " answered";
      if (done === total) count.classList.add("ok");
      var listEl = h("div.mf-list", items.map(function (it) {
        var inp = h("textarea", { id: "bf-" + it.key, rows: 2, maxlength: 400, placeholder: it.hint || "" });
        inp.value = it.value || "";
        var left = h("span.mf-left");
        function counter() { var n = inp.value.length; left.textContent = n > 320 ? (400 - n) + " characters left" : ""; }
        inp.addEventListener("input", function () { vals[it.key] = inp.value; dirty = true; save.disabled = false; note.textContent = "Unsaved changes"; counter(); });
        counter();
        var status = it.value ? h("span.pfx-st.done", icon("check", 12), "Answered")
          : it.required || it.asked ? h("div.mf-flags",
              it.required ? h("span.pfx-st.miss", "Required") : null,
              it.asked ? h("span.pfx-st.check", "Asked " + it.asked + (it.asked === 1 ? " time" : " times")) : null) : null;
        var same = String(it.example || "").replace(/\W+/g, "").toLowerCase() === String(it.label).replace(/\W+/g, "").toLowerCase();
        var el = h("div.mf-row" + (it.value ? "" : it.required || it.asked ? ".todo" : ""),
          h("div.mf-q",
            h("label", { for: "bf-" + it.key }, it.label,
              it.required ? h("span.pfx-req", { title: "Required before your assistant can go live", "aria-label": "required" }, "*") : null),
            it.example && !same ? h("p.mf-ex", icon("chat", 13), h("span", "“" + it.example + "”")) : null,
            status),
          h("div.mf-a", inp, left));
        rows.push({ it: it, el: el });
        return el;
      }));
      box.appendChild(h("section.card.pfx-sec.mf-card",
        h("header.pfx-head",
          h("span.pfx-ic", icon("chat", 18)),
          h("div.grow", h("h2", "Questions callers ask"), h("p.small.muted", "The question on the left, what your assistant should say on the right.")),
          count),
        h("div.mf-toolbar", tabsBox),
        listEl, empty));
      apply();
      box.appendChild(h("div.sticky-save", note, save));
      save.addEventListener("click", function () {
        busy(save, api("PUT", "/api/admin/business-facts", { values: vals }).then(function (nd) {
          toast("Saved. Your assistant will answer these from now on."); dirty = false; draw(nd); refreshMe().catch(function () {});
        }));
      });
      window.onbeforeunload = function () { return dirty ? "" : undefined; };
      cleanups.push(function () { window.onbeforeunload = null; });
    }
  }

  // ---------- Caller questions (app/questions.py): a tab of Questions & answers ----------
  var CQ_LEDE = "What your assistant asks when it takes someone's details, in this order. Emergencies always use a short set, so urgent callers aren't held up.";
  function viewQuestions() {
    main.appendChild(header("Caller questions", CQ_LEDE));
    var box = h("div");
    main.appendChild(box);
    skFill(box, skQuestions());
    api("GET", "/api/admin/questions").then(function (d) { renderQuestions(d, box); }).catch(fail);
  }

  function renderQuestions(d, target) {
    var root = target || main;
    clear(root);
    if (!target) {
      clear(main);
      main.appendChild(header("Caller questions", CQ_LEDE));
      root = h("div");
      main.appendChild(root);
    }
    var caller = {}, custom = JSON.parse(JSON.stringify(d.custom || []));
    var max = d.max_custom || 10;
    var saveBtn = h("button.btn.primary", { type: "button", disabled: true }, "Save questions");
    var note = h("span.muted.small", "No changes");
    function changed() { saveBtn.disabled = false; note.textContent = "Unsaved changes"; }
    function seg(label, opts, cur, on) {
      var g = h("div.seg.sm", { role: "group", "aria-label": label }, opts.map(function (o) {
        return h("button", { type: "button", "aria-pressed": String(o[0] === cur), "data-v": o[0], onclick: function () {
          g.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.v === o[0])); });
          on(o[0]);
        } }, o[1]);
      }));
      return g;
    }
    var REQ = [["skippable", "Skippable"], ["required", "Required"]];

    // 1. the standard questions: numbered in the order they're asked; a switched-off one loses its number
    var shown = d.builtin.filter(function (q) { return q.policy !== "off"; });
    var states = shown.map(function (q) { return { on: q.on, required: q.required }; });
    var stdCount = h("span.pfx-count"), nums = [], rowEls = [];
    function renumber() {
      var n = 0;
      states.forEach(function (s, i) {
        nums[i].textContent = s.on ? String(++n) : "–";
        rowEls[i].classList.toggle("off", !s.on);
      });
      stdCount.textContent = n + " of " + shown.length + " asked";
    }
    var rows = shown.map(function (q, i) {
      var state = states[i], num = h("span.cq-num", { "aria-hidden": "true" });
      nums.push(num);
      var row;
      if (q.policy === "mandatory") {
        row = h("div.cq-row", num, h("div.cq-text", h("b", "“" + q.text + "”"), h("span.small.muted", "So every lead has the basics")),
          h("span.cq-always", { title: "Set for every business, so leads always have the basics" }, icon("lock", 13), "Always asked"));
      } else {
        var reqSeg = seg("Required or skippable", REQ, state.required ? "required" : "skippable", function (v) {
          state.required = v === "required"; caller[q.key] = { on: state.on, required: state.required }; changed(); setHint();
        });
        reqSeg.hidden = !state.on;
        var hint = h("span.small.muted");
        var setHint = function () {
          hint.textContent = !state.on ? "Not asked" : !q.calls && !state.required ? "Asked in chat only. On calls it's skipped unless required."
            : state.required ? "Asked once more, with the reason, if they're not sure" : "Moves on if they're not sure";
        };
        setHint();
        row = h("div.cq-row", num, h("div.cq-text", h("b", "“" + q.text + "”"), hint),
          h("div.cq-ctl", reqSeg, switchEl("Ask this", state.on, function (e) {
            state.on = e.target.checked; reqSeg.hidden = !state.on; caller[q.key] = { on: state.on, required: state.required }; changed(); setHint(); renumber();
          })));
      }
      rowEls.push(row);
      return row;
    });
    renumber();
    root.appendChild(h("section.card.pfx-sec.cq-card",
      h("header.pfx-head",
        h("span.pfx-ic", icon("list", 18)),
        h("div.grow", h("h2", "Standard questions"), h("p.small.muted", "Asked one at a time, top to bottom.")),
        stdCount),
      h("div.cq-list", rows),
      h("p.cq-legend.small.muted", h("b", "Required"), ": if they're not sure, your assistant explains why it's needed and asks once more. ",
        h("b", "Skippable"), ": it moves straight on.")));

    // 2. their own questions
    var list = h("div.cq-list");
    var ownCount = h("span.pfx-count");
    var addBtn = h("button.btn.sm", { type: "button" }, icon("plus", 15), "Add a question");
    function drawCustom() {
      clear(list);
      ownCount.textContent = custom.length + " of " + max;
      if (!custom.length) list.appendChild(h("div.cq-none", h("span.es-ic", icon("plus", 18)),
        h("div", h("b", "Nothing of your own yet"), h("p.small.muted", "Anything your team needs before they call back. For example: “Is there safe parking at the property?”"))));
      custom.forEach(function (c, i) {
        var inp = h("input", { type: "text", value: c.text, maxlength: 200, placeholder: "Type your question", "aria-label": "Question " + (i + 1),
          oninput: function () { c.text = inp.value; changed(); } });
        list.appendChild(h("div.cq-row" + (c.on === false ? ".off" : ""),
          h("span.cq-num.own", { "aria-hidden": "true" }, String(i + 1)),
          h("div.cq-text.grow", inp),
          h("div.cq-ctl",
            seg("Required or skippable", REQ, c.required ? "required" : "skippable", function (v) { c.required = v === "required"; changed(); }),
            switchEl("Ask this", c.on !== false, function (e) { c.on = e.target.checked; changed(); e.target.closest(".cq-row").classList.toggle("off", !c.on); }),
            h("button.icon-btn.rm", { type: "button", "aria-label": "Remove this question", title: "Remove", onclick: function () { custom.splice(i, 1); changed(); drawCustom(); } }, icon("trash", 16)))));
      });
      addBtn.disabled = custom.length >= max;
    }
    addBtn.addEventListener("click", function () {
      custom.push({ text: "", required: false, on: true }); changed(); drawCustom();
      var inputs = list.querySelectorAll("input[type=text]"); if (inputs.length) inputs[inputs.length - 1].focus();
    });
    drawCustom();
    root.appendChild(h("section.card.pfx-sec.cq-card",
      h("header.pfx-head",
        h("span.pfx-ic", icon("edit", 18)),
        h("div.grow", h("h2", "Your own questions"), h("p.small.muted", "Asked after the standard ones, before the time that suits them. The answers appear on the lead.")),
        ownCount, addBtn),
      list));

    saveBtn.addEventListener("click", function () {
      busy(saveBtn, api("PUT", "/api/admin/questions", { caller: caller, custom: custom }).then(function (nd) {
        toast("Questions saved. Your assistant uses them from the next conversation."); renderQuestions(nd, root);
      }));
    });
    root.appendChild(h("div.sticky-save", note, saveBtn));
  }

  /** Once the screen has drawn the box (it loads its data first), scroll to it and put the cursor in it. */
  function focusWhenShown(id, tries) {
    var el = document.getElementById(id);
    if (el) { el.scrollIntoView({ block: "center" }); el.focus(); return; }
    if ((tries || 0) < 40) setTimeout(function () { focusWhenShown(id, (tries || 0) + 1); }, 100);
  }

  // ---------- Publish ----------
  /** Publishing lives in the dashboard (Overview's setup step, and the "changes not published" banner), not the header.
   *  after(): called once something was published, so the page showing the button can redraw. */
  function publish(btn, force, after) {
    busy(btn, api("POST", "/api/admin/publish", { force: force }).then(function (res) {
      var ev = res.eval || {}, body = clear(document.getElementById("dialog-body"));
      var dlg = document.getElementById("dialog");
      body.appendChild(h("h2", { id: "dialog-title", style: "margin-top:0" }, res.published ? "Published. Your assistant is live with these changes." : "Not published yet"));
      if (res.blocked) {
        body.appendChild(h("p", "Your assistant needs these details before it can go live, so it never has to guess them:"));
        body.appendChild(h("ul", (res.missing || []).map(function (m) { return h("li", m.label); })));
        // open the screen that has the missing boxes (Your assistant › Identity for its name, not always the profile)
        var to = { identity: ["#/assistant/identity", "idn-"], facts: ["#/profile/facts", "bf-"] }[res.where] || ["#/profile", "pf-"];
        var first = (res.missing || [])[0];
        body.appendChild(h("div.row.end", h("button.btn.primary", { type: "button", onclick: function () {
          dlg.close(); location.hash = to[0];
          if (first) focusWhenShown(to[1] + first.key);
        } }, "Fill them in")));
        dlg.showModal ? dlg.showModal() : dlg.setAttribute("open", "");
        return;
      }
      if (res.message) body.appendChild(h("p", res.message));
      if (ev.skipped) body.appendChild(h("p.muted", "Quality checks aren't available yet, so we published without them."));
      else if (ev.total != null) body.appendChild(h("p", h("b", ev.passed + " of " + ev.total), " test questions answered correctly."));
      var failures = ev.failures || [];
      if (failures.length) {
        body.appendChild(h("h3", "Needs attention"));
        body.appendChild(h("ul", failures.slice(0, 20).map(function (f) {
          if (typeof f !== "object") return h("li", String(f));
          return h("li", h("b", f.question || ""), f.expected ? [" expected ", h("i", String(f.expected))] : null,
            f.got || f.answer ? [" · got ", h("i", String(f.got || f.answer))] : null, f.reason ? " (" + f.reason + ")" : null);
        })));
      }
      if (res.audio_job_id) body.appendChild(h("p.muted.small", "Recording voice answers in the background."));
      body.appendChild(h("div.row.end",
        !res.published ? h("button.btn.danger", { type: "button", onclick: function (e) { dlg.close(); publish(btn, true, after); } }, "Publish anyway") : null,
        h("button.btn.primary", { type: "button", onclick: function () { dlg.close(); } }, "OK")));
      dlg.showModal ? dlg.showModal() : dlg.setAttribute("open", "");
      refreshMe().then(function () { if (res.published && after) after(); });
    }));
  }

  // ---------- boot ----------
  /** Shown while we find out who's signed in: no sidebar, no dashboard, nothing that could flash and vanish. */
  function bootScreen(problem) {
    document.body.classList.add("signed-out");
    document.getElementById("top").hidden = true;
    document.getElementById("nav").hidden = true;
    clear(main).appendChild(problem
      ? h("div.boot-load", h("p", problem), h("button.btn.primary", { type: "button", onclick: function () { location.reload(); } }, "Try again"),
        h("button.btn.ghost", { type: "button", onclick: function () { logout(); } }, "Log out"))
      : h("div.boot-load", { role: "status", "aria-live": "polite" }, h("span.boot-spin", { "aria-hidden": "true" }), h("p.muted", "Loading…")));
  }
  if (token) {
    bootScreen();
    refreshMe().then(function () { route(); }, function (e) {
      if (!token || (e && e.status === 401)) { token = null; me = null; store(TOKEN_KEY, null); route(); return; }   // login expired
      bootScreen("We couldn't reach Reyoz. Check your connection and try again.");   // offline, or the server is waking up
    });
  } else route();
  // (a required password change is shown by refreshMe, from the account itself)
  store("va_force_pw", null);
})();
