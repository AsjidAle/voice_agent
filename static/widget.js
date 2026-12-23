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
  // The conversation normally lives only as long as this page: a reload or a new visit starts a fresh chat.
  // With "chat memory" (config.chat_memory_hours > 0, a paid extra) it's kept in this browser, in one "chat"
  // entry, until that many hours after the last message, so a reload or a return visit picks up where it left off.
  var PAGE_ONLY = { conv: 1, history: 1, ho: 1, open: 1 };
  function memoryMs() { return ((state.config && state.config.chat_memory_hours) || 0) * 3600000; }
  function forgetChat() { try { localStorage.removeItem(STORE + "chat"); } catch (e) { /* ignore */ } }
  function save(name, value) {
    if (PAGE_ONLY[name]) {
      if (!memoryMs()) return;
      var c = load("chat", null) || {};
      c[name] = value;
      if (name !== "open") c.at = Date.now();      // the clock runs from the last message, not from opening the panel
      c.v = state.visitor;                          // only this visitor's chat comes back
      try { localStorage.setItem(STORE + "chat", JSON.stringify(c)); } catch (e) { /* ignore */ }
      return;
    }
    try { localStorage.setItem(STORE + name, JSON.stringify(value)); } catch (e) { /* ignore */ }
  }
  // earlier versions stored these separately
  try { ["conv", "history", "ho"].forEach(function (k) { localStorage.removeItem(STORE + k); }); } catch (e) { /* ignore */ }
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
        if (!r.ok) { var err = new Error(body.detail || ("HTTP " + r.status)); err.status = r.status; err.detail = body.detail; throw err; }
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
    ".launch svg{width:28px;height:28px}.launch svg.mk{width:46px;height:46px}",
    // a logo on the chat button: fitted inside the circle on white, never cropped
    ".launch img{width:100%;height:100%;object-fit:contain;background:#fff;padding:9px;border-radius:50%;box-sizing:border-box}",
    ".wrap.left .launch{right:auto;left:20px}.wrap.left .panel{right:auto;left:20px}",
    ".logo{width:36px;height:36px;flex:none;border-radius:50%;object-fit:contain;background:#fff;padding:5px;box-sizing:border-box;box-shadow:0 0 0 2px rgba(255,255,255,.35)}",
    ".callov{position:absolute;inset:0;z-index:2;background:var(--bg)}",
    // focus shows in the business's own colour (no browser/yellow outline); still clearly visible for keyboard users
    "button:focus-visible{outline:2px solid var(--c);outline-offset:2px}",
    "input:focus,input:focus-visible{outline:none}",
    // attention (branding.attention): a layer behind the chat button for the ripple or pulse rings (it never takes clicks),
    // or the button itself floating gently; and a message bubble above the button pointing at it. All off while the chat is open.
    ".att{position:fixed;right:20px;bottom:calc(20px + env(safe-area-inset-bottom,0px));width:60px;height:60px;border-radius:50%;pointer-events:none}",
    ".wrap.left .att{right:auto;left:20px}",
    ".att i{position:absolute;inset:0;border-radius:50%;background:var(--c);opacity:0}",
    ".att.ripple i{animation:va-rip 3.6s cubic-bezier(.2,.6,.35,1) infinite}.att.ripple i+i{animation-delay:1.8s}",
    "@keyframes va-rip{0%{transform:scale(1);opacity:.32}100%{transform:scale(1.85);opacity:0}}",
    ".att.pulse i{animation:va-pls 3s ease-in-out infinite}.att.pulse i+i{display:none}",
    "@keyframes va-pls{0%,100%{transform:scale(1);opacity:0}50%{transform:scale(1.2);opacity:.2}}",
    ".wrap.float .launch,.wrap.float .tip.show{animation:va-flt 3.6s ease-in-out infinite}",
    "@keyframes va-flt{0%,100%{translate:0 0}50%{translate:0 -5px}}",
    ".wrap.glow .launch{animation:va-glow 3.4s ease-in-out infinite}",
    "@keyframes va-glow{0%,100%{box-shadow:0 4px 18px rgba(0,0,0,.2)}50%{box-shadow:0 0 0 9px color-mix(in srgb,var(--c) 22%,transparent),0 4px 22px rgba(0,0,0,.2)}}",
    ".wrap.bounce .launch{animation:va-bounce 3.5s ease-in-out infinite}",
    "@keyframes va-bounce{0%,75%,100%{translate:0 0}82%{translate:0 -7px}90%{translate:0 0}95%{translate:0 -3px}}",
    ".tip{position:fixed;right:20px;bottom:calc(94px + env(safe-area-inset-bottom,0px));max-width:min(260px,calc(100vw - 40px));display:flex;align-items:flex-start;" +
      "background:var(--tb);color:var(--tt);border-radius:14px;box-shadow:0 10px 30px rgba(0,0,0,.16),0 1px 3px rgba(0,0,0,.08);" +
      "opacity:0;transform:translateY(8px);transition:opacity .35s ease,transform .35s ease;pointer-events:none}",
    ".tip.show{opacity:1;transform:none;pointer-events:auto}",
    ".tip:after{content:'';position:absolute;right:24px;bottom:-5px;width:12px;height:12px;background:var(--tb);transform:rotate(45deg);border-radius:0 0 3px 0}",
    ".wrap.left .tip{right:auto;left:20px}.wrap.left .tip:after{right:auto;left:24px}",
    ".tip-m{flex:1;min-width:0;border:0;background:none;color:inherit;font-size:14px;font-weight:500;line-height:1.4;text-align:left;padding:11px 4px 11px 14px;cursor:pointer;border-radius:14px}",
    ".tip-x{flex:none;width:28px;height:28px;margin:5px 5px 0 0;border:0;border-radius:50%;background:transparent;color:inherit;opacity:.55;cursor:pointer;display:flex;align-items:center;justify-content:center;padding:0}",
    ".tip-x:hover{opacity:1;background:color-mix(in srgb,currentColor 10%,transparent)}.tip-x svg{width:14px;height:14px}",
    ".wrap.open .att,.wrap.open .tip{display:none}.wrap.open .launch{animation:none}",
    ".panel{position:fixed;right:20px;bottom:92px;width:370px;max-width:calc(100vw - 40px);height:560px;max-height:calc(100vh - 120px);background:var(--bg);border:1px solid var(--bd);border-radius:16px;box-shadow:0 12px 40px var(--sh);display:flex;flex-direction:column;overflow:hidden;transition:opacity .15s,transform .15s}",
    ".panel[hidden]{display:none}",
    ".head{background:var(--c);color:var(--ct);padding:14px 16px;display:flex;align-items:center;gap:10px}",
    ".head b{flex:1;min-width:0;font-size:15px;font-weight:600;overflow:hidden;text-overflow:ellipsis}",
    ".head small{display:block;font-weight:400;opacity:.85;font-size:12px}",
    ".x{flex:none;background:transparent;border:0;color:var(--ct);cursor:pointer;padding:6px;border-radius:999px;display:flex;align-items:center;justify-content:center;transition:background .15s}",
    // Call: a soft frosted pill that sits in the header (no outline ring)
    ".x.call{height:32px;border:0;border-radius:999px;padding:0 13px 0 5px;gap:7px;align-items:center;font-size:13px;font-weight:600;letter-spacing:.01em;background:rgba(255,255,255,.16);box-shadow:inset 0 0 0 1px rgba(255,255,255,.12);transition:background .15s}",
    ".x.call:hover{background:rgba(255,255,255,.26)}",
    ".x.call svg{width:14px;height:14px;box-sizing:content-box;padding:6px;border-radius:50%;background:var(--ct);color:var(--c)}",
    ".x:not(.call):not(.nc){width:32px;height:32px;padding:0}",
    ".x:not(.call):hover{background:rgba(255,255,255,.18)}",
    ".x svg{width:20px;height:20px}",
    ".log{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:8px;font-size:14px;line-height:1.45}",
    ".notice{margin:0;padding:9px 14px;font-size:12.5px;line-height:1.45;background:rgba(127,127,127,.1);border-bottom:1px solid rgba(127,127,127,.18)}",
    ".m{max-width:85%;padding:9px 12px;border-radius:14px;white-space:pre-wrap;word-wrap:break-word}",
    ".m.agent{background:var(--bub);align-self:flex-start;border-bottom-left-radius:4px}",
    ".m.agent.with-avatar{display:flex;align-items:flex-start;gap:8px}.m.agent.with-avatar img{width:28px;height:28px;flex:none;border-radius:50%;object-fit:cover}",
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
    ".ho a.tel,.ho button.go{background:var(--c);color:var(--ct)}.ho a.tel svg,.ho button.go svg{width:16px;height:16px}",
    ".ho button{background:transparent;color:var(--fg)}",
    ".note{align-self:center;font-size:12px;color:var(--mut);background:var(--bub);padding:4px 10px;border-radius:999px}",
    ".chips{display:flex;flex-wrap:wrap;gap:6px}",
    ".chip{border:1px solid var(--c);color:var(--c);background:transparent;border-radius:999px;padding:6px 12px;font-size:13px;cursor:pointer}",
    ".chip:hover{background:var(--c);color:var(--ct)}",
    // dark brand colours (navy, black) vanish on a dark panel: keep the brand on the border only
    ".wrap.dark .chip{color:var(--fg)}",
    "@media (prefers-color-scheme:dark){.wrap.auto .chip{color:var(--fg)}}",
    ".m.user.live .dots i{background:currentColor}.m.user.live.finishing{opacity:.8}",
    ".caret{display:inline-block;width:2px;height:1em;margin-left:2px;vertical-align:-2px;background:currentColor;animation:b 1s infinite}",
    ".dots{display:inline-flex;gap:4px}.dots i{width:6px;height:6px;border-radius:50%;background:var(--mut);animation:b 1s infinite}",
    ".dots i:nth-child(2){animation-delay:.15s}.dots i:nth-child(3){animation-delay:.3s}",
    "@keyframes b{0%,80%,100%{opacity:.3}40%{opacity:1}}",
    ".bar{display:flex;gap:6px;padding:10px;border-top:1px solid var(--bd);align-items:center}",
    ".bar input{flex:1;min-width:0;border:1px solid var(--bd);background:var(--bg);color:var(--fg);border-radius:999px;padding:10px 14px;font-size:15px;transition:border-color .15s,box-shadow .15s;-webkit-appearance:none;appearance:none}",
    ".bar input::placeholder{color:var(--mut);opacity:1}",
    ".bar input:hover{border-color:color-mix(in srgb,var(--c) 45%,var(--bd))}",
    ".bar input:focus{border-color:var(--c);box-shadow:0 0 0 3px color-mix(in srgb,var(--c) 22%,transparent)}",
    ".ib{width:40px;height:40px;flex:none;border-radius:50%;border:0;cursor:pointer;display:flex;align-items:center;justify-content:center;background:var(--bub);color:var(--fg)}",
    ".ib.send{background:var(--c);color:var(--ct)}",
    ".ib svg{width:20px;height:20px}",
    // recording: the mic becomes the send button; the input turns into a recording bar
    ".ib[aria-pressed=true]{background:var(--c);color:var(--ct)}",
    ".recbar{flex:1;min-width:0;display:none;align-items:center;gap:10px;height:42px;padding:0 12px 0 5px;border-radius:999px;background:var(--bub)}",
    ".bar.rec .recbar{display:flex}.bar.rec input,.bar.rec .send{display:none}",
    ".rb-x{width:32px;height:32px;flex:none;border:0;border-radius:50%;cursor:pointer;display:flex;align-items:center;justify-content:center;background:transparent;color:var(--mut)}",
    ".rb-x:hover{background:color-mix(in srgb,var(--fg) 8%,transparent);color:var(--fg)}.rb-x svg{width:18px;height:18px}",
    ".rb-dot{width:8px;height:8px;flex:none;border-radius:50%;background:#e5484d;animation:b 1.4s infinite}",
    ".rb-t{flex:none;font-size:13px;font-variant-numeric:tabular-nums;color:var(--fg);min-width:32px}",
    ".rb-w{flex:1;min-width:0;height:26px;display:flex;align-items:center;justify-content:flex-end;gap:2px;overflow:hidden}",
    ".rb-w i{flex:none;width:3px;height:4px;border-radius:2px;background:var(--c);opacity:.85;transition:height .08s linear}",
    ".m.user.live.waiting{opacity:.7;font-style:italic}",
    "@keyframes p{50%{box-shadow:0 0 0 6px rgba(217,48,37,.25)}}",
    ".ib:disabled{opacity:.5;cursor:default}",
    ".foot{font-size:11px;color:var(--mut);text-align:center;padding:0 0 8px}",
    ".x.nc{width:32px;height:32px;padding:0;background:rgba(255,255,255,.16);box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)}.x.nc:hover{background:rgba(255,255,255,.26)}.x.nc svg{width:17px;height:17px}.x[hidden]{display:none}",
    ".note.restored{display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center;border-radius:14px;padding:10px 14px;line-height:1.45;max-width:92%;border:1px solid var(--bd);color:var(--mut)}",
    ".note.restored span{font-size:12px}",
    ".nc-btn{display:inline-flex;align-items:center;gap:6px;padding:6px 13px;border-radius:999px;border:1px solid var(--bd);background:var(--bg);color:var(--fg);font:inherit;font-size:12.5px;font-weight:600;cursor:pointer;transition:background .15s,border-color .15s,color .15s}",
    ".nc-btn svg{width:14px;height:14px;flex:none}",
    ".nc-btn:hover{border-color:var(--c);background:var(--c);color:var(--ct)}",
    ".rc{position:fixed;inset:0;z-index:2147483647;display:flex;align-items:center;justify-content:center;padding:20px;background:rgba(8,12,24,.55);-webkit-backdrop-filter:blur(4px);backdrop-filter:blur(4px)}",
    ".rc-card{background:var(--bg);color:var(--fg);border:1px solid var(--bd);border-radius:16px;padding:22px;width:100%;max-width:380px;box-shadow:0 24px 70px rgba(0,0,0,.45)}",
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
    ".wrap.open .launch{display:none}.launch,.att,.tip{right:16px}.wrap.left .launch,.wrap.left .att,.wrap.left .tip{left:16px}",
    ".tip{max-width:calc(100vw - 32px)}.tip:after{right:24px}.wrap.left .tip:after{left:24px}.tip-m{font-size:13.5px}}",
    "@media (max-height:520px) and (min-width:481px){.panel{bottom:12px;max-height:calc(100vh - 24px)}.wrap.open .launch{display:none}}",
    "@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}"
  ].join("\n");

  var ICON = {
    newchat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/><path d="M12 8v6M9 11h6"/></svg>',
    // the Reyoz mark: an always-on ring with a green live dot (follows the launcher's text colour)
    mark: '<svg class="mk" viewBox="0 0 64 64" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="5.5" stroke-linecap="round" d="M47.45 27.86A16 16 0 1 1 36.14 16.55"/><circle cx="32" cy="32" r="5" fill="currentColor"/><circle cx="43.31" cy="20.69" r="4.5" fill="#4ADE80"/></svg>',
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

  /** The line under the chat, set per business by the platform: "Powered by Reyoz" (default), the business's
   *  own text with an optional link, or nothing at all (powered_by: null). -> element, or null for nothing. */
  function poweredBy(cfg, cls, prefix) {
    var p = cfg.powered_by === undefined ? { name: "Reyoz", url: "https://reyoz.com" } : cfg.powered_by;
    if (!p) return null;
    var box = el("div", cls, prefix || ""), a;
    if (p.text) {
      if (!p.url) { box.appendChild(document.createTextNode(p.text)); return box; }
      a = el("a", null, p.text); a.href = p.url;
    } else {
      box.appendChild(document.createTextNode("Powered by "));
      a = el("a", null, p.name);
      a.href = p.url + "/?utm_source=widget&utm_medium=referral&utm_campaign=powered_by&utm_content=" + encodeURIComponent(location.hostname);
    }
    a.target = "_blank"; a.rel = "noopener";
    box.appendChild(a);
    return box;
  }

  // ---------- leaving or reloading the page ----------
  function inProgress() {
    if (state.call) return "call";
    if (memoryMs()) return null;          // the chat is kept: reloading is safe
    return hasUserMsg() ? "chat" : null;
  }
  function hasUserMsg() {
    return state.history.some(function (m) { return m.role === "user"; });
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
    ui.panel.parentNode.appendChild(box);   // over the whole page, not inside the chat panel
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
    if (brand.avatar_url) {
      var logo = el("img", "logo"); logo.src = abs(brand.avatar_url); logo.alt = "";
      logo.onerror = function () { logo.remove(); };
      head.appendChild(logo);
    }
    var title = el("b", null, cfg.name || who || "Chat with us");
    if (brand.assistant_name) title.appendChild(el("small", null, brand.assistant_name));
    head.appendChild(title);
    if (cfg.call_enabled && navigator.mediaDevices && window.WebSocket) {
      ui.call = el("button", "x call"); ui.call.type = "button";
      ui.call.innerHTML = ICON.phone; ui.call.appendChild(document.createTextNode("Call"));
      ui.call.setAttribute("aria-label", "Start a voice call with " + (who || "us"));
      head.appendChild(ui.call);
    }
    if (memoryMs()) {
      ui.newChat = el("button", "x nc"); ui.newChat.type = "button";
      ui.newChat.innerHTML = ICON.newchat;
      ui.newChat.setAttribute("aria-label", "Start a new chat"); ui.newChat.title = "Start a new chat";
      ui.newChat.addEventListener("click", function () { resetChat(); });
      head.appendChild(ui.newChat);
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
      ui.recbar = el("div", "recbar");
      ui.recX = el("button", "rb-x"); ui.recX.type = "button"; ui.recX.innerHTML = ICON.close || "×";
      ui.recX.setAttribute("aria-label", "Cancel recording");
      ui.recT = el("span", "rb-t", "0:00");
      ui.recW = el("span", "rb-w");
      for (var bi = 0; bi < 32; bi++) ui.recW.appendChild(el("i"));
      ui.recbar.appendChild(ui.recX); ui.recbar.appendChild(el("span", "rb-dot")); ui.recbar.appendChild(ui.recT); ui.recbar.appendChild(ui.recW);
      ui.recX.addEventListener("click", function () { stopRec(true); });
      form.appendChild(ui.recbar);
      form.appendChild(ui.mic);
      ui.form = form;
    }
    ui.send = el("button", "ib send"); ui.send.type = "submit";
    ui.send.setAttribute("aria-label", "Send"); ui.send.innerHTML = ICON.send;
    form.appendChild(ui.send);

    ui.status = el("div", "sr"); ui.status.setAttribute("aria-live", "assertive");
    ui.ho = el("div", "ho"); ui.ho.hidden = true;
    ui.ho.setAttribute("role", "status"); ui.ho.setAttribute("aria-live", "polite");
    ui.panel.appendChild(head);
    if (cfg.notice) ui.panel.appendChild(el("p", "notice", cfg.notice));   // e.g. the home page's demo business
    ui.panel.appendChild(ui.log); ui.panel.appendChild(ui.ho); ui.panel.appendChild(form);
    var foot = poweredBy(cfg, "foot");
    if (foot) ui.panel.appendChild(foot);
    ui.panel.appendChild(ui.status);
    wrap.appendChild(ui.panel);
    attention(wrap, brand.attention || {});
    wrap.appendChild(ui.launch);
    if (ui.tip) wrap.appendChild(ui.tip);
    root.appendChild(style); root.appendChild(wrap);
    ui.wrap = wrap;

    ui.launch.addEventListener("click", function () { toggle(!state.open); });
    ui.close.addEventListener("click", function () { toggle(false); });
    ui.panel.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      if (state.recorder) { e.stopPropagation(); stopRec(true); } else toggle(false);
    });
    form.addEventListener("submit", function (e) { e.preventDefault(); sendText(ui.input.value); });
    if (ui.mic) bindMic(ui.mic);
    if (ui.call) ui.call.addEventListener("click", startCall);
    renderHistory();
    updateNewChat();
  }

  // The chat button's attention effect (branding.attention). The rings sit behind the button and never take clicks;
  // the message bubble opens the chat, and its × hides it for the rest of the visit (so does opening the chat).
  function attention(wrap, a) {
    if (a.animate && (a.style === "ripple" || a.style === "pulse")) {
      var att = el("div", "att " + a.style); att.setAttribute("aria-hidden", "true");
      att.appendChild(el("i")); att.appendChild(el("i"));
      wrap.appendChild(att);
    } else if (a.animate && (a.style === "float" || a.style === "glow" || a.style === "bounce")) {
      wrap.classList.add(a.style);
    }
    if (!a.message_on || !a.message || tipGone()) return;
    var tip = el("div", "tip");
    tip.style.setProperty("--tb", a.bg_color || "#ffffff");
    tip.style.setProperty("--tt", a.text_color || "#1b1f24");
    var msg = el("button", "tip-m", a.message); msg.type = "button";
    var x = el("button", "tip-x"); x.type = "button";
    x.setAttribute("aria-label", "Dismiss message"); x.innerHTML = ICON.close;
    tip.appendChild(msg); tip.appendChild(x);
    msg.addEventListener("click", function () { toggle(true); });
    x.addEventListener("click", function () { hideTip(); ui.launch.focus(); });
    ui.tip = tip;
    setTimeout(function () { if (ui.tip && !state.open) ui.tip.classList.add("show"); }, 1200);
  }
  function tipGone() { try { return sessionStorage.getItem(STORE + "tip") === "1"; } catch (e) { return false; } }
  function hideTip() {
    if (!ui.tip) return;
    try { sessionStorage.setItem(STORE + "tip", "1"); } catch (e) { /* ignore */ }
    var t = ui.tip; ui.tip = null;
    t.classList.remove("show");
    setTimeout(function () { t.remove(); }, 400);
  }

  function updateNewChat() { if (ui.newChat) ui.newChat.hidden = !hasUserMsg(); }

  /** Back to a fresh chat: forget this browser's copy, end a hand-over to a person, show the greeting again. */
  function resetChat() {
    if (state.call) return;
    if (state.ho && state.ho.status !== "closed") {
      postJSON("/conversation/" + encodeURIComponent(state.conv) + "/release", { visitor_id: state.visitor }).catch(function () {});
    }
    clearTimeout(state.pollTimer);
    state.ho = null; state.callOffer = false; state.conv = null; state.history = []; state.restored = false;
    forgetChat();
    ui.log.innerHTML = ""; ui.chips = null;
    renderHandover();
    renderHistory();
    updateNewChat();
    ui.input.value = ""; ui.input.focus();
  }

  /** Chat memory: bring back this browser's chat if it's recent enough. -> true when the panel was open. */
  function restoreChat() {
    var c = load("chat", null), ms = memoryMs();
    if (!c) return false;
    // Anything odd (edited, half-written, another version's format, a clock that jumped) means a fresh chat, never a crash.
    var ROLES = { user: 1, agent: 1, human: 1 };
    var history = Array.isArray(c.history) ? c.history.filter(function (m) {
      return m && typeof m === "object" && ROLES[m.role] && typeof m.text === "string" && m.text.length <= 4000;
    }).slice(-30).map(function (m) {
      return m.role === "human" ? { role: "human", text: m.text, name: typeof m.name === "string" ? m.name.slice(0, 80) : undefined }
        : { role: m.role, text: m.text };
    }) : [];
    var age = Date.now() - Number(c.at);
    var fresh = ms && isFinite(age) && age >= -300000 && age < ms && c.v === state.visitor
      && history.some(function (m) { return m.role === "user"; });
    if (!fresh) { forgetChat(); return false; }
    var ho = c.ho && typeof c.ho === "object" && typeof c.ho.id === "string" ? c.ho : null;
    if (ho && ho.number != null && typeof ho.number !== "string") ho.number = null;
    state.conv = typeof c.conv === "string" && c.conv.length < 100 ? c.conv : null;
    state.history = history; state.ho = state.conv ? ho : null; state.restored = true;
    return c.open === true;
  }

  // The browser copy is only a fast hint. Validate it against the tenant's server-side conversation before showing it.
  // The API checks the visitor id and the existing chat-memory retention window.
  function restoreServerChat() {
    if (!state.conv || !memoryMs()) return Promise.resolve(false);
    return req("/conversation/" + encodeURIComponent(state.conv) + "/restore?visitor_id=" + encodeURIComponent(state.visitor))
      .then(function (res) {
        var messages = Array.isArray(res.messages) ? res.messages.filter(function (m) {
          return m && (m.role === "user" || m.role === "agent" || m.role === "human") && typeof m.text === "string";
        }).slice(-30).map(function (m) {
          var row = m.role === "human" ? { role: "human", text: m.text, name: m.name } : { role: m.role, text: m.text };
          if (m.at) row.at = m.at;
          return row;
        }) : [];
        if (!messages.some(function (m) { return m.role === "user"; })) throw new Error("Conversation unavailable");
        state.history = messages;
        state.ho = res.handover && res.handover.id ? Object.assign({ after: messages.length ? messages[messages.length - 1].at : null }, res.handover) : null;
        var raw = load("chat", null) || {};
        raw.history = state.history; raw.ho = state.ho; raw.at = Date.now(); raw.v = state.visitor;
        try { localStorage.setItem(STORE + "chat", JSON.stringify(raw)); } catch (e) { /* ignore */ }
        return true;
      }).catch(function () {
        forgetChat(); state.conv = null; state.history = []; state.ho = null; state.restored = false;
        return false;
      });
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
    return ICON.mark;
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

  var lastCallAt = 0;
  function startCall(transfer) {
    transfer = transfer === true;          // also a click handler: an event isn't "yes"
    var now = Date.now();
    if (state.call || (now - lastCallAt < 1500)) return;
    lastCallAt = now;
    stopRec(); stopAudio();
    var box = el("div", "callov");
    ui.panel.appendChild(box);
    state.call = { box: box };
    addNote("Call started");
    if (state.callOffer) { state.callOffer = false; renderHandover(); }
    loadCallScript().then(refreshSession).then(function () {  // fresh token: calls can outlast a page visit
      state.call.ctl = window.VoiceAgentCall.start({
        base: BASE, key: KEY, visitorId: state.visitor, conversationId: state.conv, container: box,
        session: state.config.session, onEvent: onCallEvent, poweredBy: state.config.powered_by,
        transfer: transfer
      });
    }).catch(function (e) { endCall(); addNote(e.message || "Calling isn't available right now"); });
  }

  function onCallEvent(evt) {
    if (evt.type === "ready" && evt.conversation_id) { state.conv = evt.conversation_id; save("conv", state.conv); }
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

  function toggle(open, quiet) {
    if (!open && state.call) endCall();
    state.open = open;
    save("open", open);
    ui.panel.hidden = !open;
    ui.wrap.classList.toggle("open", open);
    ui.launch.setAttribute("aria-expanded", String(open));
    ui.launch.innerHTML = open ? ICON.close : launcherIcon();
    ui.launch.setAttribute("aria-label", open ? "Close chat" : "Open chat");
    if (open) hideTip();
    if (quiet) scroll();                 // restored after a reload: don't grab focus from the page
    else if (open) { ui.input.focus(); scroll(); } else { ui.launch.focus(); }
    if (state.ho) schedulePoll(open ? 0 : null);  // poll faster while the chat is open
  }

  function scroll() { ui.log.scrollTop = ui.log.scrollHeight; }

  // ---------- messages ----------
  function addMsg(role, text, keep, name) {
    var n = el("div", "m " + role);
    if (role === "human") n.appendChild(el("span", "who", name || "The team"));
    if (role === "agent" && state.config && state.config.branding && state.config.branding.avatar_url) {
      var avatar = el("img"); avatar.src = abs(state.config.branding.avatar_url); avatar.alt = "";
      avatar.onerror = function () { avatar.remove(); n.classList.remove("with-avatar"); };
      n.classList.add("with-avatar"); n.appendChild(avatar);
    }
    n.appendChild(el("span", null, text));
    ui.log.appendChild(n); scroll();
    if (keep !== false && (role === "user" || role === "agent" || role === "human")) {
      state.history.push(role === "human" ? { role: role, text: text, name: name } : { role: role, text: text });
      state.history = state.history.slice(-30);
      save("history", state.history);
      if (role === "user") updateNewChat();
    }
    return n;
  }
  function addNote(text) { ui.log.appendChild(el("div", "note", text)); scroll(); }

  function renderHistory() {
    addMsg("agent", state.config.greeting || "Hi! How can I help?", false);
    if (state.history.length) {
      state.history.forEach(function (m) { addMsg(m.role, m.text, false, m.name); });
      if (state.restored) {
        var note = el("div", "note restored");
        note.appendChild(el("span", null, "Welcome back. You're continuing your earlier chat."));
        var fresh = el("button", "nc-btn"); fresh.type = "button";
        fresh.innerHTML = ICON.newchat; fresh.appendChild(document.createTextNode("Start a new chat"));
        fresh.addEventListener("click", function () { resetChat(); });
        note.appendChild(fresh); ui.log.appendChild(note); scroll();
      }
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

  function setBusy(on, quiet) {
    state.busy = on;
    ui.send.disabled = on;
    if (ui.mic && !state.recorder) ui.mic.disabled = on;
    typing(on && !quiet);   // quiet: busy with the visitor's own voice message, so no "assistant typing" dots
  }

  function showReply(res) {
    if (res.conversation_id) { state.conv = res.conversation_id; save("conv", state.conv); }
    var reply = res.reply || {};
    if (reply.text) addMsg("agent", reply.text);
    var acts = reply.actions || [];
    var ho = acts.filter(function (a) { return a.type === "handover"; })[0];
    if (ho) startHandover(ho);
    if (acts.some(function (a) { return a.type === "call_offer"; })) {
      state.callOffer = true; renderHandover();
    }
    acts.forEach(function (a) {
      if (a.type === "forward" && !ho) addNote("Connecting you to the team…");
      else if (a.type === "lead_saved") addNote("Thanks — the team has your details.");
      else if (a.type === "end") addNote("Conversation ended");
    });
  }

  function showError(err, retry) {
    var msg = err && err.status === 429 ? (err.detail || "You're sending messages quickly. Please wait a moment.")
      : "Sorry, something went wrong. Please try again.";
    var n = addMsg("err", msg, false);
    if (retry) {
      var b = el("button", "chip", "Try again"); b.type = "button"; b.style.marginLeft = "8px";
      b.addEventListener("click", function () { n.remove(); retry(); });
      n.appendChild(b);
    }
  }

  function clearChips() { if (ui.chips) { ui.chips.remove(); ui.chips = null; } }

  var lastSendAt = 0;
  function sendText(text) {
    text = (text || "").trim();
    var now = Date.now();
    if (!text || state.busy || (now - lastSendAt < 800)) return;
    lastSendAt = now;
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
    if (ho.status === "active") { clearInterval(state.waitTimer); state.waitTimer = null; ho.waitUntil = null; ho.waitExpired = false; }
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
    if (!ho || ho.status === "closed") {
      // the team isn't on the chat: a call here on the website, which rings their phones while the visitor holds
      if (!state.callOffer || state.call) { ui.ho.hidden = true; return; }
      ui.ho.hidden = false;
      var cp = el("p"); cp.textContent = "Talk to the team now";
      var crow = el("div", "row"), cbtn = el("button", "go"), later = el("button", null, "Keep chatting");
      cbtn.type = "button"; cbtn.innerHTML = ICON.phone; cbtn.appendChild(document.createTextNode("Call the team"));
      cbtn.addEventListener("click", function () { startCall(true); });
      later.type = "button";
      later.addEventListener("click", function () { state.callOffer = false; renderHandover(); });
      crow.appendChild(cbtn); crow.appendChild(later);
      ui.ho.appendChild(cp); ui.ho.appendChild(crow);
      ui.log.scrollTop = ui.log.scrollHeight;      // the offer takes room: keep the assistant's last words in view
      return;
    }
    ui.ho.hidden = false;
    var p = el("p");
    if (ho.status === "active") {
      p.textContent = (ho.agent || "Someone from the team") + " has joined the chat";
      ui.ho.appendChild(p);
      return;
    }
    var waiting = ho.waitUntil && ho.waitUntil > Date.now();
    if (waiting) {
      var left = Math.max(1, Math.ceil((ho.waitUntil - Date.now()) / 1000));
      var dots = el("span", "dots"); dots.innerHTML = "<i></i><i></i><i></i>";
      p.appendChild(dots); p.appendChild(document.createTextNode("Waiting " + left + " seconds for a receptionist…"));
    } else if (ho.waitExpired) {
      p.appendChild(document.createTextNode("No receptionist is available right now."));
    } else {
      p.appendChild(document.createTextNode("No receptionist has joined yet."));
    }
    var row = el("div", "row");
    if (ho.number) row.appendChild(telLink(ho.number));
    if (ho.callback) {
      var cb = el("button", null, "Call me now"); cb.type = "button";
      cb.addEventListener("click", requestCallback);
      row.appendChild(cb);
    }
    if (!waiting && !ho.waitExpired) [10, 30].forEach(function (seconds) {
      var wait = el("button", null, "Wait " + seconds + " seconds"); wait.type = "button";
      wait.addEventListener("click", function () { waitForReceptionist(seconds); }); row.appendChild(wait);
    });
    var keep = el("button", null, "Continue with the assistant"); keep.type = "button";
    keep.addEventListener("click", releaseHandover); row.appendChild(keep);
    ui.ho.appendChild(p); ui.ho.appendChild(row);
  }

  function waitForReceptionist(seconds) {
    if (!state.ho || state.ho.status !== "waiting") return;
    clearInterval(state.waitTimer);
    state.ho.waitUntil = Date.now() + seconds * 1000; state.ho.waitExpired = false; save("ho", state.ho);
    renderHandover();
    state.waitTimer = setInterval(function () {
      if (!state.ho || state.ho.status !== "waiting") { clearInterval(state.waitTimer); state.waitTimer = null; return; }
      if (Date.now() >= state.ho.waitUntil) {
        clearInterval(state.waitTimer); state.waitTimer = null; state.ho.waitUntil = null; state.ho.waitExpired = true;
        renderHandover(); poll();
      } else renderHandover();
    }, 1000);
    poll();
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
    clearInterval(state.waitTimer); state.waitTimer = null;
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
      var parts = [], type = rec.mimeType || mime || "audio/webm";
      liveStart();
      rec.ondataavailable = function (e) {
        if (e.data && e.data.size) parts.push(e.data);
        if (state.recorder === rec) liveUpdate(new Blob(parts, { type: type }));
      };
      rec.onstop = function () {
        stream.getTracks().forEach(function (t) { t.stop(); });
        recUI(false);
        if (rec._cancel) { liveEnd(); ui.status.textContent = "Recording cancelled"; return; }
        var blob = new Blob(parts, { type: type });
        if (blob.size > 1000) sendVoice(blob);
        else { liveEnd(); ui.status.textContent = "Recording too short"; }
      };
      state.recorder = rec;
      rec.start(500);           // a chunk every half second, so the words appear while they're spoken
      recUI(true, stream);
      ui.mic.setAttribute("aria-pressed", "true");
      ui.status.textContent = "Listening. Press the mic again to send.";
      state.recTimer = setTimeout(stopRec, 30000);
    }).catch(function () {
      liveEnd();
      addNote("Microphone not available. You can type instead.");
    });
  }

  // The visitor's own bubble, filled in as they talk: dots until the first words arrive.
  function liveStart() {
    liveEnd();
    ui.live = el("div", "m user live waiting", "Listening…");
    ui.live.setAttribute("aria-live", "polite");
    ui.log.appendChild(ui.live); scroll();
    state.liveSeq = (state.liveSeq || 0) + 1;
    state.liveBusy = false;
  }
  function liveText(text) {
    if (!ui.live) return;
    ui.live.classList.remove("waiting");
    ui.live.textContent = text;
    var c = el("span", "caret"); ui.live.appendChild(c);
    scroll();
  }
  function liveUpdate(blob) {
    if (state.liveBusy || !ui.live || blob.size < 600) return;
    state.liveBusy = true;
    var seq = state.liveSeq, ext = /ogg/.test(blob.type) ? "ogg" : /mp4/.test(blob.type) ? "m4a" : "webm";
    var fd = new FormData(); fd.append("audio", blob, "speech." + ext);
    req("/transcribe/live", { method: "POST", body: fd }, 8000).then(function (res) {
      var t = ((res && res.transcript) || "").trim();
      if (t && seq === state.liveSeq && state.recorder) liveText(t);
    }).catch(function () {}).then(function () { if (seq === state.liveSeq) state.liveBusy = false; });
  }
  function liveEnd() { if (ui.live) { ui.live.remove(); ui.live = null; } state.liveSeq = (state.liveSeq || 0) + 1; }

  function stopRec(cancel) {
    clearTimeout(state.recTimer);
    var rec = state.recorder;
    state.recorder = null;
    if (ui.mic) ui.mic.setAttribute("aria-pressed", "false");
    if (rec) rec._cancel = !!cancel;
    if (rec && rec.state !== "inactive") rec.stop(); else recUI(false);
  }

  // Recording bar: timer + a live level meter from the microphone (no audio leaves for this part).
  function recUI(on, stream) {
    var r = state.recui || {};
    if (r.tick) clearInterval(r.tick);
    if (r.raf) cancelAnimationFrame(r.raf);
    if (r.ctx) { try { r.ctx.close(); } catch (e) { /* ignore */ } }
    state.recui = null;
    if (!ui.form) return;
    ui.form.classList.toggle("rec", !!on);
    ui.mic.innerHTML = on ? ICON.send : ICON.mic;
    ui.mic.setAttribute("aria-label", on ? "Send voice message" : "Talk: press to start, press again to send");
    if (!on) { if (!ui.input.disabled) ui.input.focus({ preventScroll: true }); return; }
    var started = Date.now(), bars = ui.recW.children;
    for (var i = 0; i < bars.length; i++) bars[i].style.height = "4px";
    r = state.recui = {};
    ui.recT.textContent = "0:00";
    r.tick = setInterval(function () {
      var sec = Math.floor((Date.now() - started) / 1000);
      ui.recT.textContent = Math.floor(sec / 60) + ":" + ("0" + (sec % 60)).slice(-2);
    }, 250);
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      r.ctx = new AC();
      var an = r.ctx.createAnalyser(); an.fftSize = 512;
      r.ctx.createMediaStreamSource(stream).connect(an);
      var buf = new Uint8Array(an.fftSize), last = 0;
      (function draw(t) {
        r.raf = requestAnimationFrame(draw);
        if (t - last < 70) return;           // ~14 updates a second: a calm, readable meter
        last = t;
        an.getByteTimeDomainData(buf);
        var peak = 0;
        for (var k = 0; k < buf.length; k++) peak = Math.max(peak, Math.abs(buf[k] - 128));
        var h = Math.max(4, Math.min(26, 4 + peak / 128 * 60));
        // shift the bars left and add the newest level on the right
        for (var j = 0; j < bars.length - 1; j++) bars[j].style.height = bars[j + 1].style.height;
        bars[bars.length - 1].style.height = h + "px";
      })(0);
    } catch (e) { /* no meter: the timer still shows it's recording */ }
  }

  // A voice message in the chat: we turn it into text, show it at once as the visitor's message, then
  // send it like typed text. The reply is text only; spoken replies are for calls (the Call button).
  function sendVoice(blob) {
    var ext = /ogg/.test(blob.type) ? "ogg" : /mp4/.test(blob.type) ? "m4a" : "webm";
    var fd = new FormData();
    fd.append("audio", blob, "speech." + ext);
    clearChips();
    setBusy(true, true);
    if (!ui.live) liveStart();
    state.liveSeq++;                      // ignore any live result still in flight
    ui.live.classList.add("finishing");
    if (ui.live.classList.contains("waiting")) ui.live.innerHTML = '<span class="dots"><i></i><i></i><i></i></span>';
    else { var cr = ui.live.querySelector(".caret"); if (cr) cr.remove(); }
    req("/transcribe", { method: "POST", body: fd }, 30000).then(function (res) {
      var text = ((res && res.transcript) || "").trim();
      liveEnd();
      if (!text) {
        addNote("Sorry, I didn't catch that. Try again, or type your message.");
        setBusy(false);
        return;
      }
      addMsg("user", text);               // your words first...
      doChat(text);                       // ...then the assistant's dots and its reply (text only)
    }).catch(function (e) {
      liveEnd();
      setBusy(false);
      showError(e, function () { sendVoice(blob); });
    });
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
      var wasOpen = restoreChat();        // chat memory: last visit's conversation, if recent enough
      return restoreServerChat().then(function () {
        document.body.appendChild(host);
        build(state.config);
        if (script.getAttribute("data-open") === "true") toggle(true);
        else if (wasOpen && state.conv) toggle(true, true);
        if (state.config.voice_enabled) loadFiller();
        if (state.ho) { renderHandover(); schedulePoll(0); }  // a person may have replied while the page was away
        // record the install: once a day per browser is plenty (every page load used to hit the request limit
        // of a visitor browsing several pages, and the console filled with 429s)
        if (!script.hasAttribute("data-no-ping") && Date.now() - (load("ping", 0) || 0) > 86400000) {
          save("ping", Date.now());
          postJSON("/ping", { page: location.href }).catch(function () { /* optional */ });
        }
        window.VoiceAgent = { open: function () { toggle(true); }, close: function () { toggle(false); },
          reset: function () { resetChat(); } };
      });
    }).catch(function (e) {
      console.warn("[voice-agent] not loaded:", e.message);
    });
  }

  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
