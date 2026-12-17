/* Live call screen for the voice agent widget (contract: app/main.py, "Live call").
 *
 *   window.VoiceAgentCall.start({base, key, visitorId, conversationId, container, onEvent}) -> {hangup()}
 *
 * Mic -> AudioWorklet (ScriptProcessor fallback) -> 16 kHz mono PCM16, ~40 ms frames over a WebSocket.
 * The server does turn-taking; this file plays the audio urls it sends in order, reports each one
 * "played", and drops everything on "stop_audio" (barge-in). Every server event is passed to onEvent;
 * {"type": "closed"} is sent when the caller dismisses the screen.
 */
(function () {
  "use strict";
  if (window.VoiceAgentCall) return;

  var TARGET_SR = 16000;
  var FRAME = 640; // 40 ms at 16 kHz

  var CSS = [
    ".vc{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:space-between;",
    "box-sizing:border-box;padding:24px 16px 20px;background:var(--c,#1f6feb);color:var(--ct,#fff);",
    "font:15px/1.4 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;text-align:center;overflow:hidden;z-index:5}",
    ".vc *{box-sizing:border-box}",
    ".vc-top{width:100%}",
    ".vc-name{font-size:19px;font-weight:600;margin:0;overflow-wrap:anywhere}",
    ".vc-sub{opacity:.8;font-size:13px;margin:2px 0 0}",
    ".vc-timer{font-variant-numeric:tabular-nums;opacity:.85;font-size:14px;margin-top:6px}",
    ".vc-mid{display:flex;flex-direction:column;align-items:center;gap:14px;width:100%}",
    ".vc-orb{position:relative;width:112px;height:112px;display:flex;align-items:center;justify-content:center}",
    ".vc-ring{position:absolute;inset:0;border-radius:50%;background:currentColor;opacity:.16;transform:scale(1);",
    "transition:transform 80ms linear}",
    ".vc-core{position:relative;width:76px;height:76px;border-radius:50%;background:currentColor;opacity:.92;",
    "display:flex;align-items:center;justify-content:center}",
    ".vc-core svg{width:34px;height:34px;fill:var(--c,#1f6feb)}",
    ".vc[data-state=thinking] .vc-core{animation:vc-breathe 1.4s ease-in-out infinite}",
    ".vc[data-state=speaking] .vc-ring{animation:vc-pulse 1.1s ease-out infinite}",
    "@keyframes vc-breathe{50%{opacity:.6}}",
    "@keyframes vc-pulse{0%{transform:scale(1);opacity:.25}100%{transform:scale(1.35);opacity:0}}",
    ".vc-status{font-size:20px;font-weight:600;min-height:28px}",
    ".vc-msg{font-size:15px;max-width:360px}",
    ".vc-btns{display:flex;gap:28px;align-items:flex-start;justify-content:center}",
    ".vc-bottom{display:flex;flex-direction:column;align-items:center;gap:14px}",
    ".vc-pow{font-size:11px;opacity:.75}.vc-pow a{color:inherit;text-decoration:underline;text-underline-offset:2px}.vc-pow a:hover{opacity:1}",
    ".vc-btn{display:flex;flex-direction:column;align-items:center;gap:6px;background:none;border:0;color:inherit;",
    "font:inherit;font-size:13px;cursor:pointer;padding:0}",
    ".vc-btn span.vc-ic{width:60px;height:60px;border-radius:50%;display:flex;align-items:center;justify-content:center;",
    "background:rgba(255,255,255,.18);border:2px solid transparent}",
    ".vc-btn svg{width:26px;height:26px;fill:currentColor}",
    ".vc-btn[aria-pressed=true] span.vc-ic{background:var(--ct,#fff);color:var(--c,#1f6feb)}",
    ".vc-hang span.vc-ic{background:#d92d20;color:#fff}",
    ".vc-close span.vc-ic{background:var(--ct,#fff);color:var(--c,#1f6feb)}",
    ".vc-btn:focus-visible span.vc-ic{outline:3px solid var(--ct,#fff);outline-offset:3px}",
    ".vc-btn[hidden]{display:none}",
    ".vc-xfer{display:flex;flex-direction:column;gap:10px;align-items:center;width:100%;max-width:320px}",
    ".vc-xfer[hidden],.vc-orb[hidden]{display:none}",
    ".vc-tel{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;padding:16px 20px;border-radius:999px;",
    "background:#12b76a;color:#fff;font-size:18px;font-weight:700;text-decoration:none}",
    ".vc-tel svg{width:24px;height:24px;fill:currentColor}",
    ".vc-cb{background:transparent;color:inherit;border:2px solid currentColor;border-radius:999px;padding:10px 18px;",
    "font:inherit;font-weight:600;cursor:pointer;width:100%}",
    ".vc-tel:focus-visible,.vc-cb:focus-visible{outline:3px solid var(--ct,#fff);outline-offset:3px}",
    "@media (max-width:360px){.vc-orb{width:92px;height:92px}.vc-core{width:64px;height:64px}.vc-btns{gap:20px}}",
    "@media (prefers-reduced-motion:reduce){.vc-ring{transition:none}",
    ".vc[data-state] .vc-core,.vc[data-state] .vc-ring{animation:none}}"
  ].join("");

  var ICON = {
    mic: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2z"/></svg>',
    micOff: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 11h-2c0 .74-.16 1.43-.43 2.05l1.46 1.46A6.9 6.9 0 0 0 19 11zm-4 .17V5a3 3 0 0 0-5.94-.6L15 10.34v.83zM4.27 3 3 4.27l6 6V11a3 3 0 0 0 4.07 2.8l1.53 1.53A5 5 0 0 1 7 11H5a7 7 0 0 0 6 6.92V21h2v-3.08a6.9 6.9 0 0 0 2.97-1.11L19.73 21 21 19.73 4.27 3z"/></svg>',
    hang: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 9c-1.6 0-3.15.25-4.6.72v3.1c0 .39-.23.74-.56.9-.98.49-1.87 1.12-2.66 1.85a1 1 0 0 1-1.41-.02L.29 13.08a1 1 0 0 1 0-1.41C3.34 8.78 7.46 7 12 7s8.66 1.78 11.71 4.67a1 1 0 0 1 0 1.41l-2.48 2.47a1 1 0 0 1-1.41.02 11.3 11.3 0 0 0-2.67-1.85 1 1 0 0 1-.56-.9v-3.1A15 15 0 0 0 12 9z"/></svg>',
    close: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 6.41 17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/></svg>',
    phone: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z"/></svg>'
  };

  var STATUS = { connecting: "Connecting\u2026", listening: "Listening\u2026", thinking: "Thinking\u2026",
                 speaking: "Speaking\u2026", muted: "Muted", ended: "Call ended",
                 ringing: "Ringing the team\u2026", connected: "Connected to the team" };

  var END_TEXT = {
    goodbye: "Thanks for calling. The call has ended.",
    forwarded: "Your details have been passed on. Someone will call you back shortly.",
    message: "Your details have been passed on. Someone will call you back shortly.",
    silence: "The call ended because we couldn't hear you.",
    time_limit: "The call reached its time limit.",
    hangup: "You ended the call.",
    bridged: "Your call with the team has ended."
  };

  // AudioWorklet that posts ~40 ms Float32 chunks of channel 0 to the main thread
  var WORKLET = [
    "class VcCapture extends AudioWorkletProcessor{",
    "constructor(){super();this.n=Math.round(sampleRate*0.04);this.b=new Float32Array(this.n);this.i=0}",
    "process(inputs){var ch=inputs[0]&&inputs[0][0];if(!ch)return true;",
    "for(var k=0;k<ch.length;k++){this.b[this.i++]=ch[k];if(this.i===this.n){this.port.postMessage(this.b.slice(0));this.i=0}}",
    "return true}}",
    "registerProcessor('vc-capture',VcCapture);"
  ].join("");

  function el(tag, cls, html) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    return e;
  }

  function fmtTime(s) {
    var m = Math.floor(s / 60), r = s % 60;
    return m + ":" + (r < 10 ? "0" : "") + r;
  }

  /* Box-filter decimator from the context rate to 16 kHz, carrying the fractional position. */
  function Resampler(fromRate) {
    this.ratio = fromRate / TARGET_SR;
    this.pos = 0;
    this.carry = new Float32Array(0);
  }
  Resampler.prototype.push = function (input) {
    var data = input;
    if (this.carry.length) {
      data = new Float32Array(this.carry.length + input.length);
      data.set(this.carry);
      data.set(input, this.carry.length);
    }
    var ratio = this.ratio, out = [], pos = this.pos;
    while (pos + ratio <= data.length) {
      var a = Math.floor(pos), b = Math.max(a + 1, Math.floor(pos + ratio)), sum = 0;
      for (var k = a; k < b; k++) sum += data[k];
      out.push(sum / (b - a));
      pos += ratio;
    }
    var keep = Math.floor(pos);
    this.carry = data.slice(keep);
    this.pos = pos - keep;
    return out;
  };

  function start(opts) {
    opts = opts || {};
    var base = (opts.base || "").replace(/\/+$/, "");
    var container = opts.container;
    var onEvent = typeof opts.onEvent === "function" ? opts.onEvent : function () {};
    var st = { ws: null, stream: null, ctx: null, nodes: [], muted: false, over: false, started: 0,
               timer: null, raf: 0, level: 0, state: "connecting", queue: [], current: null,
               pcm: [], playGen: 0, out: null, an: null, anBuf: null, outs: [], echoGain: [], talkFrames: 0, warm: 0, ducked: false, duckTimer: null,
               hold: null, tone: null, toneTillVoice: false, toneCap: null, liveAt: 0 };

    // ---------- UI ----------
    container.innerHTML = "";
    var root = el("div", "vc");
    root.setAttribute("role", "dialog");
    root.setAttribute("aria-label", "Voice call");
    root.appendChild(el("style", null, CSS));
    var top = el("div", "vc-top");
    var name = el("p", "vc-name");
    name.textContent = opts.name || "Calling\u2026";
    var sub = el("p", "vc-sub");
    sub.textContent = opts.assistantLine || "Virtual assistant";
    var timer = el("div", "vc-timer", "0:00");
    timer.setAttribute("aria-label", "Call duration");
    top.appendChild(name); top.appendChild(sub); top.appendChild(timer);

    var mid = el("div", "vc-mid");
    var orb = el("div", "vc-orb");
    var ring = el("div", "vc-ring");
    orb.appendChild(ring);
    orb.appendChild(el("div", "vc-core", ICON.mic));
    var status = el("div", "vc-status");
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    var msg = el("div", "vc-msg");
    msg.hidden = true;
    var xfer = el("div", "vc-xfer");  // after a transfer: call the team (and "call me now" via Twilio)
    xfer.hidden = true;
    mid.appendChild(orb); mid.appendChild(status); mid.appendChild(msg); mid.appendChild(xfer);

    var btns = el("div", "vc-btns");
    var muteBtn = el("button", "vc-btn vc-mute", '<span class="vc-ic">' + ICON.mic + "</span><span>Mute</span>");
    muteBtn.type = "button";
    muteBtn.setAttribute("aria-pressed", "false");
    var hangBtn = el("button", "vc-btn vc-hang", '<span class="vc-ic">' + ICON.hang + "</span><span>Hang up</span>");
    hangBtn.type = "button";
    var closeBtn = el("button", "vc-btn vc-close", '<span class="vc-ic">' + ICON.close + "</span><span>Close</span>");
    closeBtn.type = "button";
    closeBtn.hidden = true;
    btns.appendChild(muteBtn); btns.appendChild(hangBtn); btns.appendChild(closeBtn);

    // the line under the call: as set for this business ("Powered by Reyoz", its own text, or nothing)
    var pow = el("div", "vc-pow"), pb = opts.poweredBy === undefined ? { name: "Reyoz", url: "https://reyoz.com" } : opts.poweredBy;
    var powA = null;
    if (pb && pb.text) {
      if (pb.url) { powA = el("a"); powA.textContent = pb.text; powA.href = pb.url; } else pow.appendChild(document.createTextNode(pb.text));
    } else if (pb) {
      pow.appendChild(document.createTextNode("Powered by "));
      powA = el("a"); powA.textContent = pb.name;
      powA.href = pb.url + "/?utm_source=widget&utm_medium=referral&utm_campaign=powered_by&utm_content=" + encodeURIComponent(location.hostname);
    }
    if (powA) { powA.target = "_blank"; powA.rel = "noopener"; pow.appendChild(powA); }
    var bottom = el("div", "vc-bottom"); bottom.appendChild(btns); if (pb) bottom.appendChild(pow);
    root.appendChild(top); root.appendChild(mid); root.appendChild(bottom);
    container.appendChild(root);
    setTimeout(function () { try { hangBtn.focus(); } catch (e) {} }, 0);

    // pick up the widget's header title if the caller didn't pass one
    if (!opts.name && base && opts.key) {
      fetch(base + "/api/widget/" + encodeURIComponent(opts.key) + "/config").then(function (r) {
        return r.ok ? r.json() : null;
      }).then(function (c) {
        if (!c) return;
        var b = c.branding || {};
        name.textContent = c.name || name.textContent;
        if (b.assistant_name) sub.textContent = b.assistant_name;
      }).catch(function () {});
    }

    function setState(s) {
      st.state = s;
      if (st.hold && s !== "ended") s = st.hold;      // ringing the team / talking to them: not the assistant's states
      root.setAttribute("data-state", s);
      status.textContent = st.muted && (s === "listening" || s === "connected") ? STATUS.muted : (STATUS[s] || "");
    }
    setState("connecting");

    function emit(evt) {
      try { onEvent(evt); } catch (e) { if (window.console) console.error(e); }
    }

    // ---------- teardown ----------
    function stopMedia() {
      if (st.timer) clearInterval(st.timer);
      if (st.raf) cancelAnimationFrame(st.raf);
      st.timer = null; st.raf = 0;
      st.nodes.forEach(function (n) { try { n.disconnect(); } catch (e) {} });
      st.nodes = [];
      if (st.stream) st.stream.getTracks().forEach(function (t) { t.stop(); });
      st.stream = null;
      ring.style.transform = "scale(1)";
    }

    function finish(text, keepAudio) {
      if (st.over) return;
      st.over = true;
      stopMedia();
      if (!keepAudio) stopAudio();
      stopTone(); st.hold = null;
      if (st.ws && st.ws.readyState <= 1) { try { st.ws.close(); } catch (e) {} }
      setState("ended");
      msg.textContent = text;
      msg.hidden = false;
      muteBtn.hidden = true;
      hangBtn.hidden = true;
      closeBtn.hidden = false;
      setTimeout(function () { try { closeBtn.focus(); } catch (e) {} }, 0);
      // close the audio context once any goodbye/busy line has finished
      var waitAudio = function () {
        if (st.current || st.queue.length) return setTimeout(waitAudio, 300);
        if (st.ctx) { try { st.ctx.close(); } catch (e) {} st.ctx = null; }
      };
      waitAudio();
    }

    closeBtn.addEventListener("click", function () {
      stopAudio();
      if (st.ctx) { try { st.ctx.close(); } catch (e) {} st.ctx = null; }
      container.innerHTML = "";
      emit({ type: "closed" });
    });

    function hangup() {
      if (st.over) return;
      sendJson({ type: "hangup" });
      emit({ type: "end", reason: "hangup", local: true });
      finish(END_TEXT.hangup);
    }
    hangBtn.addEventListener("click", hangup);

    muteBtn.addEventListener("click", function () {
      st.muted = !st.muted;
      muteBtn.setAttribute("aria-pressed", String(st.muted));
      muteBtn.querySelector(".vc-ic").innerHTML = st.muted ? ICON.micOff : ICON.mic;
      muteBtn.lastChild.textContent = st.muted ? "Unmute" : "Mute";
      st.pcm = [];
      sendJson({ type: "mute", on: st.muted });
      setState(st.state);
    });

    // ---------- playback (Web Audio, so stop is instant and no autoplay prompt after the click) ----------
    function absUrl(u) { return /^https?:/i.test(u) ? u : base + u; }

    function playNext() {
      if (st.current || !st.queue.length || !st.ctx) return;
      var item = st.queue.shift(), gen = st.playGen;
      st.current = item;
      item.buffer.then(function (buf) {
        if (gen !== st.playGen || !st.ctx) return;
        var src = st.ctx.createBufferSource();
        src.buffer = buf;
        src.connect(outNode());
        item.src = src;
        src.onended = function () { if (gen === st.playGen) done(item); };
        if (st.toneTillVoice) stopTone();             // nobody answered: the ringing ends as the assistant speaks
        src.start();
      }).catch(function () { if (gen === st.playGen) done(item); });
    }

    function done(item) {
      if (st.current !== item) return;
      st.current = null;
      if (item.id) sendJson({ type: "played", id: item.id });
      playNext();
      if (!st.current && !st.queue.length) resetTalkOver();
    }

    function outNode() {
      if (!st.out) {
        st.out = st.ctx.createGain(); st.out.connect(st.ctx.destination);
        st.an = st.ctx.createAnalyser(); st.an.fftSize = 4096; st.out.connect(st.an);   // what is being played right now
      }
      return st.out;
    }

    // ---------- the caller talking over the agent ----------
    // Echo cancellation turns the caller down while the agent speaks, so the server alone can miss them.
    // We know what we're playing, so we know how loud its echo should be: the mic level over the playback level
    // is learnt as the echo gain (kept across turns: it's the device's), and the echo expected right now is that
    // gain x the playback of the last ~120 ms (the echo arrives a little late). Mic clearly above the expected echo
    // for ~120 ms is the caller: duck the agent at once and tell the server to listen harder (barge_hint).
    // Measuring against the playback (not the echo's loudest moments so far) is what lets callers in at the start
    // of a call, while the browser's echo cancellation is still settling and the echo is loud and uneven.
    // The server then stops the audio ("stop_audio"); if it was a false alarm the volume comes back.
    var TALK = { ratio: 1.8, pct: 0.9, floor: 0.025, frames: 3, warm: 12, memory: 38, delay: 3, duck: 0.15, restoreMs: 1500 };
    function playLevel() {
      if (!st.an) return 0;
      var buf = st.anBuf || (st.anBuf = new Float32Array(st.an.fftSize));
      st.an.getFloatTimeDomainData(buf);
      var n = Math.min(buf.length, Math.round(st.ctx.sampleRate * 0.04)), sum = 0;
      for (var i = buf.length - n; i < buf.length; i++) sum += buf[i] * buf[i];
      return Math.sqrt(sum / n);
    }
    function echoGain() {
      var s = st.echoGain.slice().sort(function (a, b) { return a - b; });
      return s[Math.min(s.length - 1, Math.floor(s.length * TALK.pct))];
    }
    function resetTalkOver() {
      st.outs = []; st.talkFrames = 0; st.warm = 0;
      if (st.duckTimer) { clearTimeout(st.duckTimer); st.duckTimer = null; }
      if (st.out && st.ctx) st.out.gain.setTargetAtTime(1, st.ctx.currentTime, 0.05);
      st.ducked = false;
    }
    function watchTalkOver(rms) {
      if (!st.current || st.ducked || st.muted || st.hold) return;
      st.outs.push(playLevel());
      if (st.outs.length > TALK.delay) st.outs.shift();
      var ref = Math.max.apply(null, st.outs);
      var expect = st.echoGain.length >= 4 ? echoGain() * ref : Infinity;
      st.warm++;
      if (st.warm > TALK.warm && rms > Math.max(TALK.floor, expect * TALK.ratio)) {
        if (++st.talkFrames < TALK.frames) return;
        st.ducked = true;
        st.out.gain.setTargetAtTime(TALK.duck, st.ctx.currentTime, 0.02);
        sendJson({ type: "barge_hint" });
        st.duckTimer = setTimeout(function () { if (st.ducked) { st.ducked = false; st.talkFrames = 0; st.out.gain.setTargetAtTime(1, st.ctx.currentTime, 0.1); } }, TALK.restoreMs);
      } else {
        st.talkFrames = 0;
        if (ref > 0.003) {                 // only while something audible plays: silence says nothing about the echo
          st.echoGain.push(rms / ref);
          if (st.echoGain.length > TALK.memory) st.echoGain.shift();
        }
      }
    }

    // fetch and decode right away so the next sentence is ready when this one ends. A sentence that fails to load
    // (a network blip, the server busy for a moment) is tried twice more before it's skipped, so its words aren't
    // left unspoken on the screen.
    function loadAudio(ctx, url, tries) {
      return fetch(absUrl(url)).then(function (r) {
        if (!r.ok) throw new Error("audio " + r.status);
        return r.arrayBuffer();
      }).then(function (ab) {
        return new Promise(function (res, rej) { ctx.decodeAudioData(ab, res, rej); });
      }).catch(function (e) {
        if (tries <= 1 || st.ctx !== ctx) throw e;
        return new Promise(function (res) { setTimeout(res, 500); }).then(function () { return loadAudio(ctx, url, tries - 1); });
      });
    }

    function enqueue(id, url) {
      if (!st.ctx) return;
      st.queue.push({ id: id, buffer: loadAudio(st.ctx, url, 3) });
      playNext();
    }

    function stopAudio() {
      st.playGen++;
      st.queue = [];
      if (st.current && st.current.src) { try { st.current.src.stop(); } catch (e) {} }
      st.current = null;
      resetTalkOver();
    }

    // ---------- on hold, then talking to the team (a website call put through to the team's phones) ----------
    // The ringing tone is made here (two sine tones, a double ring every 3 s: 0.4 s on, 0.2 off, 0.4 on, 2 off) so
    // the visitor hears the line is being connected while the team's phones ring, with no long silences. When nobody
    // answers it keeps ringing until the assistant's next words start (they take a moment to make), never a silent
    // gap. Once someone answers, their voice arrives as binary frames (PCM16, 16 kHz, mono) and is scheduled back to
    // back, a little ahead of the clock so network jitter doesn't cut words up.
    function startTone() {
      st.toneTillVoice = false;
      if (st.tone || !st.ctx) return;
      var ctx = st.ctx, g = ctx.createGain(), oscs = [440, 480].map(function (f) {
        var o = ctx.createOscillator(); o.frequency.value = f; o.connect(g); o.start(); return o;
      });
      g.gain.value = 0; g.connect(ctx.destination);
      var tone = st.tone = { gain: g, oscs: oscs, timer: null };
      var ring = function (at, s) { g.gain.setTargetAtTime(0.06, at, 0.015); g.gain.setTargetAtTime(0, at + s, 0.015); };
      var burst = function () {
        if (st.tone !== tone || !st.ctx) return;
        if (!st.current && !st.queue.length) {       // not over the assistant's "please hold"
          var t = ctx.currentTime;
          ring(t, 0.4); ring(t + 0.6, 0.4);
          tone.timer = setTimeout(burst, 3000);
        } else tone.timer = setTimeout(burst, 300);
      };
      burst();
    }
    function stopTone() {
      var tone = st.tone;
      st.toneTillVoice = false;
      clearTimeout(st.toneCap);
      if (!tone) return;
      st.tone = null;
      clearTimeout(tone.timer);
      tone.oscs.forEach(function (o) { try { o.stop(); o.disconnect(); } catch (e) {} });
      try { tone.gain.disconnect(); } catch (e) {}
    }
    function playLive(ab) {
      if (!st.ctx || st.over || ab.byteLength < 2) return;
      var pcm = new Int16Array(ab, 0, ab.byteLength >> 1), buf = st.ctx.createBuffer(1, pcm.length, 16000);
      var ch = buf.getChannelData(0);
      for (var i = 0; i < pcm.length; i++) ch[i] = pcm[i] / 32768;
      var src = st.ctx.createBufferSource();
      src.buffer = buf; src.connect(st.ctx.destination);
      var now = st.ctx.currentTime;
      if (st.liveAt < now + 0.02 || st.liveAt > now + 1) st.liveAt = now + 0.12;   // start, or caught up after a gap
      src.start(st.liveAt);
      st.liveAt += buf.duration;
    }
    function onHold(evt) {
      if (st.over) return;
      if (evt.status === "ringing") { st.hold = "ringing"; startTone(); }
      else if (evt.status === "connected") { stopTone(); stopAudio(); st.hold = "connected"; st.bridged = true; }
      else {                                         // nobody answered: back with the assistant, ringing till it speaks
        st.hold = null;
        if (st.tone) { st.toneTillVoice = true; clearTimeout(st.toneCap); st.toneCap = setTimeout(stopTone, 10000); }
      }
      if (st.subWas == null) st.subWas = sub.textContent;
      sub.textContent = st.hold === "ringing" ? "Putting you through" : st.hold === "connected" ? "You're talking to the team" : st.subWas;
      setState(st.hold || "speaking");
    }

    // ---------- socket ----------
    function sendJson(o) {
      if (st.ws && st.ws.readyState === 1) { try { st.ws.send(JSON.stringify(o)); } catch (e) {} }
    }

    function onServer(evt) {
      emit(evt);
      switch (evt.type) {
        case "ready":
          st.started = Date.now();
          st.timer = setInterval(function () {
            timer.textContent = fmtTime(Math.floor((Date.now() - st.started) / 1000));
          }, 500);
          setState("listening");
          break;
        case "state": if (!st.over) setState(evt.state); break;
        // "user" / "agent": the words aren't shown on the call screen (a call, not a chat); the page keeps them
        // for the chat history after the call (onEvent above)
        case "audio": enqueue(evt.id, evt.url); break;
        case "stop_audio": stopAudio(); break;
        case "transfer": if (evt.number) st.transfer = evt; break;
        case "hold": onHold(evt); break;
        case "end":
          if (st.bridged) { finish(END_TEXT.bridged, true); break; }
          finish(st.transfer && evt.reason === "forwarded" ? "The team knows you're waiting. Tap below to call them now."
            : END_TEXT[evt.reason] || "The call has ended.", true);
          if (st.transfer && evt.reason === "forwarded") showTransfer(st.transfer);
          break;
        case "busy":
          if (evt.url) enqueue(null, evt.url);
          finish("All our lines are busy right now. Please try again in a few minutes, or use the chat.", true);
          break;
        case "error":
          if (st.state === "connecting") finish(evt.message || "The call couldn't be connected.");
          break;
      }
    }

    function showTransfer(t) {
      xfer.innerHTML = "";
      var a = el("a", "vc-tel", ICON.phone);
      a.href = "tel:" + String(t.number).replace(/[^\d+]/g, "");
      var n = String(t.number), m = /^\+44(\d{4})(\d{6})$/.exec(n) || /^\+44(\d{3,4})(\d{6,7})$/.exec(n);
      a.appendChild(document.createTextNode("Call " + (m ? "0" + m[1] + " " + m[2] : n)));
      xfer.appendChild(a);
      orb.hidden = true;  // room for the buttons in the small panel
      if (t.mode === "callback") {
        var cb = el("button", "vc-cb");
        cb.type = "button";
        cb.textContent = "Call me now instead";
        cb.addEventListener("click", function () {
          cb.disabled = true; cb.textContent = "Calling you…";
          emit({ type: "request_callback" });
        });
        xfer.appendChild(cb);
      }
      xfer.hidden = false;
      setTimeout(function () { try { a.focus(); } catch (e) {} }, 0);
    }

    function openSocket() {
      var q = "visitor_id=" + encodeURIComponent(opts.visitorId || "");
      if (opts.conversationId) q += "&conversation_id=" + encodeURIComponent(opts.conversationId);
      if (opts.session) q += "&session=" + encodeURIComponent(opts.session);
      if (opts.transfer) q += "&transfer=1";   // the assistant offered this call in the chat: ring the team straight away
      var wsBase = (base || location.origin).replace(/^http/i, "ws");
      var ws;
      try {
        ws = new WebSocket(wsBase + "/api/widget/" + encodeURIComponent(opts.key) + "/call?" + q);
      } catch (e) {
        return finish("The call couldn't be connected.");
      }
      ws.binaryType = "arraybuffer";
      st.ws = ws;
      ws.onmessage = function (m) {
        if (typeof m.data !== "string") { if (st.hold === "connected") playLive(m.data); return; }
        var evt;
        try { evt = JSON.parse(m.data); } catch (e) { return; }
        onServer(evt);
      };
      ws.onerror = function () {};
      ws.onclose = function () {
        if (!st.over) finish(st.started ? "The call was disconnected." : "The call couldn't be connected. Please try again.");
      };
    }

    // ---------- capture ----------
    function onSamples(f32) {
      // mic level for the ring (smoothed RMS)
      var sum = 0;
      for (var i = 0; i < f32.length; i++) sum += f32[i] * f32[i];
      var rms = Math.sqrt(sum / (f32.length || 1));
      st.level = Math.max(rms, st.level * 0.85);
      watchTalkOver(rms);
      if (st.muted || !st.ws || st.ws.readyState !== 1) return;
      var out = st.resampler.push(f32);
      for (var k = 0; k < out.length; k++) st.pcm.push(out[k]);
      while (st.pcm.length >= FRAME) {
        var chunk = st.pcm.splice(0, FRAME), buf = new Int16Array(FRAME);
        for (var j = 0; j < FRAME; j++) {
          var s = Math.max(-1, Math.min(1, chunk[j]));
          buf[j] = s < 0 ? s * 0x8000 : s * 0x7fff;
        }
        st.ws.send(buf.buffer);
      }
    }

    function animate() {
      var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      var lvl = st.muted ? 0 : Math.min(1, st.level * 8);
      ring.style.transform = reduced ? "scale(1)" : "scale(" + (1 + lvl * 0.35).toFixed(3) + ")";
      ring.style.opacity = (0.16 + lvl * 0.3).toFixed(3);
      st.level *= 0.92;
      st.raf = requestAnimationFrame(animate);
    }

    function captureWithWorklet(ctx, source) {
      if (!ctx.audioWorklet || typeof AudioWorkletNode === "undefined" || !window.Blob || !URL.createObjectURL) {
        return Promise.reject(new Error("no worklet"));
      }
      var url = URL.createObjectURL(new Blob([WORKLET], { type: "application/javascript" }));
      return ctx.audioWorklet.addModule(url).then(function () {
        URL.revokeObjectURL(url);
        var node = new AudioWorkletNode(ctx, "vc-capture", { numberOfInputs: 1, numberOfOutputs: 1, channelCount: 1 });
        node.port.onmessage = function (e) { onSamples(e.data); };
        return node;
      });
    }

    function captureWithScriptProcessor(ctx) {
      var node = ctx.createScriptProcessor(2048, 1, 1);
      node.onaudioprocess = function (e) { onSamples(new Float32Array(e.inputBuffer.getChannelData(0))); };
      return node;
    }

    function startCapture() {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        return Promise.reject({ name: "NotSupportedError" });
      }
      return navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 }
      }).then(function (stream) {
        if (st.over) { stream.getTracks().forEach(function (t) { t.stop(); }); return; }
        st.stream = stream;
        var ctx = st.ctx;
        st.resampler = new Resampler(ctx.sampleRate);
        var source = ctx.createMediaStreamSource(stream);
        var mute = ctx.createGain();
        mute.gain.value = 0; // nodes must reach the destination to run, but the mic must not be heard
        return captureWithWorklet(ctx, source).catch(function () {
          return captureWithScriptProcessor(ctx);
        }).then(function (node) {
          source.connect(node);
          node.connect(mute);
          mute.connect(ctx.destination);
          st.nodes = [source, node, mute];
          st.raf = requestAnimationFrame(animate);
        });
      });
    }

    // the AudioContext is created inside the click that called start(), so playback is allowed
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC || !window.WebSocket) {
      finish("Calls aren't supported in this browser. Please use the chat instead.");
    } else {
      st.ctx = new AC();
      if (st.ctx.resume) st.ctx.resume();
      startCapture().then(function () {
        if (!st.over) openSocket();
      }).catch(function (err) {
        var n = err && err.name;
        finish(n === "NotAllowedError" || n === "SecurityError"
          ? "Microphone access was blocked. Allow the microphone for this site to call, or use the chat."
          : n === "NotFoundError" ? "No microphone was found. Please use the chat instead."
          : "The microphone couldn't be started. Please use the chat instead.");
        emit({ type: "error", message: "microphone: " + (n || "unknown"), local: true });
      });
    }

    return { hangup: hangup };
  }

  window.VoiceAgentCall = { start: start };
})();
