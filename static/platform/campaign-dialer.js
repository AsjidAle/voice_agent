/* Platform admin > Call campaigns > a campaign's Dialer tab. Rings several of the campaign's numbers at once; the
   first person to answer is put through to this browser over the same audio relay as Phone calls > Make a call,
   while voicemails wait at the beep for Drop voicemail. Polls the server's session about once a second, which is
   also how the server knows someone is here to take the call. When someone answers, the business's Google Maps
   profile opens in a side window and its details show beside the call. */
(function () {
  "use strict";
  var P = window.ReyozPlatform, C = window.ReyozCampaigns;
  if (!P || !C) return;
  var h = P.h, api = P.api;

  var LINE_STATES = {
    dialing: ["Dialling\u2026", "muted"], ringing: ["Ringing", "info"], live: ["Talking to you", "ok"],
    voicemail: ["At the voicemail beep", "warn"], dropping: ["Leaving your voicemail", "info"], abandoning: ["Hanging up", "muted"]
  };
  var RESULTS = [["interested", "Interested"], ["callback", "Call back"], ["not_interested", "Not interested"],
    ["do_not_call", "Do not call"], ["wrong_number", "Wrong number"]];

  function linePill(line) {
    if (line.state !== "ended") {
      var s = LINE_STATES[line.state] || [P.humanise(line.state), "muted"];
      return h("span.status-pill." + s[1], s[0]);
    }
    return line.outcome === "pending" ? h("span.status-pill.muted", "Not reached \u00b7 back in queue") : C.statusPill(line.outcome);
  }

  /** Asks for the microphone when Start is pressed, so the browser's prompt doesn't hold up the first answered call. */
  function primeMic() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      return Promise.reject(new Error("This browser can't use a microphone for calls"));
    }
    return navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
      stream.getTracks().forEach(function (t) { t.stop(); });
    }, function () { throw new Error("Allow the microphone to talk to the people who answer"); });
  }

  var MAPS_PREF = "reyoz.campaigns.openMaps";
  var MAPS_FEATURES = "popup,width=1100,height=860";

  function wantsMaps() { try { return localStorage.getItem(MAPS_PREF) !== "0"; } catch (e) { return true; } }

  /** Opens (or finds) the side window Maps profiles load in. Browsers only allow a new window during a click, so
      Start dialling opens it ahead of time and an answered call just points it at the right business. */
  function mapsWindow(url) {
    var win = window.open(url || "", C.MAPS_WINDOW, MAPS_FEATURES);
    if (win && !url) {
      try {
        if (win.location.href === "about:blank") {
          win.document.title = "Business profile";
          win.document.body.style.cssText = "font:15px system-ui,sans-serif;color:#555;display:grid;place-items:center;height:90vh;margin:0";
          win.document.body.textContent = "The Google Maps profile of whoever answers opens here.";
        }
      } catch (e) { /* already showing a Maps page from an earlier call */ }
      window.focus();
    }
    return win;
  }

  C.dialerInto = function (box, ctx) {
    var timer = null, stopped = false, batch = null, liveFor = "", talked = null;
    var session = P.createCallSession(function (call, ended) {
      if (ended && talked && call.id === talked.call_id) P.toast("Call ended");
      drawLive();
    });

    var count = P.input("number", (ctx.campaign() || {}).lines || 3, { min: 1, max: 10, step: 1, "aria-label": "Numbers at once" });
    var dialBtn = h("button.btn.primary", { type: "button", onclick: dial }, P.icon("phone", 16), " Start dialling");
    var waiting = h("span.small.muted");
    var mapsToggle = P.switchEl("Open the business on Google Maps when someone answers", wantsMaps(), function (e) {
      try { localStorage.setItem(MAPS_PREF, e.target.checked ? "1" : "0"); } catch (err) { /* private mode: this visit only */ }
      openMaps = e.target.checked;
    });
    var openMaps = wantsMaps();
    var bulk = h("div.row.cc-bulk");
    var grid = h("div.cc-lines");
    var live = h("section.card.stack.cc-live", { hidden: true });
    box.appendChild(h("div.stack",
      h("section.card.cc-controls.stack", h("div.row", P.field("Numbers at once", count), dialBtn, waiting), mapsToggle),
      live, bulk, grid,
      h("p.small.muted", "When someone answers, the lines still ringing are hung up and stay in the queue. Voicemail systems stop "
        + "recording after a few seconds of silence, so press Drop voicemail soon after the beep, or turn on automatic drops in Settings. "
        + "Rules for calling and recorded messages differ by country: in the US, recorded messages to mobiles need the person's prior written consent.")));

    P.cleanups.push(function () {
      stopped = true;
      clearTimeout(timer);
      if (session.st.active && !P.isCallEnded(session.st.active.status) && session.st.ws && session.st.ws.readyState === 1) {
        try { session.st.ws.send(JSON.stringify({ type: "hangup" })); } catch (e) { /* closing anyway */ }
      }
      session.cleanup();
      if (batch && batch.active) api("POST", ctx.base + "/session/end").catch(function () {});
    });

    function poll() {
      clearTimeout(timer);
      api("GET", ctx.base + "/session").then(function (s) { if (!stopped) apply(s); }).catch(function () { /* next poll retries */ })
        .then(function () { if (!stopped) timer = setTimeout(poll, batch && batch.active ? 1000 : 4000); });
    }

    function apply(s) {
      batch = s.batch;
      ctx.setCampaign(s.campaign);
      waiting.textContent = s.campaign.queued + " waiting to be called";
      dialBtn.disabled = !!(batch && batch.active) || !s.campaign.queued;
      var line = batch && batch.live_line_id ? batch.lines.filter(function (x) { return x.id === batch.live_line_id; })[0] : null;
      if (line && line.ws_token && liveFor !== line.call_id) {
        liveFor = line.call_id;
        talked = line;
        showBusiness(line);
        session.connectAudio({ id: line.call_id, ws_token: line.ws_token, status: "connected", to_number: line.phone }, false).catch(function (e) {
          P.fail(e);
          api("POST", ctx.base + "/session/lines/" + encodeURIComponent(line.id) + "/hangup").catch(function () {});
        });
      }
      if (line && talked && line.id === talked.id) talked = line;
      drawLines();
      drawLive();
    }

    function showBusiness(line) {
      var url = (line.contact || {}).maps_link;
      if (!openMaps || !url) return;
      if (!mapsWindow(url)) P.toast("Your browser blocked the Google Maps window. Allow pop-ups for this site, or use the Google Maps button.", true);
    }

    function dial() {
      var n = Math.max(1, Math.min(10, parseInt(count.value, 10) || 1));
      dialBtn.disabled = true;
      if (openMaps) mapsWindow("");
      primeMic().then(function () { return api("POST", ctx.base + "/session/dial", { lines: n }); }).then(function (s) {
        talked = null; liveFor = "";
        apply(s); poll();
      }).catch(function (e) { dialBtn.disabled = false; P.fail(e); });
    }

    function act(path, btn) {
      P.busy(btn, api("POST", ctx.base + "/session" + path).then(function (s) { apply(s); }));
    }

    var linesKey = "";
    function drawLines() {
      // redrawn only when a line changes, so a button isn't replaced under the pointer by the next poll
      var key = JSON.stringify(batch ? [batch.active, batch.lines.map(function (x) { return [x.id, x.state, x.outcome, x.error]; })] : null);
      if (key === linesKey) return;
      linesKey = key;
      P.clear(bulk); P.clear(grid);
      if (!batch) return grid.appendChild(h("section.card", P.emptyState("phone", "Ready when you are",
        "Pick how many numbers to ring at once and press Start dialling. Whoever answers first is put through to you.")));
      var atBeep = batch.lines.filter(function (x) { return x.state === "voicemail"; }).length;
      if (atBeep) {
        var dropAll = h("button.btn.primary", { type: "button", onclick: function () { act("/drop-voicemails", dropAll); } },
          P.icon("mail", 15), " Drop voicemail on " + (atBeep === 1 ? "1 line" : "all " + atBeep));
        bulk.appendChild(dropAll);
      }
      if (batch.active) {
        var endAll = h("button.btn.danger", { type: "button", onclick: function () { act("/end", endAll); } }, "End all lines");
        bulk.appendChild(endAll);
      }
      batch.lines.forEach(function (x) { grid.appendChild(lineCard(x)); });
    }

    function lineCard(x) {
      var path = "/lines/" + encodeURIComponent(x.id), actions = [];
      if (x.state === "voicemail") {
        var drop = h("button.btn.sm.primary", { type: "button", onclick: function () { act(path + "/drop-voicemail", drop); } }, "Drop voicemail");
        actions.push(drop);
      }
      if (["dialing", "ringing", "voicemail", "dropping"].indexOf(x.state) >= 0) {
        var hang = h("button.btn.sm", { type: "button", onclick: function () { act(path + "/hangup", hang); } }, "Hang up");
        actions.push(hang);
      }
      return h("article.cc-line" + (x.state === "live" ? ".is-live" : ""), { "data-state": x.state },
        h("div.spread", h("b", x.name || x.business || x.phone), linePill(x)),
        h("div.small.muted.mono", x.phone),
        x.name && x.business ? h("div.small.muted", x.business) : null,
        lineFacts(x),
        x.error ? h("div.small.cc-bad", x.error) : null,
        actions.length ? h("div.row", actions) : null);
    }

    function lineFacts(x) {
      var c = x.contact || {};
      var text = [c.category, c.rating ? "\u2605 " + Number(c.rating).toFixed(1) : "", c.city].filter(Boolean).join(" \u00b7 ");
      return text ? h("div.small.muted", text) : null;
    }

    // the live panel is built once per call; each poll only moves its clock, so typed notes and focus survive
    var panel = null;
    function drawLive() {
      if (!talked) { live.hidden = true; P.clear(live); panel = null; return; }
      live.hidden = false;
      if (!panel || panel.lineId !== talked.id) buildPanel();
      var st = session.st, on = !!(st.active && st.active.id === talked.call_id && !P.isCallEnded(st.active.status));
      var key = on + "|" + st.muted;
      if (panel.key !== key) {
        panel.key = key;
        P.clear(panel.controls);
        P.clear(panel.label).appendChild(document.createTextNode(on ? "On the line with" : "Your last call"));
        if (on) {
          var muteBtn = h("button.btn", { type: "button", onclick: function () { st.muted = !st.muted; drawLive(); } }, st.muted ? "Unmute" : "Mute");
          var hangBtn = h("button.btn.danger", { type: "button", onclick: function () { P.busy(hangBtn, session.hangup()); } }, "Hang up");
          panel.controls.appendChild(h("div.row", panel.clock, muteBtn, hangBtn));
        } else {
          panel.controls.appendChild(h("button.btn", { type: "button", onclick: function () { talked = null; drawLive(); } }, "Done"));
        }
      }
      panel.clock.textContent = P.fmtDur(on && st.connectedAt ? (Date.now() - st.connectedAt) / 1000 : 0);
    }

    function buildPanel() {
      P.clear(live);
      var who = talked.name || talked.business || talked.phone, contactId = talked.contact_id;
      panel = { lineId: talked.id, key: "", label: h("div.small.muted"), controls: h("div"), clock: h("span.cc-timer"),
        notes: h("textarea", { rows: 3, maxlength: 2000, placeholder: "Notes about this call" }), results: h("div.row.cc-results") };
      var info = talked.contact || {};
      panel.notes.value = info.notes || "";
      function drawResults(saved) {
        P.clear(panel.results);
        RESULTS.forEach(function (r) {
          var b = h("button.btn.sm" + (saved === r[0] ? ".primary" : ""), { type: "button", onclick: function () {
            P.busy(b, api("PATCH", ctx.base + "/contacts/" + encodeURIComponent(contactId), { status: r[0], notes: panel.notes.value || undefined })
              .then(function () { P.toast("Saved: " + r[1]); drawResults(r[0]); }));
          } }, r[1]);
          panel.results.appendChild(b);
        });
      }
      drawResults("");
      var script = (ctx.campaign() || {}).notes;
      live.appendChild(h("div.spread",
        h("div", panel.label, h("h2", { style: "margin:2px 0" }, who),
          h("div.small.muted.mono", talked.phone + (talked.name && talked.business ? " \u00b7 " + talked.business : ""))),
        panel.controls));
      var biz = C.businessCard(info);
      if (biz) live.appendChild(biz);
      live.appendChild(h("div", h("div.small", { style: "font-weight:600;margin-bottom:6px" }, "How did it go?"), panel.results));
      live.appendChild(panel.notes);
      if (script) live.appendChild(h("details", { open: true }, h("summary.small", { style: "cursor:pointer;font-weight:600" }, "Your script"), h("div.cc-script.small", script)));
    }

    poll();
  };
})();
