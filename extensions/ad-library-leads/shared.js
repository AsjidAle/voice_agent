// Used by the background worker and the pages (popup, results): countries, matching, and the CSV files.

var COUNTRIES = {
  US: "United States", GB: "United Kingdom", CA: "Canada", AU: "Australia", IE: "Ireland", NZ: "New Zealand",
  ZA: "South Africa", IN: "India", PK: "Pakistan", AE: "United Arab Emirates", DE: "Germany", FR: "France",
  ES: "Spain", IT: "Italy", NL: "Netherlands", BE: "Belgium", SE: "Sweden", NO: "Norway", DK: "Denmark",
  PL: "Poland", PT: "Portugal", MX: "Mexico", BR: "Brazil", PH: "Philippines", SG: "Singapore", ALL: "All countries"
};

// Not a business's own website: shared platforms (kept in step with app/mailer.py _SHARED_SITES)
var SHARED_SITES = ["facebook.com", "m.facebook.com", "fb.com", "fb.me", "m.me", "messenger.com", "instagram.com",
  "google.com", "maps.google.com", "goo.gl", "g.page", "linktr.ee", "yelp.com", "nextdoor.com", "wa.me", "whatsapp.com",
  "api.whatsapp.com", "x.com", "twitter.com", "linkedin.com", "youtube.com", "tiktok.com", "angi.com",
  "homeadvisor.com", "thumbtack.com", "checkatrade.com", "bark.com", "business.site", "sites.google.com"];
var FREE_MAIL = ["gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.uk", "ymail.com", "hotmail.com", "hotmail.co.uk",
  "outlook.com", "live.com", "live.co.uk", "msn.com", "aol.com", "icloud.com", "me.com", "mac.com", "comcast.net",
  "att.net", "sbcglobal.net", "verizon.net", "bellsouth.net", "cox.net", "charter.net", "btinternet.com", "sky.com",
  "talktalk.net", "virginmedia.com", "protonmail.com", "proton.me", "gmx.com", "mail.com", "zoho.com"];

function siteKey(url) {
  var host = String(url || "").trim().toLowerCase().replace(/^[a-z][a-z0-9+.-]*:\/\//, "").split("/")[0].split("?")[0].split(":")[0];
  if (host.indexOf("www.") === 0) host = host.slice(4);
  return host.indexOf(".") > 0 && SHARED_SITES.indexOf(host) < 0 ? host : null;
}

function phoneKey(p) {
  var d = String(p || "").replace(/\D/g, "");
  return d.length >= 10 ? d.slice(-10) : null;
}

// Keys that say two finds are the same business (the Reyoz import uses the same rules)
function businessKeys(r) {
  var keys = [];
  if (r.facebook_page) keys.push("page:" + r.facebook_page.toLowerCase().replace(/\/+$/, ""));
  var s = siteKey(r.website);
  if (s) keys.push("site:" + s);
  (r.emails || []).forEach(function (e) {
    var d = e.split("@")[1];
    if (d && FREE_MAIL.indexOf(d) < 0 && siteKey(d)) keys.push("site:" + siteKey(d));
    keys.push("email:" + e);
  });
  (r.phones || []).forEach(function (p) { var k = phoneKey(p); if (k) keys.push("phone:" + k); });
  return keys.filter(function (k, i) { return keys.indexOf(k) === i; });
}

var STOP_WORDS = ["llc", "inc", "co", "ltd", "the", "and", "of", "company", "corp", "limited", "services", "service", "group"];
function nameTokens(s) {
  return String(s || "").toLowerCase().replace(/&/g, " ").replace(/[^a-z0-9 ]/g, " ").split(/\s+/)
    .filter(function (w) { return w && STOP_WORDS.indexOf(w) < 0; });
}
// 1 when every word of the shorter name is in the longer one ("Apex Roofing" vs "Apex Roofing & Restoration Dallas")
function nameSimilarity(a, b) {
  var A = nameTokens(a), B = nameTokens(b);
  if (!A.length || !B.length) return 0;
  var hits = A.filter(function (w) { return B.indexOf(w) >= 0; }).length;
  return hits / Math.min(A.length, B.length);
}

// ---------- CSV ----------
function csvCell(v) {
  var s = v == null ? "" : String(v).replace(/\r?\n/g, " ").trim();
  if (/^[=@]/.test(s)) s = "'" + s;          // never a spreadsheet formula
  return /[",]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}
function toCsv(header, rows) {
  return [header.join(",")].concat(rows.map(function (r) { return header.map(function (k) { return csvCell(r[k]); }).join(","); })).join("\n") + "\n";
}
function slug(s) { return String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 30); }

// The Reyoz import (Platform admin -> Email -> Contacts -> Import CSV): one row per business with an email
var REYOZ_COLUMNS = ["email", "name", "business", "phone", "website", "city", "market", "ad_source", "ad_offer", "ad_url",
  "stage", "lead_source", "tags", "details", "notes"];
function reyozRows(results) {
  return results.filter(function (r) { return !r.duplicate_of && r.email; }).map(function (r) {
    var details = [r.maps_status && "Google Maps: " + r.maps_status, r.maps_category, r.maps_rating && ("Rating " + r.maps_rating + (r.maps_reviews ? " (" + r.maps_reviews + " reviews)" : "")),
      r.address, r.maps_url && "Maps: " + r.maps_url].filter(Boolean).join(" · ");
    var notes = [r.facebook_page && "Facebook: " + r.facebook_page, r.ad_count && (r.ad_count + " active ads"), r.ad_started && "Started " + r.ad_started,
      r.emails.length > 1 && "Other emails: " + r.emails.filter(function (e) { return e !== r.email; }).join(" "),
      r.phones.length > 1 && "Other phones: " + r.phones.filter(function (p) { return p !== r.phone; }).join(" ")].filter(Boolean).join(" · ");
    return { email: r.email, name: "", business: r.business, phone: r.phone, website: r.website, city: r.city,
      market: r.country === "GB" ? "UK" : "US", ad_source: "Meta Ads", ad_offer: (r.ad_text || "").slice(0, 190), ad_url: r.ad_library_url,
      stage: "lead", lead_source: "ads", tags: ["meta-ads", slug(r.keyword), r.country.toLowerCase()].filter(Boolean).join(";"),
      details: details, notes: notes };
  });
}

// Everything that was found, with or without an email (a call list, or to check by hand)
var ALL_COLUMNS = ["business", "email", "all_emails", "phone", "all_phones", "website", "address", "city", "maps_status",
  "maps_name", "maps_phone", "maps_website", "maps_rating", "maps_reviews", "maps_category", "maps_url", "facebook_page",
  "ad_library_url", "ad_count", "ad_started", "ad_text", "keyword", "country", "duplicate_of", "found_at", "problem"];
function allRows(results) {
  return results.map(function (r) {
    var o = {};
    ALL_COLUMNS.forEach(function (k) { o[k] = r[k]; });
    o.all_emails = (r.emails || []).join(" ");
    o.all_phones = (r.phones || []).join(" ");
    return o;
  });
}
