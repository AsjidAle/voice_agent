// The run: Ad Library search -> each advertiser's website (and its contact page) -> Google Maps to check and fill in.
// State lives in chrome.storage.local ("run", "results", "seen"), so the popup and the results page show it live
// and a run that was interrupted can be resumed.
importScripts("shared.js");

var DEFAULTS = { country: "US", keyword: "roof repair", max: 30, delay: 3, maps: true, skipSeen: true, keepTabs: false, onlyRelevant: true,
  base: "https://business.facebook.com/ads/library/" };
var run = null, running = false, stopAsked = false, keepAlive = null;

function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
function store(o) { return chrome.storage.local.set(o); }
function load(k) { return chrome.storage.local.get(k).then(function (r) { return r[k]; }); }
function save() { return store({ run: run }); }
function log(msg) {
  run.message = msg;
  run.log = (run.log || []).slice(-199).concat(new Date().toLocaleTimeString() + "  " + msg);
  return save();
}

function libraryUrl(o) {
  return o.base.replace(/\?.*$/, "") + "?active_status=active&ad_type=all&country=" + encodeURIComponent(o.country) +
    "&is_targeted_country=false&media_type=all&q=" + encodeURIComponent(o.keyword) +
    "&search_type=keyword_unordered&sort_data[direction]=desc&sort_data[mode]=total_impressions";
}

// ---------- tabs ----------
function waitLoaded(tabId, timeout) {
  return new Promise(function (resolve) {
    var done = false;
    function finish(ok) { if (done) return; done = true; chrome.tabs.onUpdated.removeListener(on); clearTimeout(t); resolve(ok); }
    function on(id, info) { if (id === tabId && info.status === "complete") finish(true); }
    var t = setTimeout(function () { finish(false); }, timeout || 30000);
    chrome.tabs.onUpdated.addListener(on);
    chrome.tabs.get(tabId).then(function (tab) { if (tab.status === "complete") finish(true); }).catch(function () { finish(false); });
  });
}

// A new tab right after the Ad Library tab ("the next tab"), shown while it's read (hidden tabs render lazily)
async function openNext(url) {
  var index;
  try { index = (await chrome.tabs.get(run.libTabId)).index + 1; } catch (e) { index = undefined; }
  var tab = await chrome.tabs.create({ url: url, index: index, active: true, windowId: run.windowId });
  await waitLoaded(tab.id, 35000);
  return tab;
}

async function go(tabId, url) {
  await chrome.tabs.update(tabId, { url: url, active: true });
  await sleep(300);
  await waitLoaded(tabId, 35000);
}

async function inject(tabId, func, args) {
  try {
    var res = await chrome.scripting.executeScript({ target: { tabId: tabId }, func: func, args: args || [] });
    return res && res[0] ? res[0].result : null;
  } catch (e) {
    return null;        // a browser error page, a PDF, a closed tab...
  }
}

async function closeTabs(ids) {
  for (var i = 0; i < ids.length; i++) { try { await chrome.tabs.remove(ids[i]); } catch (e) { /* already closed */ } }
}

