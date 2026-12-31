/* Platform admin > Marketing > Call campaigns: the campaigns, the numbers each one calls (typed or pasted, from Email
   contacts, or found on Google), the call log and the voicemail-drop recordings. The live Dialer tab of a campaign is
   in campaign-dialer.js. Builds with the helpers app.js shares as window.ReyozPlatform. */
(function () {
  "use strict";
  var P = window.ReyozPlatform;
  if (!P) return;
  var h = P.h, api = P.api;
  var BASE = "/api/platform/campaigns";

  var STATUS = {
    pending: ["Queued", "muted"], calling: ["Calling", "info"], connected: ["Talked", "ok"],
    voicemail_left: ["Voicemail left", "ok"], voicemail: ["Reached voicemail", "warn"], no_answer: ["No answer", "warn"],
    busy: ["Busy", "warn"], abandoned: ["Abandoned", "warn"], failed: ["Failed", "bad"], interested: ["Interested", "ok"],
    not_interested: ["Not interested", "muted"], callback: ["Call back", "info"], do_not_call: ["Do not call", "bad"],
    wrong_number: ["Wrong number", "bad"]
  };
  var REQUEUEABLE = ["no_answer", "busy", "abandoned", "voicemail", "failed"];
  var MAIL_STAGES = [["", "Any stage"], ["lead", "New lead"], ["contacted", "Contacted"], ["demo_sent", "Demo sent"],
    ["replied", "Replied"], ["booked", "Booked"], ["won", "Closed won"], ["lost", "Lost"]];
  var DEFAULT_ABANDON = "Sorry, we called at a busy moment. We'll try you again soon. Goodbye.";

  function statusPill(s) { var x = STATUS[s] || [P.humanise(s), "muted"]; return h("span.status-pill." + x[1], x[0]); }
  function epochIso(t) { return t ? new Date(t * 1000).toISOString() : ""; }
  function textarea(value, attrs) { var t = h("textarea", Object.assign({ rows: 4 }, attrs || {})); t.value = value || ""; return t; }
  function plural(n, one, many) { return n + " " + (n === 1 ? one : many || one + "s"); }

  // the one browser window business Maps profiles open in, so each answered call reuses it instead of piling up tabs
  var MAPS_WINDOW = "reyoz-cc-maps";

  function hostOf(url) { try { return new URL(url).hostname.replace(/^www\./, ""); } catch (e) { return url; } }

  /** What's known about the business behind a number: category and rating, address, its Maps profile and website,
      and the context it was imported with. Links come from the server, which keeps only http(s) and Google Maps ones. */
  function businessCard(c) {
    var stars = c.rating ? "\u2605 " + Number(c.rating).toFixed(1) + (c.reviews ? " (" + c.reviews + " reviews)" : "") : "";
    var facts = [c.category, stars].filter(Boolean).join(" \u00b7 ");
    var where = c.address || c.city;
    var links = [];
    if (c.maps_link) links.push(h("a.btn.sm", { href: c.maps_link, target: MAPS_WINDOW, rel: "noopener" }, P.icon("search", 14), " Google Maps"));
    if (c.website) links.push(h("a.btn.sm", { href: c.website, target: "_blank", rel: "noopener" }, P.icon("arrow", 14), " " + hostOf(c.website)));
    if (!facts && !where && !links.length && !c.context) return null;
    return h("div.stack.cc-biz",
      facts ? h("div.small", facts) : null,
      where ? h("div.small.muted", where) : null,
      links.length ? h("div.row", links) : null,
      c.context ? h("div.small.cc-ctx", c.context) : null);
  }

  // campaign-dialer.js adds dialerInto(box, ctx); it loads after this file
  var C = window.ReyozCampaigns = { BASE: BASE, STATUS: STATUS, MAPS_WINDOW: MAPS_WINDOW, statusPill: statusPill,
    businessCard: businessCard, dialerInto: null };

  P.routes.campaigns = function (parts) {
    var first = (parts || [])[0];
    if (!first || first === "voicemails") return viewList(first || "campaigns");
    viewCampaign(first, parts[1]);
  };

  // ---------- the list: campaigns and voicemail recordings ----------

  function viewList(tab) {
    var tabsBox = h("div"), box = h("div");
    var newBtn = h("button.btn.primary", { type: "button", onclick: function () { editCampaign(null); } }, P.icon("plus", 16), " New campaign");
    P.main.appendChild(h("div", P.header("Call campaigns", "Ring several numbers at once, talk to whoever answers first and leave a recorded message on the voicemails.", newBtn),
      tabsBox, box));
    function show(t) {
      P.clear(tabsBox).appendChild(P.filterTabs([["campaigns", "Campaigns"], ["voicemails", "Voicemail drops"]], t, function (v) {
        history.replaceState(null, "", "#/campaigns" + (v === "voicemails" ? "/voicemails" : ""));
        show(v);
      }));
      P.clear(box).appendChild(P.skTable(5, 4));
      if (t === "voicemails") drawVoicemails(box); else drawCampaigns(box);
    }
    show(tab);
  }

  function drawCampaigns(box) {
    api("GET", BASE).then(function (d) {
      P.clear(box);
      if (!d.campaigns.length) {
        return box.appendChild(h("section.card", P.emptyState("phone", "No call campaigns yet",
          "Make one, add the numbers to call, then dial several of them at once from its Dialer tab.",
          h("button.btn.primary", { type: "button", onclick: function () { editCampaign(null); } }, "New campaign"))));
      }
      box.appendChild(h("section.card.table-card", P.table(["Campaign", "At once", "Queued", "Talked", "Voicemails left", "Numbers", "Updated"],
        d.campaigns.map(function (c) {
          return { item: c, cells: [h("div", h("b", c.name), h("div.small.muted.mono", c.from_number)), String(c.lines), String(c.queued),
            String(c.counts.connected || 0), String(c.counts.voicemail_left || 0), String(c.total), P.ago(c.updated_at)] };
        }), function (c) { location.hash = "#/campaigns/" + encodeURIComponent(c.id); })));
    }).catch(P.fail);
  }

  /** Create or edit a campaign. after(campaign) runs once it's saved; without it a new campaign opens. */
  function editCampaign(c, after) {
    Promise.all([api("GET", "/api/platform/twilio"), api("GET", BASE + "/voicemails")]).then(function (res) {
      var tel = res[0], vms = res[1].voicemails;
      var nums = (tel.numbers || []).map(function (n) {
        return [n.number, n.number + (n.business ? " (" + (n.business.name || n.business.id) + ")" : n.kept ? " (kept for us)" : "")];
      });
      var current = c ? c.from_number : nums.length ? nums[0][0] : "";
      if (current && !nums.some(function (n) { return n[0] === current; })) nums.unshift([current, current]);
      var name = P.input("text", c ? c.name : "", { maxlength: 120, placeholder: "Dallas roofers, March" });
      var from = nums.length ? P.select(nums, current) : P.input("tel", current, { placeholder: "+14409043909" });
      var lines = P.input("number", c ? c.lines : 3, { min: 1, max: 10, step: 1 });
      var ring = P.input("number", c ? c.ring_seconds : 25, { min: 10, max: 60, step: 1 });
      var vm = P.select([["", "No voicemail drop"]].concat(vms.map(function (v) { return [v.id, v.name]; })), c ? c.voicemail_id : (vms[0] || {}).id || "");
      var auto = !!(c && c.auto_voicemail);
      var abandon = textarea(c ? c.abandon_message : "", { rows: 2, maxlength: 300, placeholder: DEFAULT_ABANDON });
      var notes = textarea(c ? c.notes : "", { rows: 4, maxlength: 2000, placeholder: "Your opener and talking points" });
      P.dialog(c ? "Campaign settings" : "New call campaign", [
        P.field("Name", name),
        P.field("Call from", from, nums.length ? "The number people see. Numbers come from Phone calls." : "No numbers yet: connect one in Phone calls, or type a verified number."),
        h("div.row", { style: "gap:12px;align-items:flex-start" },
          P.field("Numbers at once (1\u201310)", lines),
          P.field("Ring for (seconds)", ring)),
        P.field("Voicemail drop", vm, "Played when a line reaches a voicemail. Record or upload one under Voicemail drops."),
        P.switchEl("Leave the voicemail automatically at the beep", auto, function (e) { auto = e.target.checked; }),
        P.field("If a second person answers", abandon, "You're already on a call, so they hear this and the call ends. In the US, say who is calling and how to call back."),
        P.field("Script and notes", notes, "Shown next to the live call.")
      ], [["Cancel", "", function (close) { close(); }], [c ? "Save" : "Create campaign", "primary", function (close, btn) {
        var body = { name: name.value.trim(), from_number: from.value.trim(), lines: parseInt(lines.value, 10) || 3,
          ring_seconds: parseInt(ring.value, 10) || 25, voicemail_id: vm.value, auto_voicemail: auto,
          abandon_message: abandon.value.trim(), notes: notes.value.trim(), provider: c ? c.provider : "" };
        P.busy(btn, api(c ? "PUT" : "POST", c ? BASE + "/" + encodeURIComponent(c.id) : BASE, body).then(function (saved) {
          close();
          P.toast(c ? "Campaign saved" : "Campaign created");
          if (after) after(saved); else location.hash = "#/campaigns/" + encodeURIComponent(saved.id) + "/contacts";
        }));
      }]]);
    }).catch(P.fail);
  }

  // ---------- one campaign ----------

  function viewCampaign(id, tab) {
    var TABS = [["dialer", "Dialer"], ["contacts", "Contacts"], ["calls", "Call log"]];
    tab = TABS.some(function (t) { return t[0] === tab; }) ? tab : "dialer";
    var head = h("div", P.skForm(1)), kpis = h("div.kpis.cc-kpis"), tabsBox = h("div");
    var boxes = { dialer: h("div"), contacts: h("div"), calls: h("div") };
    P.main.appendChild(h("div", h("p.small", { style: "margin:0 0 6px" }, h("a", { href: "#/campaigns" }, "\u2190 All campaigns")),
      head, kpis, tabsBox, boxes.dialer, boxes.contacts, boxes.calls));
    var campaign = null, countsKey = "", drawn = {};
    var ctx = {
      id: id, base: BASE + "/" + encodeURIComponent(id),
      campaign: function () { return campaign; },
      setCampaign: setCampaign,
      refresh: function () { return api("GET", ctx.base).then(setCampaign); },
      reloadContacts: function () { if (drawn.contacts) drawContacts(boxes.contacts, ctx); }
    };
    function setCampaign(c) {
      var key = JSON.stringify([c.counts, c.name, c.from_number, c.lines, c.notes, c.voicemail_id, c.auto_voicemail]);
      campaign = c;
      if (key === countsKey) return c;
      countsKey = key;
      P.clear(head).appendChild(P.header(c.name, c.from_number + " \u00b7 " + plural(c.lines, "number") + " at once", [
        h("button.btn", { type: "button", onclick: function () { editCampaign(c, setCampaign); } }, P.icon("edit", 15), " Settings"),
        h("button.btn.danger", { type: "button", onclick: removeCampaign }, "Delete")]));
      var n = c.counts;
      P.clear(kpis);
      [P.kpi("Queued", c.queued, "list"), P.kpi("Talked", n.connected || 0, "phone"),
        P.kpi("Voicemails left", n.voicemail_left || 0, "mail"), P.kpi("No answer or busy", (n.no_answer || 0) + (n.busy || 0), "clock"),
        P.kpi("Interested", n.interested || 0, "spark")].forEach(function (k) { kpis.appendChild(k); });
      return c;
    }
    function removeCampaign() {
      P.dialog("Delete " + campaign.name + "?", [h("p", "Its " + plural(campaign.total, "number") + " and call log are deleted. Recorded calls stay in Phone calls.")],
        [["Cancel", "", function (close) { close(); }], ["Delete campaign", "danger", function (close, btn) {
          P.busy(btn, api("DELETE", ctx.base).then(function () { close(); P.toast("Campaign deleted"); location.hash = "#/campaigns"; }));
        }]]);
    }
    function show(t) {
      TABS.forEach(function (x) { boxes[x[0]].hidden = x[0] !== t; });
      P.clear(tabsBox).appendChild(P.filterTabs(TABS, t, function (v) { history.replaceState(null, "", "#/campaigns/" + encodeURIComponent(id) + "/" + v); show(v); }));
      if (t === "calls") return drawCalls(boxes.calls, ctx);   // always fresh
      if (drawn[t]) return;
      drawn[t] = true;
      if (t === "dialer") C.dialerInto(boxes.dialer, ctx); else drawContacts(boxes.contacts, ctx);
    }
    ctx.refresh().then(function () { show(tab); }).catch(function (e) {
      P.clear(head).appendChild(h("section.card", P.emptyState("alert", "Campaign not found", e.message || "It may have been deleted.")));
    });
  }

  // ---------- contacts ----------

  function drawContacts(box, ctx) {
    var q = "", status = "", page = 0, timer = null;
    var search = P.input("search", "", { placeholder: "Search numbers, names, businesses", "aria-label": "Search contacts",
      oninput: function () { clearTimeout(timer); timer = setTimeout(function () { q = search.value.trim(); page = 0; load(); }, 250); } });
    var filter = P.select([["", "Every status"]].concat(Object.keys(STATUS).map(function (k) { return [k, STATUS[k][0]]; })), "", {
      "aria-label": "Status", onchange: function () { status = filter.value; page = 0; load(); } });
    var tools = h("div.row.cc-tools", search, filter, h("span.grow"),
      h("button.btn", { type: "button", onclick: function () { addTyped(ctx); } }, P.icon("plus", 15), " Add numbers"),
      h("button.btn", { type: "button", onclick: function () { addFromEmail(ctx); } }, P.icon("mail", 15), " From Email contacts"),
      h("button.btn", { type: "button", onclick: function () { addFromGoogle(ctx); } }, P.icon("search", 15), " Find on Google"),
      h("button.btn", { type: "button", onclick: function () { importCsv(ctx); } }, P.icon("upload", 15), " Import CSV"),
      h("button.btn", { type: "button", onclick: function () { requeue(ctx); } }, P.icon("swap", 15), " Requeue"));
    var list = h("div", P.skTable(6, 5)), foot = h("div.row.pf-pager", { style: "padding:12px 16px" });
    P.clear(box).appendChild(h("section.card.table-card", h("div.pf-pad", tools), list, foot));
    function load() {
      var qs = "?page=" + page + (q ? "&q=" + encodeURIComponent(q) : "") + (status ? "&status=" + status : "");
      api("GET", ctx.base + "/contacts" + qs).then(function (d) {
        P.clear(list); P.clear(foot);
        if (!d.contacts.length) {
          return list.appendChild(P.emptyState("users", q || status ? "No numbers match" : "No numbers yet",
            q || status ? "Try another search or status." : "Add numbers by typing or pasting them, from Email contacts, or by finding businesses on Google."));
        }
        list.appendChild(P.table(["Phone", "Contact", "Status", "Calls", "Last called", "From"], d.contacts.map(function (c) {
          return { item: c, cells: [h("span.mono", c.phone), h("div", h("b", c.name || c.business || "\u2014"), c.name && c.business ? h("div.small.muted", c.business) : null),
            statusPill(c.status), String(c.attempts), c.last_called_at ? P.ago(c.last_called_at) : "\u2014", P.humanise(c.source)] };
        }), function (c) { editContact(ctx, c, load); }));
        var from = d.page * 100 + 1, to = from + d.contacts.length - 1;
        foot.appendChild(h("span.small.muted", from + "\u2013" + to + " of " + d.total));
        foot.appendChild(h("span.grow"));
        foot.appendChild(h("button.btn.sm", { type: "button", disabled: page === 0, onclick: function () { page -= 1; load(); } }, "Previous"));
        foot.appendChild(h("button.btn.sm", { type: "button", disabled: to >= d.total, onclick: function () { page += 1; load(); } }, "Next"));
      }).catch(P.fail);
    }
    load();
  }

  function added(ctx, r) {
    var parts = [plural(r.added, "number") + " added"];
    if (r.duplicates) parts.push(r.duplicates + " already in the campaign");
    if (r.invalid_count) parts.push(r.invalid_count + " couldn't be read" + (r.invalid.length ? " (" + r.invalid.slice(0, 3).join(", ") + ")" : ""));
    P.toast(parts.join(" \u00b7 "), !r.added);
    ctx.refresh(); ctx.reloadContacts();
  }

  function addTyped(ctx) {
    var text = textarea("", { rows: 8, placeholder: "+12145550101, Ann Lee, Acme Roofing\n(214) 555-0102, Bob\n07700 900123" });
    var market = P.select([["US", "US (+1)"], ["UK", "UK (+44)"]], "US");
    P.dialog("Add numbers", [
      P.field("One per line: number, then name and business if you have them", text),
      P.field("Numbers without a country code are", market, "10 digits read as US; a leading 0 as UK.")
    ], [["Cancel", "", function (close) { close(); }], ["Add", "primary", function (close, btn) {
      P.busy(btn, api("POST", ctx.base + "/contacts", { text: text.value, market: market.value }).then(function (r) { close(); added(ctx, r); }));
    }]]);
  }

  function importCsv(ctx) {
    var file = h("input", { type: "file", accept: ".csv,text/csv", "aria-label": "CSV file" });
    var market = P.select([["US", "US (+1)"], ["UK", "UK (+44)"]], "US");
    P.dialog("Import a CSV", [
      h("p.small.muted", "Use the Lead Finder extension's \u201cExport everything\u201d file, or any CSV with a phone column. "
        + "Business, website, address, Google Maps link, category, rating and notes come along, and show on screen when the call connects."),
      P.field("File", file),
      P.field("Numbers without a country code are", market, "Rows with a market or country column use that instead.")
    ], [["Cancel", "", function (close) { close(); }], ["Import", "primary", function (close, btn) {
      var f = file.files && file.files[0];
      if (!f) return P.toast("Choose a CSV file first", true);
      if (f.size > 5e6) return P.toast("That file is over 5 MB; split it and import the parts", true);
      P.busy(btn, f.text().then(function (text) {
        return api("POST", ctx.base + "/contacts", { csv: text, market: market.value });
      }).then(function (r) { close(); added(ctx, r); }));
    }]]);
  }

  function addFromEmail(ctx) {
    api("GET", "/api/platform/mail/contacts").then(function (d) {
      var tag = P.select([["", "Any tag"]].concat((d.tags || []).map(function (t) { return [t, t]; })), "");
      var stage = P.select(MAIL_STAGES, "");
      var q = P.input("search", "", { placeholder: "Name, business, city or email" });
      var count = h("p.small.muted", "");
      function preview() {
        var qs = "?tag=" + encodeURIComponent(tag.value) + "&stage=" + encodeURIComponent(stage.value) + "&q=" + encodeURIComponent(q.value.trim());
        api("GET", "/api/platform/mail/contacts" + qs).then(function (m) {
          count.textContent = plural(m.total, "email contact") + " match. The ones with a phone number are added.";
        }).catch(function () { count.textContent = ""; });
      }
      [tag, stage].forEach(function (el) { el.addEventListener("change", preview); });
      q.addEventListener("input", preview);
      preview();
      P.dialog("Add from Email contacts", [P.field("Tag", tag), P.field("Stage", stage), P.field("Search", q), count],
        [["Cancel", "", function (close) { close(); }], ["Add contacts", "primary", function (close, btn) {
          P.busy(btn, api("POST", ctx.base + "/contacts/from-email", { tag: tag.value, stage: stage.value, q: q.value.trim() })
            .then(function (r) { close(); added(ctx, r); }));
        }]]);
    }).catch(P.fail);
  }

  function addFromGoogle(ctx) {
    api("GET", BASE + "/places").then(function (st) { if (st.configured) googleSearch(ctx); else googleKey(ctx); }).catch(P.fail);
  }

  function googleKey(ctx) {
    var key = P.input("password", "", { placeholder: "AIza\u2026", autocomplete: "off" });
    P.dialog("Connect Google Places", [
      h("p.small", "Businesses come from the Google Places API, Google's official way to search Maps. In Google Cloud, turn on \u201cPlaces API (New)\u201d and make an API key. Searches that return phone numbers are billed by Google."),
      P.field("API key", key, "Kept encrypted. Restrict it to the Places API in Google Cloud.")
    ], [["Cancel", "", function (close) { close(); }], ["Save key", "primary", function (close, btn) {
      if (!key.value.trim()) return P.toast("Paste the API key first", true);
      P.busy(btn, api("PUT", BASE + "/places/key", { api_key: key.value.trim() }).then(function () { close(); googleSearch(ctx); }));
    }]]);
  }

  function googleSearch(ctx) {
    var query = P.input("search", "", { placeholder: "roofers in Dallas TX" });
    var limit = P.select([["20", "20 results"], ["40", "40 results"], ["60", "60 results"]], "20");
    var market = P.select([["US", "US"], ["UK", "UK"]], "US");
    var results = h("div"), picked = {}, found = [];
    var addBtn = h("button.btn.primary", { type: "button", disabled: true, onclick: function () {
      var rows = found.filter(function (r) { return picked[r.place_id]; }).map(function (r) {
        return { phone: r.phone, business: r.business, address: r.address, website: r.website, maps_url: r.maps_url,
          place_id: r.place_id, category: r.category, rating: r.rating, reviews: r.reviews, market: market.value };
      });
      P.busy(addBtn, api("POST", ctx.base + "/contacts", { rows: rows, source: "google", market: market.value }).then(function (r) {
        document.getElementById("dialog").close(); added(ctx, r);
      }));
    } }, "Add chosen");
    function syncAdd() {
      var n = Object.keys(picked).filter(function (k) { return picked[k]; }).length;
      addBtn.disabled = !n; addBtn.textContent = n ? "Add " + plural(n, "business", "businesses") : "Add chosen";
    }
    function search(btn) {
      if (query.value.trim().length < 2) return P.toast("Type what to look for, e.g. roofers in Dallas TX", true);
      P.clear(results).appendChild(P.skTable(4, 4));
      P.busy(btn, api("POST", BASE + "/places/search", { query: query.value.trim(), limit: parseInt(limit.value, 10), market: market.value }).then(function (d) {
        found = d.results; picked = {};
        found.forEach(function (r) { if (r.phone) picked[r.place_id] = true; });
        syncAdd();
        P.clear(results);
        if (!found.length) return results.appendChild(h("p.muted.small", "Google found nothing for that. Try a broader search."));
        results.appendChild(h("p.small.muted", plural(found.length, "business", "businesses") + ", " + d.with_phone + " with a phone number."));
        results.appendChild(h("div.cc-pick", P.table(["", "Business", "Phone", "Rating"], found.map(function (r) {
          var box = h("input", { type: "checkbox", checked: !!picked[r.place_id], disabled: !r.phone, "aria-label": "Add " + r.business,
            onchange: function () { picked[r.place_id] = box.checked; syncAdd(); } });
          return { item: r, cells: [box, h("div", h("b", r.business), h("div.small.muted", [r.category, r.address].filter(Boolean).join(" \u00b7 "))),
            r.phone ? h("span.mono", r.phone) : h("span.small.muted", "No number"), r.rating ? r.rating + " (" + r.reviews + ")" : "\u2014"] };
        }))));
      }).catch(function (e) { P.clear(results); throw e; }));
    }
    var go = h("button.btn", { type: "button", onclick: function () { search(go); } }, P.icon("search", 15), " Search");
    query.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); search(go); } });
    P.dialog("Find businesses on Google", [
      h("div.row", { style: "gap:10px;align-items:flex-end;flex-wrap:wrap" }, h("div.grow", P.field("Search", query)), P.field("Fetch", limit), P.field("Country", market), go),
      results
    ], [["Change API key", "", function (close) { close(); googleKey(ctx); }], ["Close", "", function (close) { close(); }]], addBtn);
    setTimeout(function () { query.focus(); }, 50);
  }

  function requeue(ctx) {
    var counts = (ctx.campaign() || {}).counts || {}, chosen = {};
    var boxes = REQUEUEABLE.map(function (s) {
      chosen[s] = s !== "failed";
      return P.switchEl(STATUS[s][0] + " (" + (counts[s] || 0) + ")", chosen[s], function (e) { chosen[s] = e.target.checked; });
    });
    P.dialog("Put numbers back in the queue", [h("p.small.muted", "They'll be dialled again, oldest first.")].concat(boxes),
      [["Cancel", "", function (close) { close(); }], ["Requeue", "primary", function (close, btn) {
        var statuses = REQUEUEABLE.filter(function (s) { return chosen[s]; });
        if (!statuses.length) return P.toast("Pick at least one result", true);
        P.busy(btn, api("POST", ctx.base + "/contacts/requeue", { statuses: statuses }).then(function (r) {
          close(); P.toast(plural(r.requeued, "number") + " back in the queue"); ctx.refresh(); ctx.reloadContacts();
        }));
      }]]);
  }

  function editContact(ctx, c, after) {
    var options = Object.keys(STATUS).filter(function (k) { return k !== "calling"; }).map(function (k) { return [k, STATUS[k][0]]; });
    var status = P.select(options, c.status === "calling" ? "pending" : c.status, { disabled: c.status === "calling" });
    var notes = textarea(c.notes, { rows: 4, maxlength: 2000 });
    var facts = [c.name && c.business, c.email].filter(Boolean);
    P.dialog(c.name || c.business || c.phone, [
      h("p.mono", c.phone), facts.length ? h("p.small.muted", facts.join(" \u00b7 ")) : null, businessCard(c),
      c.last_error ? h("p.small.cc-bad", c.last_error) : null,
      P.field("Status", status, c.status === "calling" ? "Being called right now." : "Do not call keeps this number out of every campaign."),
      P.field("Notes", notes)
    ], [["Remove", "danger", function (close, btn) {
      P.busy(btn, api("DELETE", ctx.base + "/contacts/" + encodeURIComponent(c.id)).then(function () { close(); P.toast("Removed"); ctx.refresh(); after(); }));
    }], ["Cancel", "", function (close) { close(); }], ["Save", "primary", function (close, btn) {
      var body = { notes: notes.value };
      if (c.status !== "calling") body.status = status.value;
      P.busy(btn, api("PATCH", ctx.base + "/contacts/" + encodeURIComponent(c.id), body).then(function () { close(); P.toast("Saved"); ctx.refresh(); after(); }));
    }]]);
  }

  // ---------- call log ----------

  function drawCalls(box, ctx) {
    P.clear(box).appendChild(P.skTable(5, 4));
    api("GET", ctx.base + "/calls").then(function (d) {
      P.clear(box);
      if (!d.calls.length) return box.appendChild(h("section.card", P.emptyState("clock", "No calls yet", "Every number the Dialer rings shows up here.")));
      box.appendChild(h("section.card.table-card", P.table(["When", "Contact", "Result", "Talk time", "Answered by"], d.calls.map(function (x) {
        return { item: x, cells: [P.ago(epochIso(x.ended_at)), h("div", h("b", x.name || x.business || x.phone), h("div.small.muted.mono", x.phone)),
          x.outcome === "pending" ? h("span.status-pill.muted", "Not reached") : statusPill(x.outcome),
          x.duration_s ? P.fmtDur(x.duration_s) : "\u2014", P.humanise(x.answered_by || "\u2014")] };
      }), function (x) {
        if (!x.admin_call_id) return P.toast("Only calls you talked on are recorded");
        api("GET", "/api/platform/telephony/call/" + encodeURIComponent(x.admin_call_id)).then(function (c) {
          P.dialog("Call with " + (x.name || x.business || x.phone), [P.renderCallInsightCard(c, {})]);
        }).catch(P.fail);
      })));
    }).catch(P.fail);
  }

  // ---------- voicemail drops ----------

  function drawVoicemails(box) {
    api("GET", BASE + "/voicemails").then(function (d) {
      P.clear(box);
      box.appendChild(voicemailMaker(function () { drawVoicemails(box); }));
      if (!d.voicemails.length) return box.appendChild(h("section.card", P.emptyState("mail", "No voicemail recordings yet", "Record one above or upload a WAV or MP3 file.")));
      box.appendChild(h("section.card.table-card", P.table(["Recording", "Length", "Listen", ""], d.voicemails.map(function (v) {
        var del = h("button.btn.sm.danger", { type: "button", onclick: function (e) {
          e.stopPropagation();
          P.busy(del, api("DELETE", BASE + "/voicemails/" + encodeURIComponent(v.id)).then(function () { P.toast("Deleted"); drawVoicemails(box); }));
        } }, "Delete");
        return { item: v, cells: [h("div", h("b", v.name), h("div.small.muted", v.format.toUpperCase() + " \u00b7 " + Math.round(v.bytes / 1024) + " KB \u00b7 " + P.ago(v.created_at))),
          v.seconds ? P.fmtDur(v.seconds) : "\u2014", h("audio", { controls: true, preload: "none", src: v.audio_url }), del] };
      }))));
    }).catch(P.fail);
  }

  function voicemailMaker(done) {
    var name = P.input("text", "", { maxlength: 80, placeholder: "Intro message" });
    var file = h("input", { type: "file", accept: ".wav,.mp3,audio/wav,audio/mpeg" });
    var rec = null, blob = null, clock = h("span.small.muted.mono", "");
    var player = h("audio", { controls: true, hidden: true });
    var recBtn = h("button.btn", { type: "button", onclick: toggle }, P.icon("phone", 15), " Record");
    var save = h("button.btn.primary", { type: "button", onclick: upload }, P.icon("upload", 15), " Save recording");
    function toggle() {
      if (rec) {
        blob = rec.stop(); rec = null;
        recBtn.textContent = "Record again";
        player.src = URL.createObjectURL(blob); player.hidden = false;
        return;
      }
      startRecorder(function (sec) {
        clock.textContent = P.fmtDur(sec) + " / 2:00";
        if (sec >= 120 && rec) toggle();
      }).then(function (r) { rec = r; blob = null; player.hidden = true; recBtn.textContent = "Stop"; }).catch(P.fail);
    }
    function upload() {
      var body = file.files[0] || blob;
      if (!body) return P.toast("Record a message or choose a file first", true);
      var label = name.value.trim() || (file.files[0] ? file.files[0].name.replace(/\.[^.]+$/, "") : "Voicemail");
      P.busy(save, P.request("POST", BASE + "/voicemails?name=" + encodeURIComponent(label),
        { body: body, headers: { "Content-Type": body.type || "application/octet-stream" } }).then(function () { P.toast("Voicemail saved"); done(); }));
    }
    P.cleanups.push(function () { if (rec) rec.stop(); });
    return h("section.card.stack", h("h2", { style: "margin:0" }, "Add a voicemail drop"),
      h("p.small.muted", "Keep it under 30 seconds: say who you are, why you called and how to reach you. Phone audio is mono, so record somewhere quiet."),
      P.field("Name", name),
      h("div.tb-row", recBtn, clock, player),
      P.field("Or upload a WAV or MP3 file", file),
      h("div.row", save));
  }

  /** Records the microphone as a phone-quality WAV (8 kHz, 16-bit mono): what Twilio and SignalWire can play. */
  function startRecorder(onTick) {
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      return Promise.reject(new Error("This browser can't record here. Upload a WAV or MP3 file instead."));
    }
    return navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }).then(function (stream) {
      var ctx = new AC(), source = ctx.createMediaStreamSource(stream), tap = ctx.createScriptProcessor(4096, 1, 1), silent = ctx.createGain();
      var chunks = [], began = Date.now();
      silent.gain.value = 0;
      tap.onaudioprocess = function (e) { chunks.push(new Float32Array(e.inputBuffer.getChannelData(0))); onTick((Date.now() - began) / 1000); };
      source.connect(tap); tap.connect(silent); silent.connect(ctx.destination);
      return { stop: function () {
        [source, tap, silent].forEach(function (n) { try { n.disconnect(); } catch (e) { /* already gone */ } });
        stream.getTracks().forEach(function (t) { t.stop(); });
        var rate = ctx.sampleRate;
        ctx.close();
        return wavBlob(chunks, rate, 8000);
      } };
    });
  }

  function wavBlob(chunks, fromRate, toRate) {
    var total = chunks.reduce(function (n, c) { return n + c.length; }, 0), all = new Float32Array(total), at = 0;
    chunks.forEach(function (c) { all.set(c, at); at += c.length; });
    var frames = Math.floor(total * toRate / fromRate), step = fromRate / toRate;
    var view = new DataView(new ArrayBuffer(44 + frames * 2));
    function ascii(pos, s) { for (var i = 0; i < s.length; i++) view.setUint8(pos + i, s.charCodeAt(i)); }
    ascii(0, "RIFF"); view.setUint32(4, 36 + frames * 2, true); ascii(8, "WAVE"); ascii(12, "fmt ");
    view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true); view.setUint32(24, toRate, true);
    view.setUint32(28, toRate * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true); ascii(36, "data");
    view.setUint32(40, frames * 2, true);
    for (var f = 0; f < frames; f++) {
      // average the source samples this output frame covers: a simple low-pass so the downsampled audio doesn't alias
      var lo = Math.floor(f * step), hi = Math.max(lo + 1, Math.min(total, Math.floor((f + 1) * step))), acc = 0;
      for (var k = lo; k < hi; k++) acc += all[k];
      var v = Math.max(-1, Math.min(1, acc / (hi - lo)));
      view.setInt16(44 + f * 2, v < 0 ? v * 0x8000 : v * 0x7fff, true);
    }
    return new Blob([view.buffer], { type: "audio/wav" });
  }
})();
