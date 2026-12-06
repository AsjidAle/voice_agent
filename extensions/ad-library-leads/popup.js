var $ = function (id) { return document.getElementById(id); };
var FIELDS = ["country", "keyword", "max", "delay", "onlyRelevant", "maps", "skipSeen", "keepTabs", "base"];

Object.keys(COUNTRIES).forEach(function (code) {
  var o = document.createElement("option");
  o.value = code; o.textContent = COUNTRIES[code] + (code === "ALL" ? "" : " (" + code + ")");
  $("country").appendChild(o);
});

function options() {
  var o = {};
  FIELDS.forEach(function (k) { o[k] = $(k).type === "checkbox" ? $(k).checked : $(k).value; });
  o.keyword = o.keyword.trim();
  return o;
}

chrome.storage.local.get(["options"]).then(function (r) {
  var o = r.options || {};
  FIELDS.forEach(function (k) { if (o[k] === undefined) return; if ($(k).type === "checkbox") $(k).checked = o[k]; else $(k).value = o[k]; });
});

function send(msg) { return chrome.runtime.sendMessage(msg); }

async function show() {
  var r = await chrome.storage.local.get(["run"]);
  var run = r.run, live = (await send({ type: "status" })) || {};
  if (!run) return;
  var pending = (run.queue || []).filter(function (x) { return x.status === "pending"; }).length;
  var busy = live.running;
  var interrupted = !busy && (run.status === "collecting" || run.status === "visiting");
  $("start").hidden = busy;
  $("stop").hidden = !busy;
  $("resume").hidden = busy || !(pending && (run.status === "stopped" || run.status === "paused" || interrupted || run.status === "error"));
  $("status").hidden = false;
  var total = (run.queue || []).length;
  $("bar").firstChild.style.width = total ? Math.round(100 * (run.done || 0) / total) + "%" : (busy ? "8%" : "0");
  var head = busy ? (run.status === "collecting" ? "Reading the Ad Library…" : "Looking up " + (run.done || 0) + " of " + total + "…")
    : interrupted ? "Interrupted (the browser stopped the extension). Press Resume." : "";
  $("message").textContent = (head ? head + "\n" : "") + (run.message || "");
}

$("start").onclick = async function () {
  var o = options();
  if (!o.keyword) { $("keyword").focus(); return; }
  await chrome.storage.local.set({ options: o });
  var r = await send({ type: "start", options: o });
  if (r && !r.ok) alert(r.error || "Couldn't start");
  setTimeout(show, 300);
};
$("resume").onclick = function () { send({ type: "resume" }).then(function () { setTimeout(show, 300); }); };
$("stop").onclick = function () { send({ type: "stop" }).then(function () { setTimeout(show, 300); }); };
$("results").onclick = function () { chrome.tabs.create({ url: chrome.runtime.getURL("results.html") }); };

chrome.storage.onChanged.addListener(function (c) { if (c.run) show(); });
show();