// ---------- read in the page (these run inside the tab: no outside variables) ----------
async function readLibrary(scrollMs) {
  var text = document.body ? document.body.innerText : "";
  if (/\/login/.test(location.pathname) || (!/Library ID/i.test(text) && /Log in|Log Into Facebook/i.test(text) && /password/i.test(text)))
    return { login: true };
  var t0 = Date.now();
  while (Date.now() - t0 < scrollMs) {
    window.scrollTo(0, document.documentElement.scrollHeight);
    await new Promise(function (r) { setTimeout(r, 1200); });
  }
  var count = function (el) { return (el.textContent.match(/Library ID/g) || []).length; };
  var walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), n, marks = [];
  while ((n = walker.nextNode())) if (/Library ID:?\s*\d{5,}/.test(n.nodeValue) && n.parentElement) marks.push(n.parentElement);
  var cards = [], ids = {};
  marks.forEach(function (el) {
    var card = el;                                   // the largest box with just this one ad in it
    while (card.parentElement && card.parentElement !== document.body && count(card.parentElement) <= 1) card = card.parentElement;
    var t = card.innerText || "";
    var libId = (t.match(/Library ID:?\s*(\d+)/) || [])[1];
    if (!libId || ids[libId]) return;
    ids[libId] = 1;
    var page = "", pageUrl = "", pageId = "", landing = [];
    Array.prototype.forEach.call(card.querySelectorAll("a[href]"), function (a) {
      var u;
      try { u = new URL(a.href); } catch (e) { return; }
      if (u.hostname === "l.facebook.com" && u.pathname === "/l.php") { if (u.searchParams.get("u")) landing.push(u.searchParams.get("u")); return; }
      var vp = u.searchParams.get("view_all_page_id");
      if (vp) pageId = vp;
      if (/(^|\.)facebook\.com$/.test(u.hostname)) {
        if (!pageUrl && u.pathname.length > 1 && !/^\/(ads|l\.php|business|help|policies|privacy|legal)/.test(u.pathname) && (a.innerText || "").trim()) {
          pageUrl = "https://www.facebook.com" + u.pathname.replace(/\/+$/, "");
          page = a.innerText.trim().split("\n")[0];
          var m = u.pathname.match(/^\/(?:profile\.php)?\/?(\d{6,})/) || [];
          if (m[1] && !pageId) pageId = m[1];
          var tail = u.pathname.match(/-(\d{9,})\/?$/);
          if (tail && !pageId) pageId = tail[1];
          if (u.pathname === "/profile.php" && u.searchParams.get("id")) { pageId = u.searchParams.get("id"); pageUrl += "?id=" + pageId; }
        }
        return;
      }
      if (/^https?:$/.test(u.protocol) && !/(^|\.)(fb\.com|fb\.me|instagram\.com|messenger\.com|m\.me|whatsapp\.com|wa\.me)$/.test(u.hostname)) landing.push(a.href);
    });
    var lines = t.split("\n").map(function (s) { return s.trim(); }).filter(Boolean);
    var sp = lines.indexOf("Sponsored");
    if (!page && sp > 0) page = lines[sp - 1];
    var caption = lines.filter(function (l) { return /^[A-Z0-9-]+(\.[A-Z0-9-]+)*\.[A-Z]{2,}$/.test(l); })[0] || "";
    var adText = sp >= 0 ? lines.slice(sp + 1).filter(function (l) { return l !== caption && !/^(Learn more|Get quote|Call now|Book now|Sign up|Contact us|Send message|Get offer|Apply now|Shop now)$/i.test(l); }).slice(0, 3).join(" ") : "";
    cards.push({ libId: libId, page: page, pageUrl: pageUrl, pageId: pageId, landing: landing, caption: caption.toLowerCase(),
      adText: adText.slice(0, 400), words: t.slice(0, 2000).toLowerCase(), started: (t.match(/Started running on ([^\n]+)/) || [])[1] || "" });
  });
  return { cards: cards, height: document.documentElement.scrollHeight };
}

