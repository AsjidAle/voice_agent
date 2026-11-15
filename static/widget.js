/* Voice Agent widget. Embed with:
 *   <script src="https://HOST/widget.js" data-agent="pk_..." async></script>
 * Optional attributes: data-open="true" (start open), data-no-ping (don't record the install).
 * No dependencies. Renders in a Shadow DOM so the host page's CSS can't touch it. */
(function () {
  "use strict";
  var script = document.currentScript || document.querySelector("script[data-agent][src*='widget.js']");
  if (!script || window.__voiceAgentLoaded) return;
  window.__voiceAgentLoaded = true;

  var KEY = script.getAttribute("data-agent");
  var BASE = new URL(script.src, location.href).origin;
  var API = BASE + "/api/widget/" + encodeURIComponent(KEY || "");
  var STORE = "va:" + KEY + ":";
  if (!KEY) { console.warn("[voice-agent] missing data-agent key"); return; }

  // ---------- storage (may throw in private mode / blocked storage) ----------
  function load(name, fallback) {
    try { var v = localStorage.getItem(STORE + name); return v ? JSON.parse(v) : fallback; }
    catch (e) { return fallback; }
  }
  // the conversation lives only as long as this page: a reload or a new visit starts a fresh chat
  var PAGE_ONLY = { conv: 1, history: 1, ho: 1 };
  function save(name, value) {
    if (PAGE_ONLY[name]) return;
    try { localStorage.setItem(STORE + name, JSON.stringify(value)); } catch (e) { /* ignore */ }
  }
  try { Object.keys(PAGE_ONLY).forEach(function (k) { localStorage.removeItem(STORE + k); }); } catch (e) { /* ignore */ }
  function uid() {
    var a = new Uint8Array(12);
    (window.crypto || {}).getRandomValues ? crypto.getRandomValues(a) : a.forEach(function (_, i) { a[i] = Math.random() * 256; });
    return "v_" + Array.prototype.map.call(a, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
  }

  var state = {
    visitor: load("visitor", null) || uid(),
    conv: null,
    history: [],
    ho: null,                       // open handover {id, status, number, after, agent, callback}
    config: null, open: false, busy: false, recorder: null, audio: null
  };
  save("visitor", state.visitor);

  // ---------- network ----------
  // Every call except /config carries the session token /config handed out (bound to this website).
  function req(path, opts, timeoutMs, retried) {
    opts = opts || {};
    var ctl = window.AbortController ? new AbortController() : null, timer;
    if (ctl) { opts.signal = ctl.signal; timer = setTimeout(function () { ctl.abort(); }, timeoutMs || 30000); }
    if (path !== "/config" && state.config && state.config.session) {
      opts.headers = Object.assign({}, opts.headers || {}, { "X-VA-Session": state.config.session });
    }
    return fetch(API + path, opts).finally(function () { clearTimeout(timer); }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (body) {
        if (r.status === 401 && body.detail === "session_expired" && !retried) {
          return refreshSession().then(function () { return req(path, opts, timeoutMs, true); });
        }
        if (!r.ok) { var err = new Error(body.detail || ("HTTP " + r.status)); err.status = r.status; throw err; }
        return body;
      });
    });
  }
  function refreshSession() {
    return req("/config").then(function (cfg) { state.config.session = cfg.session; });
  }
  function postJSON(path, data) {
    return req(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
  }
  function abs(url) { return url ? new URL(url, BASE).href : null; }

  // ---------- DOM ----------
  var host = document.createElement("div");
  host.setAttribute("data-voice-agent", "");
  host.style.cssText = "position:fixed;z-index:2147483000;bottom:0;right:0;width:0;height:0;";
  var root = host.attachShadow ? host.attachShadow({ mode: "open" }) : host;

  var CSS = [
    ":host{all:initial}",
    "*{box-sizing:border-box;font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}",
    // light by default; .dark = dark; .auto follows the visitor's device (see applyTheme)
    ".wrap{--c:#1f6feb;--ct:#fff;--bg:#fff;--fg:#1b1f24;--mut:#5b6470;--bub:#f1f3f5;--bd:#dfe3e8;--err-bg:#fde8e8;--err-fg:#8a1c1c;--sh:rgba(0,0,0,.25);color:var(--fg);color-scheme:light}",
    ".wrap.dark{--bg:#16191d;--fg:#e8eaed;--mut:#9aa3ad;--bub:#23272d;--bd:#2f353c;--err-bg:#3a1d1d;--err-fg:#f4b4b4;--sh:rgba(0,0,0,.6);color-scheme:dark}",
    "@media (prefers-color-scheme:dark){.wrap.auto{--bg:#16191d;--fg:#e8eaed;--mut:#9aa3ad;--bub:#23272d;--bd:#2f353c;--err-bg:#3a1d1d;--err-fg:#f4b4b4;--sh:rgba(0,0,0,.6);color-scheme:dark}}",
    ".launch{position:fixed;right:20px;bottom:20px;width:60px;height:60px;border-radius:50%;border:0;background:var(--c);color:var(--ct);cursor:pointer;box-shadow:0 6px 20px rgba(0,0,0,.25);display:flex;align-items:center;justify-content:center;transition:transform .15s;overflow:hidden;padding:0}",
    ".launch:hover{transform:scale(1.06)}",
    ".launch svg{width:28px;height:28px}",
    ".launch img{width:100%;height:100%;object-fit:cover;background:#fff}",
    ".wrap.left .launch{right:auto;left:20px}.wrap.left .panel{right:auto;left:20px}",
    ".logo{width:34px;height:34px;flex:none;border-radius:8px;object-fit:contain;background:#fff;padding:2px}",
    ".callov{position:absolute;inset:0;z-index:2;background:var(--bg)}",
    "button:focus-visible,input:focus-visible{outline:3px solid #ffbf47;outline-offset:2px}",
    ".panel{position:fixed;right:20px;bottom:92px;width:370px;max-width:calc(100vw - 40px);height:560px;max-height:calc(100vh - 120px);background:var(--bg);border:1px solid var(--bd);border-radius:16px;box-shadow:0 12px 40px var(--sh);display:flex;flex-direction:column;overflow:hidden;transition:opacity .15s,transform .15s}",
    ".panel[hidden]{display:none}",
    ".head{background:var(--c);color:var(--ct);padding:14px 16px;display:flex;align-items:center;gap:10px}",
    ".head b{flex:1;min-width:0;font-size:15px;font-weight:600;overflow:hidden;text-overflow:ellipsis}",
    ".head small{display:block;font-weight:400;opacity:.85;font-size:12px}",
    ".x{flex:none;background:transparent;border:0;color:var(--ct);cursor:pointer;padding:6px;border-radius:6px;display:flex}",
    ".x.call{border:1.5px solid currentColor;border-radius:999px;padding:5px 10px;gap:5px;align-items:center;font-size:13px;font-weight:600}",
    ".x.call svg{width:16px;height:16px}",
    ".x svg{width:20px;height:20px}",
    ".log{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:8px;font-size:14px;line-height:1.45}",
    ".m{max-width:85%;padding:9px 12px;border-radius:14px;white-space:pre-wrap;word-wrap:break-word}",
    ".m.agent{background:var(--bub);align-self:flex-start;border-bottom-left-radius:4px}",
    ".m.user{background:var(--c);color:var(--ct);align-self:flex-end;border-bottom-right-radius:4px}",
    ".m.err{background:var(--err-bg);color:var(--err-fg);align-self:flex-start}",
    ".m.human{background:var(--bub);align-self:flex-start;border-bottom-left-radius:4px;border-left:3px solid var(--c)}",
    ".m .who{display:block;font-size:12px;font-weight:600;color:var(--mut);margin-bottom:2px}",
    // handover to a person: waiting / joined banner above the input
    ".ho{border-top:1px solid var(--bd);padding:10px 12px;display:flex;flex-direction:column;gap:8px;font-size:13px;background:var(--bub)}",
    ".ho[hidden]{display:none}",
    ".ho p{margin:0;display:flex;align-items:center;gap:8px;font-weight:600}",
    ".ho .dots{flex:none}",
    ".ho .row{display:flex;gap:6px;flex-wrap:wrap}",
    ".ho a.tel,.ho button{border-radius:999px;padding:8px 14px;font-size:13px;font-weight:600;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center;gap:6px;border:1px solid var(--c)}",
    ".ho a.tel{background:var(--c);color:var(--ct)}.ho a.tel svg{width:16px;height:16px}",
    ".ho button{background:transparent;color:var(--fg)}",
    ".note{align-self:center;font-size:12px;color:var(--mut);background:var(--bub);padding:4px 10px;border-radius:999px}",
    ".chips{display:flex;flex-wrap:wrap;gap:6px}",
    ".chip{border:1px solid var(--c);color:var(--c);background:transparent;border-radius:999px;padding:6px 12px;font-size:13px;cursor:pointer}",
    ".chip:hover{background:var(--c);color:var(--ct)}",
    // dark brand colours (navy, black) vanish on a dark panel: keep the brand on the border only
    ".wrap.dark .chip{color:var(--fg)}",
    "@media (prefers-color-scheme:dark){.wrap.auto .chip{color:var(--fg)}}",
    ".dots{display:inline-flex;gap:4px}.dots i{width:6px;height:6px;border-radius:50%;background:var(--mut);animation:b 1s infinite}",
    ".dots i:nth-child(2){animation-delay:.15s}.dots i:nth-child(3){animation-delay:.3s}",
    "@keyframes b{0%,80%,100%{opacity:.3}40%{opacity:1}}",
    ".bar{display:flex;gap:6px;padding:10px;border-top:1px solid var(--bd);align-items:center}",
    ".bar input{flex:1;min-width:0;border:1px solid var(--bd);background:var(--bg);color:var(--fg);border-radius:999px;padding:10px 14px;font-size:15px}",
    ".ib{width:40px;height:40px;flex:none;border-radius:50%;border:0;cursor:pointer;display:flex;align-items:center;justify-content:center;background:var(--bub);color:var(--fg)}",
    ".ib.send{background:var(--c);color:var(--ct)}",
    ".ib svg{width:20px;height:20px}",
    ".ib[aria-pressed=true]{background:#d93025;color:#fff;animation:p 1.2s infinite}",
    "@keyframes p{50%{box-shadow:0 0 0 6px rgba(217,48,37,.25)}}",
    ".ib:disabled{opacity:.5;cursor:default}",
    ".foot{font-size:11px;color:var(--mut);text-align:center;padding:0 0 8px}",
    ".rc{position:absolute;inset:0;z-index:5;display:flex;align-items:center;justify-content:center;padding:20px;background:rgba(0,0,0,.35)}",
    ".rc-card{background:var(--bg);color:var(--fg);border:1px solid var(--bd);border-radius:14px;padding:18px;max-width:300px;box-shadow:0 12px 40px var(--sh)}",
    ".rc-card b{display:block;font-size:16px;margin-bottom:6px}.rc-card p{margin:0 0 14px;font-size:14px;color:var(--mut);line-height:1.45}",
    ".rc-row{display:flex;gap:8px;justify-content:flex-end}",
    ".rc-row button{font:inherit;font-size:14px;border-radius:999px;padding:8px 14px;cursor:pointer;border:1px solid var(--bd);background:var(--bg);color:var(--fg)}",
    ".rc-row .rc-stay{background:var(--c);color:var(--ct);border-color:var(--c)}",
    ".foot a{color:inherit;text-decoration:underline;text-underline-offset:2px}.foot a:hover{color:var(--fg)}",
    ".sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}",
    // phones: full screen using the real visible height (dvh), clear of the iPhone home bar and notch;
    // 16px input text stops iOS zooming in when the visitor taps to type
    ".launch{bottom:calc(20px + env(safe-area-inset-bottom,0px))}",
    "@media (max-width:480px){.panel,.wrap.left .panel{left:0;right:0;top:0;bottom:0;width:100vw;max-width:100vw;height:100vh;height:100dvh;max-height:100dvh;border-radius:0;border:0;padding-top:env(safe-area-inset-top,0px)}",
    ".bar{padding-bottom:calc(10px + env(safe-area-inset-bottom,0px))}.bar input{font-size:16px}.m{max-width:90%}",
    ".wrap.open .launch{display:none}.launch{right:16px}.wrap.left .launch{left:16px}}",
    "@media (max-height:520px) and (min-width:481px){.panel{bottom:12px;max-height:calc(100vh - 24px)}.wrap.open .launch{display:none}}",
    "@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}"
  ].join("\n");

  var ICON = {
    chat: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M4 4h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H8l-4 4V6a2 2 0 0 1 2-2z"/></svg>',
    close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    mic: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2z"/></svg>',
    send: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M3 20l18-8L3 4v6l12 2-12 2z"/></svg>',
    phone: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z"/></svg>'
  };

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  /** "Powered by Reyoz" with a link to the platform (every customer's widget shows it). */
  function poweredBy(cfg, cls, prefix) {
    var p = cfg.powered_by || { name: "Reyoz", url: "https://reyoz.com" };
    var box = el("div", cls, prefix || "");
    box.appendChild(document.createTextNode("Powered by "));
    var a = el("a", null, p.name);
    a.href = p.url + "/?utm_source=widget&utm_medium=referral&utm_campaign=powered_by&utm_content=" + encodeURIComponent(location.hostname);
    a.target = "_blank"; a.rel = "noopener";
    box.appendChild(a);
    return box;
  }

  // ---------- leaving or reloading the page ----------
  function inProgress() {
    return state.call ? "call" : state.history.some(function (m) { return m.role === "user"; }) ? "chat" : null;
  }
  // Browsers only allow their own fixed "Leave site?" text here (reload button, closing the tab, leaving)
  window.addEventListener("beforeunload", function (e) {
    if (!inProgress()) return;
    e.preventDefault();
    e.returnValue = "";
    return "";
  });
  // Reload from the keyboard (F5, Ctrl+R, Cmd+R): we can explain exactly what will happen first
  window.addEventListener("keydown", function (e) {
    var reload = e.key === "F5" || ((e.ctrlKey || e.metaKey) && (e.key === "r" || e.key === "R"));
    var what = reload && inProgress();
    if (!what || !ui.panel) return;
    e.preventDefault();
    confirmReload(what);
  }, true);
  function confirmReload(what) {
    if (ui.confirm) return;
    var box = el("div", "rc", "");
    box.setAttribute("role", "alertdialog");
    box.setAttribute("aria-modal", "true");
    var card = el("div", "rc-card");
    card.appendChild(el("b", null, what === "call" ? "Reload and end the call?" : "Reload the page?"));
    card.appendChild(el("p", null, what === "call"
      ? "Reloading will disconnect your call and start a new chat."
      : "Your chat will start fresh. This conversation won't be shown again after the page reloads."));
    var row = el("div", "rc-row");
    var stay = el("button", "rc-stay", what === "call" ? "Stay on the call" : "Keep chatting");
    var go = el("button", "rc-go", "Reload");
    stay.type = go.type = "button";
    stay.onclick = function () { box.remove(); ui.confirm = null; };
    go.onclick = function () { state.call = null; state.history = []; location.reload(); };
    box.addEventListener("keydown", function (e) { if (e.key === "Escape") stay.onclick(); });
    row.appendChild(stay); row.appendChild(go); card.appendChild(row); box.appendChild(card);
    if (!state.open) toggle(true);
    ui.panel.appendChild(box);
    ui.confirm = box;
    stay.focus();
  }

  var ui = {};
  function build(cfg) {
    var style = el("style"); style.textContent = CSS;
    var brand = cfg.branding || {};
    var wrap = el("div", "wrap" + (brand.position === "left" ? " left" : ""));
    applyTheme(wrap, brand.theme || "site");
    if (brand.color || cfg.color) wrap.style.setProperty("--c", brand.color || cfg.color);
    if (brand.text_color) wrap.style.setProperty("--ct", brand.text_color);
    var who = brand.assistant_name || cfg.name;

    ui.launch = el("button", "launch");
    ui.launch.type = "button";
    ui.launch.setAttribute("aria-label", "Chat with " + (who || "us"));
    ui.launch.setAttribute("aria-expanded", "false");
    ui.launch.innerHTML = launcherIcon();

    ui.panel = el("div", "panel");
    ui.panel.hidden = true;
    ui.panel.setAttribute("role", "dialog");
    ui.panel.setAttribute("aria-label", (cfg.name || "Chat") + " assistant");

    var head = el("div", "head");
    if (brand.logo_url) {
      var logo = el("img", "logo"); logo.src = abs(brand.logo_url); logo.alt = "";
      logo.onerror = function () { logo.remove(); };
      head.appendChild(logo);
    }
    var title = el("b", null, who || "Chat with us");
    title.appendChild(el("small", null, "Virtual assistant, replies instantly"));
    head.appendChild(title);
    if (cfg.call_enabled && navigator.mediaDevices && window.WebSocket) {
      ui.call = el("button", "x call"); ui.call.type = "button";
      ui.call.innerHTML = ICON.phone; ui.call.appendChild(document.createTextNode("Call"));
      ui.call.setAttribute("aria-label", "Start a voice call with " + (who || "us"));
      head.appendChild(ui.call);
    }
    ui.close = el("button", "x"); ui.close.type = "button";
    ui.close.setAttribute("aria-label", "Close chat"); ui.close.innerHTML = ICON.close;
    head.appendChild(ui.close);

    ui.log = el("div", "log");
    ui.log.setAttribute("role", "log"); ui.log.setAttribute("aria-live", "polite");

    var form = el("form", "bar");
    var label = el("label", "sr", "Type your message"); label.htmlFor = "va-in";
    ui.input = el("input"); ui.input.id = "va-in"; ui.input.type = "text";
    ui.input.placeholder = "Type your message…"; ui.input.autocomplete = "off"; ui.input.maxLength = 1000;
    form.appendChild(label); form.appendChild(ui.input);
    if (cfg.voice_enabled && window.MediaRecorder && navigator.mediaDevices) {
      ui.mic = el("button", "ib"); ui.mic.type = "button"; ui.mic.innerHTML = ICON.mic;
      ui.mic.setAttribute("aria-label", "Talk: press to start, press again to send");
      ui.mic.setAttribute("aria-pressed", "false");
      form.appendChild(ui.mic);
    }
    ui.send = el("button", "ib send"); ui.send.type = "submit";
    ui.send.setAttribute("aria-label", "Send"); ui.send.innerHTML = ICON.send;
    form.appendChild(ui.send);

    ui.status = el("div", "sr"); ui.status.setAttribute("aria-live", "assertive");
    ui.ho = el("div", "ho"); ui.ho.hidden = true;
    ui.ho.setAttribute("role", "status"); ui.ho.setAttribute("aria-live", "polite");
    ui.panel.appendChild(head); ui.panel.appendChild(ui.log); ui.panel.appendChild(ui.ho); ui.panel.appendChild(form);
    ui.panel.appendChild(poweredBy(cfg, "foot"));
    ui.panel.appendChild(ui.status);
    wrap.appendChild(ui.panel); wrap.appendChild(ui.launch);
    root.appendChild(style); root.appendChild(wrap);
    ui.wrap = wrap;

    ui.launch.addEventListener("click", function () { toggle(!state.open); });
    ui.close.addEventListener("click", function () { toggle(false); });
    ui.panel.addEventListener("keydown", function (e) { if (e.key === "Escape") toggle(false); });
    form.addEventListener("submit", function (e) { e.preventDefault(); sendText(ui.input.value); });
    if (ui.mic) bindMic(ui.mic);
    if (ui.call) ui.call.addEventListener("click", startCall);
    renderHistory();
  }

  // ---------- light / dark ----------
  // "site": match the host page (its background brightness), re-checked when the page switches theme;
  // "auto": the visitor's device setting; "light"/"dark": fixed.
  function pageIsDark() {
    var els = [document.body, document.documentElement];
    for (var i = 0; i < els.length; i++) {
      if (!els[i]) continue;
      var m = getComputedStyle(els[i]).backgroundColor.match(/[\d.]+/g);
      if (m && (m.length < 4 || +m[3] > 0.5)) {
        return (0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]) / 255 < 0.45;
      }
    }
    var cs = getComputedStyle(document.documentElement).colorScheme || "";
    return cs.indexOf("dark") >= 0 && cs.indexOf("light") < 0;  // transparent page: trust its color-scheme
  }

  function applyTheme(wrap, mode) {
    function set() {
      var dark = mode === "dark" || (mode === "site" && pageIsDark());
      wrap.classList.toggle("dark", dark);
      wrap.classList.toggle("auto", mode === "auto");
    }
    set();
    if (mode !== "site") return;
    var pending = null;
    function later() { if (!pending) pending = setTimeout(function () { pending = null; set(); }, 150); }
    if (window.MutationObserver) {
      var mo = new MutationObserver(later);  // sites toggle dark mode with a class/attribute on <html> or <body>
      [document.documentElement, document.body].forEach(function (n) {
        if (n) mo.observe(n, { attributes: true, attributeFilter: ["class", "style", "data-theme", "data-bs-theme"] });
      });
    }
    if (window.matchMedia) {
      var mq = matchMedia("(prefers-color-scheme: dark)");
      (mq.addEventListener ? mq.addEventListener.bind(mq, "change") : mq.addListener.bind(mq))(later);
    }
  }

  function launcherIcon() {
    var b = state.config.branding || {};
    if (b.launcher === "logo" && b.logo_url) {
      var img = el("img"); img.src = abs(b.logo_url); img.alt = "";
      return img.outerHTML;
    }
    return ICON.chat;
  }

  // ---------- live call (code loaded on first use from /widget-call.js) ----------
  var callScript = null;
  function loadCallScript() {
    if (window.VoiceAgentCall) return Promise.resolve();
    if (!callScript) {
      callScript = new Promise(function (resolve, reject) {
        var s = document.createElement("script");
        s.src = BASE + "/widget-call.js"; s.async = true;
        s.onload = function () { window.VoiceAgentCall ? resolve() : reject(new Error("call unavailable")); };
        s.onerror = function () { callScript = null; reject(new Error("Couldn't load the call screen")); };
        document.head.appendChild(s);
      });
    }
    return callScript;
  }

  function startCall() {
    if (state.call) return;
    stopRec(); stopAudio();
    var box = el("div", "callov");
    ui.panel.appendChild(box);
    state.call = { box: box };
    addNote("Call started");
    loadCallScript().then(refreshSession).then(function () {  // fresh token: calls can outlast a page visit
      state.call.ctl = window.VoiceAgentCall.start({
        base: BASE, key: KEY, visitorId: state.visitor, conversationId: state.conv, container: box,
        session: state.config.session, onEvent: onCallEvent, poweredBy: state.config.powered_by
      });
    }).catch(function (e) { endCall(); addNote(e.message || "Calling isn't available right now"); });
  }

  function onCallEvent(evt) {
    if (evt.type === "ready" && evt.conversation_id) { state.conv = evt.conversation_id; save("conv", state.conv); }
    else if (evt.type === "user" && evt.text) addMsg("user", evt.text);
    else if (evt.type === "agent" && evt.text) addMsg("agent", evt.text);
    else if (evt.type === "transfer") {
      startHandover({ id: evt.handover_id, status: "waiting", number: evt.number, callback: evt.mode === "callback" });
    }
    else if (evt.type === "request_callback") requestCallback();
    else if (evt.type === "closed") { endCall(); addNote("Call ended"); }
  }

  function endCall() {
    if (!state.call) return;
    if (state.call.ctl) { try { state.call.ctl.hangup(); } catch (e) { /* already closed */ } }
    state.call.box.remove();
    state.call = null;
    if (ui.call) ui.call.focus();
  }

  function toggle(open) {
    if (!open && state.call) endCall();
    state.open = open;
    ui.panel.hidden = !open;
    ui.wrap.classList.toggle("open", open);
    ui.launch.setAttribute("aria-expanded", String(open));
    ui.launch.innerHTML = open ? ICON.close : launcherIcon();
    ui.launch.setAttribute("aria-label", open ? "Close chat" : "Open chat");
    if (open) { ui.input.focus(); scroll(); } else { ui.launch.focus(); }
    if (state.ho) schedulePoll(open ? 0 : null);  // poll faster while the chat is open
  }

  function scroll() { ui.log.scrollTop = ui.log.scrollHeight; }

  // ---------- messages ----------
  function addMsg(role, text, keep, name) {
    var n = el("div", "m " + role);
    if (role === "human") n.appendChild(el("span", "who", name || "The team"));
    n.appendChild(document.createTextNode(text));
    ui.log.appendChild(n); scroll();
    if (keep !== false && (role === "user" || role === "agent" || role === "human")) {
      state.history.push(role === "human" ? { role: role, text: text, name: name } : { role: role, text: text });
      state.history = state.history.slice(-30);
      save("history", state.history);
    }
    return n;
  }
  function addNote(text) { ui.log.appendChild(el("div", "note", text)); scroll(); }

  function renderHistory() {
    addMsg("agent", state.config.greeting || "Hi! How can I help?", false);
    if (state.history.length) {
      state.history.forEach(function (m) { addMsg(m.role, m.text, false, m.name); });
    } else {
      renderChips(state.config.quick_replies || []);
    }
  }

  function renderChips(list) {
    if (!list.length) return;
    var box = el("div", "chips");
    list.slice(0, 6).forEach(function (q) {
      var b = el("button", "chip", q); b.type = "button";
      b.addEventListener("click", function () { sendText(q); });
      box.appendChild(b);
    });
    ui.chips = box; ui.log.appendChild(box); scroll();
  }

  function typing(on) {
    if (on && !ui.typing) {
      ui.typing = el("div", "m agent");
      ui.typing.setAttribute("aria-label", "Assistant is typing");
      ui.typing.innerHTML = '<span class="dots"><i></i><i></i><i></i></span>';
      ui.log.appendChild(ui.typing); scroll();
    } else if (!on && ui.typing) { ui.typing.remove(); ui.typing = null; }
  }

  function setBusy(on) {
    state.busy = on;
    ui.send.disabled = on;
    if (ui.mic && !state.recorder) ui.mic.disabled = on;
    typing(on);
  }

  function showReply(res) {
    if (res.conversation_id) { state.conv = res.conversation_id; save("conv", state.conv); }
    var reply = res.reply || {};
    if (reply.text) addMsg("agent", reply.text);
    var acts = reply.actions || [];
    var ho = acts.filter(function (a) { return a.type === "handover"; })[0];
    if (ho) startHandover(ho);
    acts.forEach(function (a) {
      if (a.type === "forward" && !ho) addNote("Connecting you to the team…");
      else if (a.type === "lead_saved") addNote("Thanks — the team has your details.");
      else if (a.type === "end") addNote("Conversation ended");
    });
  }

  function showError(err, retry) {
    var msg = err && err.status === 429 ? "You're sending messages quickly. Please wait a moment."
      : "Sorry, something went wrong. Please try again.";
    var n = addMsg("err", msg, false);
    if (retry) {
      var b = el("button", "chip", "Try again"); b.type = "button"; b.style.marginLeft = "8px";
      b.addEventListener("click", function () { n.remove(); retry(); });
      n.appendChild(b);
    }
  }

  function clearChips() { if (ui.chips) { ui.chips.remove(); ui.chips = null; } }

  function sendText(text) {
    text = (text || "").trim();
    if (!text || state.busy) return;
    clearChips();
    ui.input.value = "";
    addMsg("user", text);
    doChat(text);
  }

  function doChat(text) {
    setBusy(true);
    postJSON("/chat", { conversation_id: state.conv, visitor_id: state.visitor, text: text })
      .then(showReply)
      .catch(function (e) { showError(e, function () { doChat(text); }); })
      .then(function () { setBusy(false); });
  }

  // ---------- handover to a person (polls only while one is waiting or active) ----------
  var POLL_MS = 2500, POLL_CLOSED_MS = 10000;

  function startHandover(a) {
    var ho = state.ho && state.ho.id === a.id ? state.ho : { id: a.id, after: a.since || null };
    ho.status = a.status || ho.status || "waiting";
    if (a.number) ho.number = a.number;
    if (a.callback != null) ho.callback = a.callback;
    if (a.agent) ho.agent = a.agent;
    state.ho = ho; save("ho", ho);
    renderHandover();
    schedulePoll(0);
  }

  function personName(first) {  // "Sam from AntiAqua"
    var biz = state.config.name;
    return first ? first + (biz ? " from " + biz : "") : (biz ? biz + " team" : "The team");
  }

  function telLink(number) {
    var a = el("a", "tel"); a.href = "tel:" + number.replace(/[^\d+]/g, "");
    a.innerHTML = ICON.phone; a.appendChild(document.createTextNode("Call " + localNumber(number)));
    return a;
  }

  function localNumber(n) {  // "+441234567890" -> "01234 567890", "+12125550100" -> "(212) 555-0100"
    var m = /^\+44(\d{4})(\d{6})$/.exec(n) || /^\+44(\d{3,4})(\d{6,7})$/.exec(n);
    if (m) return "0" + m[1] + " " + m[2];
    m = /^\+1(\d{3})(\d{3})(\d{4})$/.exec(n);
    return m ? "(" + m[1] + ") " + m[2] + "-" + m[3] : n;
  }

  function renderHandover() {
    var ho = state.ho;
    ui.ho.innerHTML = "";
    if (!ho || ho.status === "closed") { ui.ho.hidden = true; return; }
    ui.ho.hidden = false;
    var p = el("p");
    if (ho.status === "active") {
      p.textContent = (ho.agent || "Someone from the team") + " has joined the chat";
      ui.ho.appendChild(p);
      return;
    }
    var dots = el("span", "dots"); dots.innerHTML = "<i></i><i></i><i></i>";
    p.appendChild(dots); p.appendChild(document.createTextNode("Connecting you to the team…"));
    var row = el("div", "row");
    if (ho.number) row.appendChild(telLink(ho.number));
    if (ho.callback) {
      var cb = el("button", null, "Call me now"); cb.type = "button";
      cb.addEventListener("click", requestCallback);
      row.appendChild(cb);
    }
    var keep = el("button", null, "Keep chatting with the assistant"); keep.type = "button";
    keep.addEventListener("click", releaseHandover);
    row.appendChild(keep);
    ui.ho.appendChild(p); ui.ho.appendChild(row);
  }

  function schedulePoll(ms) {
    clearTimeout(state.pollTimer);
    if (!state.ho || state.ho.status === "closed" || !state.conv) return;
    state.pollTimer = setTimeout(poll, ms == null ? (state.open ? POLL_MS : POLL_CLOSED_MS) : ms);
  }

  function poll() {
    var ho = state.ho;
    if (!ho) return;
    var q = "?visitor_id=" + encodeURIComponent(state.visitor) + (ho.after ? "&after=" + encodeURIComponent(ho.after) : "");
    req("/conversation/" + encodeURIComponent(state.conv) + "/updates" + q, {}, 15000).then(function (res) {
      if (state.ho !== ho) return;
      (res.messages || []).forEach(function (m) {
        if (m.role === "human") addMsg("human", m.text, true, personName(m.name));
        else if (m.role === "agent") addMsg("agent", m.text);
        ho.after = m.at;
      });
      var h = res.handover;
      if (!h || h.id !== ho.id) { endHandover(); return; }
      var changed = h.status !== ho.status || h.agent !== ho.agent || h.callback !== ho.callback;
      ho.status = h.status; ho.agent = h.agent; ho.number = h.number || ho.number; ho.callback = h.callback;
      save("ho", ho);
      if (h.status === "closed") { endHandover(); return; }
      if (changed) renderHandover();
      schedulePoll();
    }).catch(function (e) {
      if (e && e.status === 404) { endHandover(); return; }
      schedulePoll(POLL_CLOSED_MS);  // network trouble: try again more slowly
    });
  }

  function endHandover() {
    clearTimeout(state.pollTimer);
    state.ho = null; save("ho", null);
    renderHandover();
  }

  function releaseHandover() {
    var ho = state.ho;
    if (!ho) return;
    endHandover();
    postJSON("/conversation/" + encodeURIComponent(state.conv) + "/release", { visitor_id: state.visitor })
      .then(function (res) { if (res.message) addMsg("agent", res.message.text); })
      .catch(function () { addMsg("agent", "No problem, I'm still here. What can I help with?", false); });
    ui.input.focus();
  }

  function requestCallback() {
    if (!state.conv) return;
    postJSON("/conversation/" + encodeURIComponent(state.conv) + "/callback", { visitor_id: state.visitor })
      .then(function (res) {
        addNote(res.text || "We're calling you now.");
        if (state.ho) { state.ho.callback = false; save("ho", state.ho); renderHandover(); }
      })
      .catch(function (e) { addNote(e.message || "We couldn't start the call. Please tap Call instead."); });
  }

  // ---------- voice: push-to-talk ----------
  function pickMime() {
    var types = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];
    for (var i = 0; i < types.length; i++) {
      if (MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(types[i])) return types[i];
    }
    return "";
  }

  function bindMic(btn) {
    var downAt = 0;
    // Tap to start / tap to stop; or hold and release to stop.
    btn.addEventListener("pointerdown", function (e) {
      if (e.button !== 0 || state.recorder || state.busy) return;
      downAt = Date.now(); startRec();
    });
    btn.addEventListener("pointerup", function () {
      if (state.recorder && downAt && Date.now() - downAt > 400) stopRec();
      else if (!downAt && state.recorder) stopRec();
      downAt = 0;
    });
    btn.addEventListener("keydown", function (e) {
      if (e.key !== "Enter" && e.key !== " ") return;
      e.preventDefault();
      if (state.recorder) stopRec(); else if (!state.busy) startRec();
    });
  }

  function startRec() {
    stopAudio(); clearChips();
    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
      var mime = pickMime();
      var rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      var parts = [];
      rec.ondataavailable = function (e) { if (e.data && e.data.size) parts.push(e.data); };
      rec.onstop = function () {
        stream.getTracks().forEach(function (t) { t.stop(); });
        var blob = new Blob(parts, { type: rec.mimeType || mime || "audio/webm" });
        if (blob.size > 1000) sendVoice(blob); else ui.status.textContent = "Recording too short";
      };
      state.recorder = rec;
      rec.start();
      ui.mic.setAttribute("aria-pressed", "true");
      ui.status.textContent = "Listening. Press the mic again to send.";
      state.recTimer = setTimeout(stopRec, 30000);
    }).catch(function () {
      addNote("Microphone not available. You can type instead.");
    });
  }

  function stopRec() {
    clearTimeout(state.recTimer);
    var rec = state.recorder;
    state.recorder = null;
    if (ui.mic) ui.mic.setAttribute("aria-pressed", "false");
    if (rec && rec.state !== "inactive") rec.stop();
  }

  function sendVoice(blob) {
    var ext = /ogg/.test(blob.type) ? "ogg" : /mp4/.test(blob.type) ? "m4a" : "webm";
    var fd = new FormData();
    fd.append("audio", blob, "speech." + ext);
    if (state.conv) fd.append("conversation_id", state.conv);
    fd.append("visitor_id", state.visitor);
    setBusy(true);
    // a slow reply (new answer being spoken) gets the pre-recorded filler so there's no silence
    var filler = null;
    var fillerTimer = state.fillerUrl ? setTimeout(function () {
      filler = new Audio(state.fillerUrl);
      state.audio = filler;
      filler.play().catch(function () {});
    }, 700) : null;
    req("/voice", { method: "POST", body: fd }, 60000).then(function (res) {
      clearTimeout(fillerTimer);
      typing(false);
      if (res.transcript) addMsg("user", res.transcript);
      showReply(res);
      var urls = [abs(res.audio_url)].filter(Boolean);
      if (filler && state.audio === filler && !filler.ended) {
        filler.onended = function () { if (state.audio === filler) playQueue(urls); };
      } else {
        playQueue(urls);
      }
    }).catch(function (e) {
      clearTimeout(fillerTimer);
      showError(e, function () { sendVoice(blob); });
    }).then(function () { setBusy(false); });
  }

  function loadFiller() {
    req("/greeting").then(function (g) {
      if (g && g.filler_url) state.fillerUrl = abs(g.filler_url);
    }).catch(function () {});
  }

  function playQueue(urls) {
    if (!urls.length) return;
    var a = new Audio(urls[0]);
    state.audio = a;
    a.onended = function () { if (state.audio === a) playQueue(urls.slice(1)); };
    a.onerror = a.onended;
    a.play().catch(function () { /* autoplay blocked: text is already shown */ });
  }

  function stopAudio() {
    if (state.audio) { state.audio.onended = null; state.audio.pause(); state.audio = null; }
  }

  // ---------- start ----------
  function start() {
    req("/config").then(function (cfg) {
      state.config = cfg || {};
      document.body.appendChild(host);
      build(state.config);
      if (script.getAttribute("data-open") === "true") toggle(true);
      if (state.config.voice_enabled) loadFiller();
      if (state.ho) { renderHandover(); schedulePoll(0); }  // a person may have replied while the page was away
      if (!script.hasAttribute("data-no-ping")) {
        postJSON("/ping", { page: location.href }).catch(function () { /* optional */ });
      }
      window.VoiceAgent = { open: function () { toggle(true); }, close: function () { toggle(false); },
        reset: function () {
          state.conv = null; state.history = []; save("conv", null); save("history", []); endHandover();
          ui.log.innerHTML = ""; ui.chips = null; renderHistory();
        } };
    }).catch(function (e) {
      console.warn("[voice-agent] not loaded:", e.message);
    });
  }

  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
