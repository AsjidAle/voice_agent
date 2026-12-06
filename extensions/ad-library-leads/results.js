var $ = function (id) { return document.getElementById(id); };
var all = [];

function el(tag, attrs, kids) {
  var e = document.createElement(tag);
  Object.keys(attrs || {}).forEach(function (k) { if (k === "text") e.textContent = attrs[k]; else e.setAttribute(k, attrs[k]); });
  (kids || []).forEach(function (k) { if (k) e.appendChild(typeof k === "string" ? document.createTextNode(k) : k); });
  return e;
}
function link(url, label) { return url ? el("a", { href: url, target: "_blank", rel: "noopener", text: label || url }) : ""; }

function runKey(r) { return (r.keyword || "") + "|" + (r.country || "") + "|" + String(r.found_at || "").slice(0, 10); }

function visible() {
  var run = $("runFilter").value;
  return all.filter(function (r) {
    return (!run || runKey(r) === run) && ($("showDup").checked || !r.duplicate_of) && (!$("emailOnly").checked || r.email);
  });
}

function fillRuns() {
  var keep = $("runFilter").value, keys = [];
  all.forEach(function (r) { var k = runKey(r); if (keys.indexOf(k) < 0) keys.push(k); });
  $("runFilter").innerHTML = "";
  $("runFilter").appendChild(el("option", { value: "", text: "Every run (" + all.length + ")" }));
  keys.reverse().forEach(function (k) {
    var p = k.split("|");
    $("runFilter").appendChild(el("option", { value: k, text: "“" + p[0] + "”, " + (COUNTRIES[p[1]] || p[1]) + ", " + p[2] }));
  });
  $("runFilter").value = keys.indexOf(keep) >= 0 ? keep : "";
}

function draw() {
  var rows = visible(), body = $("rows"), SHOW = 1000;
  body.innerHTML = "";
  rows.slice(-SHOW).reverse().forEach(function (r) {        // the newest first; a long run's table stays quick (exports have every row)
    var verified = /^Verified/.test(r.maps_status || "");
    body.appendChild(el("tr", { class: r.duplicate_of ? "dup" : "" }, [
      el("td", {}, [el("b", { text: r.business || "?" }), r.facebook_page ? el("div", {}, [link(r.facebook_page, "Facebook page")]) : ""]),
      el("td", {}, [r.email || el("span", { class: "muted", text: "none found" }),
        r.emails && r.emails.length > 1 ? el("div", { class: "muted small", text: "+ " + r.emails.slice(1).join(", ") }) : ""]),
      el("td", {}, [r.phone || el("span", { class: "muted", text: "none found" })]),
      el("td", {}, [link(r.website, siteKey(r.website) || r.website)]),
      el("td", { text: r.city || "" }),
      el("td", {}, [el("span", { class: "pill " + (verified ? "ok" : r.maps_url ? "warn" : "off"), text: r.maps_status || "" }),
        r.maps_url ? el("div", { class: "small" }, [link(r.maps_url, (r.maps_rating ? "★ " + r.maps_rating + (r.maps_reviews ? " (" + r.maps_reviews + ")" : "") : "Open") + (r.maps_category ? " · " + r.maps_category : ""))]) : ""]),
      el("td", {}, [link(r.ad_library_url, (r.ad_count || 1) + " ad" + (r.ad_count > 1 ? "s" : "")), el("div", { class: "muted small", text: (r.ad_text || "").slice(0, 90) })]),
      el("td", { class: "small" }, [r.duplicate_of ? el("span", { class: "pill off", text: "Duplicate of " + r.duplicate_of }) : "",
        r.problem ? el("span", { class: "muted", text: r.problem }) : ""])
    ]));
  });
  var shown = visible().filter(function (r) { return !r.duplicate_of; });
  $("counts").textContent = shown.length + " businesses · " + shown.filter(function (r) { return r.email; }).length + " with an email · " +
    shown.filter(function (r) { return /^Verified/.test(r.maps_status || ""); }).length + " verified on Google Maps" +
    (rows.length > SHOW ? " · the table shows the newest " + SHOW + " (exports have all " + rows.length + ")" : "");
}

function download(name, text) {
  var a = el("a", { href: URL.createObjectURL(new Blob([text], { type: "text/csv" })), download: name });
  document.body.appendChild(a); a.click(); a.remove();
}
function fileName(kind) {
  var run = $("runFilter").value.split("|");
  return "lead-finder-" + kind + (run[0] ? "-" + slug(run[0]) + "-" + run[1].toLowerCase() : "") + "-" + new Date().toISOString().slice(0, 10) + ".csv";
}

$("exportReyoz").onclick = function () {
  var rows = reyozRows(visible());
  if (!rows.length) return alert("No businesses with an email to export yet.");
  download(fileName("reyoz"), toCsv(REYOZ_COLUMNS, rows));
};
$("exportAll").onclick = function () {
  var rows = allRows(visible());
  if (!rows.length) return alert("Nothing to export yet.");
  download(fileName("all"), toCsv(ALL_COLUMNS, rows));
};
$("clear").onclick = function () {
  if (confirm("Clear every result? (Export first if you need them. Earlier finds are still remembered for spotting duplicates.)"))
    chrome.storage.local.set({ results: [] });
};
$("forget").onclick = function () {
  if (confirm("Forget which businesses were found before? The next runs will find them again."))
    chrome.storage.local.set({ seen: {} });
};
["runFilter", "emailOnly", "showDup"].forEach(function (id) { $(id).onchange = draw; });

function showLog(run) {
  $("log").textContent = run ? (run.log || []).slice(-6).join("\n") : "";
}

function refresh() {
  chrome.storage.local.get(["results", "run"]).then(function (r) {
    all = r.results || [];
    fillRuns(); draw(); showLog(r.run);
  });
}
var later = null;
chrome.storage.onChanged.addListener(function (c) {
  if (c.results) { if (!later) later = setTimeout(function () { later = null; refresh(); }, all.length > 2000 ? 10000 : 1500); }
  else if (c.run) showLog(c.run.newValue);
});
refresh();