function readSite() {
  var out = { url: location.href, title: document.title, siteName: "", emails: [], tel: [], usPhones: [], ukPhones: [], ld: [], contactLinks: [], blocked: false };
  var all = document.body ? document.body.innerText : "";
  out.blocked = all.length < 600 && /access denied|country blocker|not available in your (country|region)|blocked (in|from) your (country|region)|403 forbidden|you have been blocked/i.test(all);
  var add = function (arr, v) { v = (v || "").trim(); if (v && arr.indexOf(v) < 0) arr.push(v); };
  var og = document.querySelector('meta[property="og:site_name"]');
  if (og) out.siteName = og.content || "";
  var cf = function (h) {
    try { var k = parseInt(h.substr(0, 2), 16), s = ""; for (var i = 2; i < h.length; i += 2) s += String.fromCharCode(parseInt(h.substr(i, 2), 16) ^ k); return s; } catch (e) { return ""; }
  };
  document.querySelectorAll('a[href^="mailto:" i]').forEach(function (a) {
    try { add(out.emails, decodeURIComponent(a.getAttribute("href").slice(7).split("?")[0]).toLowerCase()); } catch (e) { /* bad link */ }
  });
  document.querySelectorAll("[data-cfemail]").forEach(function (e) { add(out.emails, cf(e.getAttribute("data-cfemail")).toLowerCase()); });
  document.querySelectorAll('a[href*="/cdn-cgi/l/email-protection#"]').forEach(function (a) { add(out.emails, cf(a.getAttribute("href").split("#")[1]).toLowerCase()); });
  var text = document.body ? document.body.innerText : "";
  (text.match(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,24}/gi) || []).forEach(function (e) { add(out.emails, e.toLowerCase()); });
  (text.match(/[A-Z0-9._%+-]+\s*[\[(]\s*at\s*[\])]\s*[A-Z0-9.-]+\s*[\[(]\s*dot\s*[\])]\s*[A-Z]{2,24}/gi) || []).forEach(function (e) {
    add(out.emails, e.replace(/\s*[\[(]\s*at\s*[\])]\s*/i, "@").replace(/\s*[\[(]\s*dot\s*[\])]\s*/gi, ".").toLowerCase());
  });
  document.querySelectorAll('a[href^="tel:" i]').forEach(function (a) { try { add(out.tel, decodeURIComponent(a.getAttribute("href").slice(4))); } catch (e) { /* bad link */ } });
  (text.match(/(?:\+?1[\s.-]?)?\(?\b[2-9]\d{2}\)?[\s.-]?\d{3}[\s.-]\d{4}\b/g) || []).forEach(function (p) { add(out.usPhones, p); });
  (text.match(/(?:\+44\s?\(?0?\)?\s?|\b0)\d{2,4}[\s-]?\d{3,4}[\s-]?\d{3,4}\b/g) || []).forEach(function (p) { add(out.ukPhones, p); });
  var walk = function (o) {
    if (!o || typeof o !== "object") return;
    if (Array.isArray(o)) { o.forEach(walk); return; }
    if (o["@graph"]) walk(o["@graph"]);
    if (o.telephone || o.email || (o.address && o["@type"])) {
      var a = Array.isArray(o.address) ? o.address[0] : o.address;
      if (typeof a === "string") a = { streetAddress: a };
      a = a || {};
      out.ld.push({ name: typeof o.name === "string" ? o.name : "", telephone: String(o.telephone || ""), email: String(o.email || "").replace(/^mailto:/i, ""),
        street: a.streetAddress || "", city: a.addressLocality || "", region: a.addressRegion || "", postal: a.postalCode || "",
        country: (a.addressCountry && a.addressCountry.name) || a.addressCountry || "" });
    }
  };
  document.querySelectorAll('script[type="application/ld+json"]').forEach(function (s) { try { walk(JSON.parse(s.textContent)); } catch (e) { /* not JSON */ } });
  var here = location.href.split("#")[0];
  document.querySelectorAll("a[href]").forEach(function (a) {
    try {
      var u = new URL(a.href, location.href);
      if (u.hostname === location.hostname && u.href.split("#")[0] !== here && /contact|get-in-touch|get in touch|reach us|reach-us|about/i.test((a.innerText || "") + " " + u.pathname))
        add(out.contactLinks, u.href.split("#")[0]);
    } catch (e) { /* bad link */ }
  });
  out.contactLinks.sort(function (a, b) { return (/contact/i.test(b) ? 1 : 0) - (/contact/i.test(a) ? 1 : 0); });
  return out;
}

async function readMaps() {
  var wait = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
  var t0 = Date.now();
  while (Date.now() - t0 < 15000) {
    var body = document.body ? document.body.innerText : "";
    if (/\/sorry\//.test(location.href) || /unusual traffic|not a robot/i.test(body)) return { captcha: true };
    if (/consent\.google/.test(location.hostname)) return { consent: true };
    var h1 = document.querySelector("h1.DUwDvf") || document.querySelector('div[role="main"] h1');
    if (h1 && h1.innerText.trim()) {
      await wait(1500);
      var q = function (s) { return document.querySelector(s); };
      var phone = q('[data-item-id^="phone:tel:"]'), site = q('a[data-item-id="authority"]'), addr = q('[data-item-id="address"]');
      var rating = q("div.F7nice"), cat = q("button.DkEaL");
      var rt = rating ? rating.innerText.replace(/\n/g, " ") : "";
      var web = site ? site.href : "";
      try { var wu = new URL(web); if (/google\./.test(wu.hostname) && wu.searchParams.get("q")) web = wu.searchParams.get("q"); } catch (e) { /* none */ }
      return { place: { name: h1.innerText.trim(), phone: phone ? phone.getAttribute("data-item-id").replace("phone:tel:", "") : "",
        website: web, address: addr ? (addr.getAttribute("aria-label") || addr.innerText || "").replace(/^Address:\s*/i, "").trim() : "",
        rating: (rt.match(/^\s*([\d.]+)/) || [])[1] || "", reviews: ((rt.match(/\(([\d,.]+)\)/) || [])[1] || "").replace(/[,.]/g, ""),
        category: cat ? cat.innerText.trim() : "", url: location.href } };
    }
    var feed = document.querySelector('div[role="feed"]');
    if (feed) {
      await wait(1500);
      var items = Array.prototype.map.call(feed.querySelectorAll('a[href*="/maps/place/"]'), function (a) {
        return { name: a.getAttribute("aria-label") || "", href: a.href };
      }).filter(function (x) { return x.name; });
      if (items.length) return { list: items.slice(0, 10) };
    }
    if (/Google Maps can't find|No results found/i.test(body)) return { none: true };
    await wait(500);
  }
  return { none: true };
}

// ---------- tidy what was read ----------
var JUNK_EMAIL = /(\.(png|jpe?g|gif|svg|webp|css|js|ico|mp4)$)|(@(example|domain|email|yourdomain|yoursite|company|sentry|wixpress|sentry-next)\.)|(^(name|you|your|user|username|john|jane|first\.last|email)@)|(@(sentry\.io|wixpress\.com|godaddy\.com|squarespace\.com|wix\.com))/i;
function cleanEmails(list, domain) {
  var seen = [];
  list.forEach(function (e) {
    e = String(e || "").trim().toLowerCase().replace(/^mailto:/, "").replace(/[.,;:]+$/, "");
    if (/^[^@\s]{1,64}@[a-z0-9.-]+\.[a-z]{2,24}$/.test(e) && !JUNK_EMAIL.test(e) && seen.indexOf(e) < 0) seen.push(e);
  });
  var score = function (e) {
    var d = e.split("@")[1], s = 0;
    if (domain && (d === domain || domain.endsWith("." + d) || d.endsWith("." + domain))) s += 10;
    if (/^(info|office|contact|hello|sales|admin|service|support|estimates?|quotes?|team)@/.test(e)) s += 3;
    if (FREE_MAIL.indexOf(d) >= 0) s += 1;
    return s;
  };
  return seen.sort(function (a, b) { return score(b) - score(a); });
}

function cleanPhones(list, country) {
  var out = [], keys = [];
  list.forEach(function (p) {
    var d = String(p || "").replace(/[^\d+]/g, ""), digits = d.replace(/\D/g, ""), show = String(p).trim();
    if (country === "GB") {
      if (digits.indexOf("44") === 0) digits = "0" + digits.slice(2);
      if (!/^0\d{9,10}$/.test(digits)) return;
    } else if (country === "US" || country === "CA") {
      if (digits.length === 11 && digits[0] === "1") digits = digits.slice(1);
      if (!/^[2-9]\d{9}$/.test(digits)) return;
      show = "(" + digits.slice(0, 3) + ") " + digits.slice(3, 6) + "-" + digits.slice(6);
    } else if (digits.length < 8) return;
    var k = digits.slice(-10);
    if (keys.indexOf(k) < 0) { keys.push(k); out.push(show); }
  });
  return out;
}

function cityFrom(address, country) {
  var parts = String(address || "").split(",").map(function (s) { return s.trim(); }).filter(Boolean);
  if (parts.length && /united states|usa|united kingdom|uk|canada|australia/i.test(parts[parts.length - 1])) parts.pop();
  for (var i = parts.length - 1; i > 0; i--) if (/^[A-Z]{2}\s+\d{5}/.test(parts[i]) || /^[A-Z]{2}\s+[A-Z]\d[A-Z]/.test(parts[i])) return parts[i - 1];
  if (country === "GB" && parts.length) return parts[parts.length - 1].replace(/\s*[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}$/i, "").trim();
  return parts.length > 1 ? parts[parts.length - 2] : "";
}

// ---------- a business's website ----------
async function scrapeSite(url, tabs) {
  var tab = await openNext(url);
  tabs.push(tab.id);
  await sleep(2000);
  var first = await inject(tab.id, readSite);
  if (!first) return null;
  var pages = [first];
  var links = first.contactLinks.slice(0, 2);
  var home = new URL(first.url).origin + "/";
  if (first.url.split("#")[0] !== home && links.indexOf(home) < 0 && !first.blocked) links.push(home);   // the ad led to a landing page
  for (var i = 0; i < links.length && !stopAsked; i++) {
    await go(tab.id, links[i]);
    await sleep(1500);
    var p = await inject(tab.id, readSite);
    if (p) pages.push(p);
    if (p && i === links.length - 1 && p.url.split("#")[0] === home && p.contactLinks.length && !pages.some(function (x) { return x.emails.length; })) {
      var more = p.contactLinks.filter(function (u) { return links.indexOf(u) < 0; })[0];      // the home page's own contact page
      if (more) links.push(more);
    }
  }
  var domain = siteKey(first.url);
  var ld = pages.reduce(function (a, p) { return a.concat(p.ld); }, []);
  var phonesIn = ld.map(function (x) { return x.telephone; });
  pages.forEach(function (p) { phonesIn = phonesIn.concat(p.tel); });
  pages.forEach(function (p) { phonesIn = phonesIn.concat(run.country === "GB" ? p.ukPhones : p.usPhones); });
  var place = ld.filter(function (x) { return x.city || x.street; })[0] || {};
  return {
    url: first.url, origin: new URL(first.url).origin, domain: domain,
    name: (ld.filter(function (x) { return x.name; })[0] || {}).name || first.siteName || "",
    emails: cleanEmails(ld.map(function (x) { return x.email; }).concat(pages.reduce(function (a, p) { return a.concat(p.emails); }, [])), domain),
    phones: cleanPhones(phonesIn, run.country),
    address: [place.street, place.city, [place.region, place.postal].filter(Boolean).join(" ")].filter(Boolean).join(", "),
    city: place.city || "",
    blocked: pages.every(function (p) { return p.blocked; })
  };
}

// ---------- Google Maps: find the business, and check it's the same one ----------
async function mapsLookup(r, site, tabs) {
  var where = (site && site.city) || COUNTRIES[r.country] || "";
  var queries = [];
  if (site && site.phones[0]) queries.push({ q: site.phones[0], by: "phone" });
  queries.push({ q: ((site && site.name) || r.business) + " " + where, by: "name" });
  var tabId = null;
  for (var i = 0; i < queries.length && !stopAsked; i++) {
    var url = "https://www.google.com/maps/search/" + encodeURIComponent(queries[i].q.trim()) + "?hl=en";
    if (tabId === null) { var tab = await openNext(url); tabId = tab.id; tabs.push(tabId); } else await go(tabId, url);
    var res = await inject(tabId, readMaps);
    if (res && res.list) {
      var best = res.list.map(function (x) { return { x: x, s: nameSimilarity(x.name, r.business) }; })
        .sort(function (a, b) { return b.s - a.s; })[0];
      if (!best || best.s < 0.5) continue;
      await go(tabId, best.x.href);
      res = await inject(tabId, readMaps);
    }
    if (!res) continue;
    if (res.captcha || res.consent) {
      tabs.splice(tabs.indexOf(tabId), 1);         // left open, for the person to deal with
      return { blocked: res.captcha ? "Google asked to check you're not a robot" : "Google wants you to accept its cookies" };
    }
    if (!res.place) continue;
    var p = res.place;
    var phoneMatch = !!(site && phoneKey(p.phone) && site.phones.some(function (x) { return phoneKey(x) === phoneKey(p.phone); }));
    var siteMatch = !!(site && siteKey(p.website) && siteKey(p.website) === site.domain);
    var nameMatch = nameSimilarity(p.name, r.business) >= 0.6 || (site && site.name && nameSimilarity(p.name, site.name) >= 0.6);
    if (!phoneMatch && !siteMatch && !nameMatch) continue;           // someone else
    p.status = phoneMatch && siteMatch ? "Verified (phone + website)" : phoneMatch ? "Verified (phone)" : siteMatch ? "Verified (website)"
      : site ? "Name matches, phone and website differ: check" : "Found by name (no website in the ad)";
    return p;
  }
  return null;
}

// Facebook's keyword search is loose ("roof repair" also brings shops and car ads): an advertiser counts when its page
// name has a word of the keyword ("Apex Roofing" for "roof repair") or its ad has every word of it
function isRelevant(card, keyword) {
  var words = String(keyword || "").toLowerCase().split(/[^a-z0-9]+/).filter(function (w) { return w.length >= 3; });
  if (!words.length) return true;
  var name = String(card.page || "").toLowerCase(), text = card.words || "";
  return words.some(function (w) { return w.length >= 4 && name.indexOf(w) >= 0; }) || words.every(function (w) { return text.indexOf(w) >= 0; });
}

// ---------- one advertiser ----------
function pickLanding(item) {
  var urls = (item.landing || []).filter(function (u) { return siteKey(u); });
  if (urls.length) return urls[0];
  return item.caption && siteKey(item.caption) ? "https://" + item.caption : "";
}

async function lookUp(item) {
  var r = { business: item.page, facebook_page: item.pageUrl, ad_count: item.libIds.length, ad_text: item.adText, ad_started: item.started,
    ad_library_url: item.pageId ? "https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=" + run.country + "&view_all_page_id=" + item.pageId
      : "https://www.facebook.com/ads/library/?id=" + item.libIds[0],
    keyword: run.keyword, country: run.country, found_at: new Date().toISOString(), emails: [], phones: [], email: "", phone: "",
    website: "", address: "", city: "", maps_status: run.maps ? "Not found on Google Maps" : "Not checked", problem: "" };
  var tabs = [];
  try {
    var site = null, landing = pickLanding(item);
    if (landing) {
      await log(item.page + ": reading " + siteKey(landing));
      site = await scrapeSite(landing, tabs);
      if (!site) r.problem = "The website didn't open";
      else if (site.blocked) r.problem = "The website turns away visitors from your country (a VPN in " + (COUNTRIES[run.country] || run.country) + " gets past it)";
    }
    var m = null;
    if (run.maps && !stopAsked) {
      await log(item.page + ": checking Google Maps");
      m = await mapsLookup(r, site, tabs);
      if (m && m.blocked) return { blocked: m.blocked };
      // no email yet and Maps knows a (different) website: read that one too
      if (m && siteKey(m.website) && (!site || (!site.emails.length && siteKey(m.website) !== site.domain)) && !stopAsked) {
        await log(item.page + ": reading " + siteKey(m.website) + " (from Google Maps)");
        var s2 = await scrapeSite(m.website, tabs);
        if (s2) {
          if (!site) site = s2;
          else { site.emails = site.emails.concat(s2.emails); site.phones = cleanPhones(site.phones.concat(s2.phones), run.country); }
          if (siteKey(m.website) === s2.domain && m.status.indexOf("Verified") < 0) {
            var pm = s2.phones.some(function (x) { return phoneKey(x) === phoneKey(m.phone); });
            m.status = pm ? "Verified (phone + website)" : "Verified (website)";
          }
        }
      }
    }
    if (site) {
      r.website = site.origin;
      r.emails = cleanEmails(site.emails, site.domain);
      r.phones = site.phones.slice();
      r.address = site.address;
      r.city = site.city;
    }
    if (m) {
      r.maps_status = m.status; r.maps_name = m.name; r.maps_phone = m.phone; r.maps_website = m.website; r.maps_rating = m.rating;
      r.maps_reviews = m.reviews; r.maps_category = m.category; r.maps_url = m.url;
      if (!r.website && siteKey(m.website)) r.website = m.website;
      r.phones = cleanPhones(r.phones.concat(m.phone ? [m.phone] : []), run.country);
      if (!r.address) r.address = m.address;
      if (!r.city) r.city = cityFrom(m.address, run.country);
    }
    r.email = r.emails[0] || "";
    r.phone = (m && m.status.indexOf("Verified") === 0 && m.phone ? cleanPhones([m.phone], run.country)[0] : "") || r.phones[0] || "";
    if (!r.email && !r.phone && !r.problem) r.problem = "No email or phone found";
    return r;
  } finally {
    if (!run.keepTabs) await closeTabs(tabs);
  }
}

// ---------- the run ----------
async function collect() {
  var cur = (await chrome.tabs.query({ active: true, lastFocusedWindow: true }))[0];
  var tab = await chrome.tabs.create({ url: libraryUrl(run), index: cur ? cur.index + 1 : undefined, active: true });
  run.libTabId = tab.id; run.windowId = tab.windowId;
  await log("Opened the Ad Library: " + run.keyword + " in " + (COUNTRIES[run.country] || run.country));
  await waitLoaded(tab.id, 40000);
  await sleep(3500);
  var seen = (await load("seen")) || {};
  var byKey = {}, order = [], still = 0, lastHeight = 0;
  for (var round = 0; round < 80 && !stopAsked; round++) {
    var res = await inject(tab.id, readLibrary, [7000]);
    if (!res) throw new Error("Couldn't read the Ad Library page");
    if (res.login) throw new Error("Facebook wants you to log in: log in, then press Start again (or use www.facebook.com/ads/library in Options)");
    var added = 0;
    res.cards.forEach(function (c) {
      if (!c.page && !c.pageUrl) return;
      var key = c.pageId ? "id:" + c.pageId : c.pageUrl ? c.pageUrl.toLowerCase() : "name:" + c.page.toLowerCase();
      var a = byKey[key];
      if (!a) {
        a = byKey[key] = { key: key, page: c.page, pageUrl: c.pageUrl, pageId: c.pageId, libIds: [], landing: [], caption: c.caption,
          adText: c.adText, started: c.started, status: "pending", relevant: false };
        order.push(key); added++;
      }
      if (a.libIds.indexOf(c.libId) < 0) a.libIds.push(c.libId);
      c.landing.forEach(function (u) { if (a.landing.indexOf(u) < 0) a.landing.push(u); });
      if (!a.relevant) a.relevant = isRelevant(c, run.keyword);
      if (!a.caption) a.caption = c.caption;
      if (!a.pageId) a.pageId = c.pageId;
    });
    var fresh = order.filter(function (k) {
      var p = byKey[k].pageUrl && "page:" + byKey[k].pageUrl.toLowerCase();
      return !(run.skipSeen && p && seen[p]) && (!run.onlyRelevant || byKey[k].relevant);
    });
    await log("Ad Library: " + order.length + " advertisers found (" + fresh.length + " new" + (run.onlyRelevant ? " and about \u201c" + run.keyword + "\u201d" : "") + "), " + res.cards.length + " ads read");
    if (fresh.length >= run.max) break;
    still = added || res.height > lastHeight ? 0 : still + 1;
    lastHeight = res.height;
    if (still >= 3) break;                        // the end of the results
  }
  var skipped = 0, offTopic = 0;
  run.queue = order.map(function (k) { return byKey[k]; }).filter(function (a) {
    var p = a.pageUrl && "page:" + a.pageUrl.toLowerCase();
    if (run.skipSeen && p && seen[p]) { skipped++; return false; }
    if (run.onlyRelevant && !a.relevant) { offTopic++; return false; }
    return true;
  }).slice(0, run.max);
  run.status = "visiting";
  run.done = 0;
  await log(run.queue.length + " advertisers to look up" + (skipped ? ", " + skipped + " found in earlier runs skipped" : "") +
    (offTopic ? ", " + offTopic + " whose ads aren't about \u201c" + run.keyword + "\u201d left out" : ""));
}

async function visitAll() {
  for (var i = 0; i < run.queue.length; i++) {
    var item = run.queue[i];
    if (item.status !== "pending") continue;
    if (stopAsked) { run.status = "stopped"; await log("Stopped. Press Resume to carry on."); return; }
    run.current = item.page;
    var r;
    try {
      r = await lookUp(item);
    } catch (e) {
      item.status = "error"; item.error = String(e && e.message || e);
      await log(item.page + ": " + item.error);
      continue;
    }
    if (r.blocked) {
      run.status = "paused";
      await log(r.blocked + ". Deal with it in the Google Maps tab, then press Resume.");
      return;
    }
    // the same business again (this run, or an earlier one when "skip" is on)?
    var seen = (await load("seen")) || {}, results = (await load("results")) || [];
    var keys = businessKeys(r);
    var hit = keys.map(function (k) { return seen[k]; }).filter(function (s) { return s && (run.skipSeen || s.run === run.id); })[0];
    if (hit) r.duplicate_of = hit.name + (hit.run === run.id ? " (this run)" : " (an earlier run)");
    keys.forEach(function (k) { if (!seen[k]) seen[k] = { name: r.business, run: run.id, at: Date.now() }; });
    results.push(r);
    await store({ results: results, seen: seen });
    item.status = r.duplicate_of ? "duplicate" : "done";
    run.done = run.queue.filter(function (x) { return x.status !== "pending"; }).length;
    await log(item.page + ": " + (r.duplicate_of ? "duplicate of " + r.duplicate_of : [r.email || "no email", r.phone || "no phone", r.maps_status].join(" · ")));
    if (i < run.queue.length - 1) await sleep((run.delay + Math.random() * run.delay) * 1000);   // a person's pace
  }
  run.status = "done";
  run.current = "";
  var all = (await load("results")) || [];
  var mine = all.filter(function (x) { return x.found_at >= new Date(run.started_at).toISOString() && !x.duplicate_of; });
  await log("Done: " + mine.length + " businesses, " + mine.filter(function (x) { return x.email; }).length + " with an email. Open Results to export.");
}

async function loop() {
  if (running) return;
  running = true; stopAsked = false;
  keepAlive = setInterval(function () { chrome.runtime.getPlatformInfo(function () {}); }, 20000);   // keep the worker awake
  try {
    if (run.status === "collecting") await collect();
    if (run.status === "visiting" && !stopAsked) await visitAll();
    else if (stopAsked) { run.status = run.queue && run.queue.length ? "stopped" : "idle"; await log("Stopped."); }
  } catch (e) {
    run.status = "error";
    await log(String(e && e.message || e));
  } finally {
    running = false;
    clearInterval(keepAlive);
    await save();
  }
}

chrome.runtime.onMessage.addListener(function (msg, sender, reply) {
  (async function () {
    if (msg.type === "start") {
      if (running) return reply({ ok: false, error: "A run is already going" });
      var o = Object.assign({}, DEFAULTS, msg.options || {});
      o.max = Math.max(1, Math.min(500, parseInt(o.max, 10) || 30));
      o.delay = Math.max(1, Math.min(30, parseFloat(o.delay) || 3));
      run = Object.assign(o, { id: "r" + Date.now(), status: "collecting", started_at: Date.now(), queue: [], done: 0, log: [], message: "" });
      await save();
      loop();
      reply({ ok: true });
    } else if (msg.type === "resume") {
      run = run || (await load("run"));
      if (!run || running) return reply({ ok: false });
      if (run.status !== "collecting") run.status = "visiting";
      await save();
      loop();
      reply({ ok: true });
    } else if (msg.type === "stop") {
      stopAsked = true;
      reply({ ok: true });
    } else if (msg.type === "status") {
      reply({ running: running });
    }
  })();
  return true;
});
