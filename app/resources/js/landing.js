(function () {
  function bindDemo() {
    document.querySelectorAll("[data-open-demo]").forEach(function (b) {
      b.addEventListener("click", function (e) {
        if (window.VoiceAgent && window.VoiceAgent.open) { e.preventDefault(); window.VoiceAgent.open(); }
      });
    });
  }
  // "How it works": pinned while you scroll; the step and the screen follow the scroll position, both ways.
  // The rail eases towards the scroll position, a step only changes once you're clearly past its boundary and
  // never twice within DWELL ms, and each screen's bars and counters fill as you scroll through its step.
  function scrollStory() {
    var sec = document.querySelector(".how-scroll");
    if (!sec || !window.matchMedia) return;
    var track = sec.querySelector(".how-track"), fill = sec.querySelector(".steps2 .fill");
    var steps = sec.querySelectorAll(".steps2 li"), panels = sec.querySelectorAll(".stage .panel");
    var mq = window.matchMedia("(min-width: 1101px) and (min-height: 720px)");
    var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var N = steps.length, DWELL = 520, MARGIN = 0.06;
    var cur = 0, shownAt = 0, target = 0, eased = 0, raf = 0, pending = null;
    function show(i, now) {            // left-hand steps: discrete, with hysteresis
      if (i === cur) return;
      cur = i; shownAt = now;
      steps.forEach(function (li, k) { li.classList.toggle("on", k === i); li.classList.toggle("done", k < i); });
      stack(i);
    }
    function stack(i) {                // right-hand screens: compositor-only CSS transitions between states
      panels.forEach(function (p, k) {
        p.setAttribute("data-d", String(Math.max(-2, Math.min(2, k - i))));   // 0 front, 1-2 behind, <0 lifted away
        p.classList.toggle("on", k === i);
      });
    }
    function local(i, raw) {        // progress through step i, 0..1, eased
      var t = Math.min(1, Math.max(0, raw - i));
      return 1 - Math.pow(1 - t, 2);
    }
    function paint(raw) {
      panels.forEach(function (p, k) {
        var lp = local(k, raw), v = lp.toFixed(3);
        if (p._lp !== v) { p._lp = v; p.style.setProperty("--lp", v); }
        var ready = lp > 0.62;
        if (p._ready !== ready) { p._ready = ready; p.classList.toggle("ready", ready); }
        (p._counters || (p._counters = Array.prototype.slice.call(p.querySelectorAll("[data-count]")))).forEach(function (el) {
          var t = String(Math.round(+el.getAttribute("data-count") * Math.min(1, lp * 1.6)));
          if (el.textContent !== t) el.textContent = t;
        });
      });
    }
    function frame(now) {
      raf = 0;
      if (!sec.classList.contains("js")) return;
      eased += (target - eased) * (reduce ? 1 : 0.16);
      if (Math.abs(target - eased) < 0.0005) eased = target;
      fill.style.height = (eased * 100).toFixed(2) + "%";
      var raw = target * N, want = Math.min(N - 1, Math.floor(raw));
      // hysteresis: only move on once clearly past the boundary
      if (want > cur && raw < cur + 1 + MARGIN) want = cur;
      if (want < cur && raw > cur - MARGIN) want = cur;
      if (want !== cur) {
        if (now - shownAt >= DWELL) show(want > cur ? cur + 1 : cur - 1, now);   // one step at a time
        else if (!pending) pending = setTimeout(function () { pending = null; kick(); }, DWELL - (now - shownAt) + 10);
      }
      paint(eased * N);
      if (eased !== target || want !== cur) kick();
    }
    function kick() { if (!raf) raf = requestAnimationFrame(frame); }
    function measure() {
      var r = track.getBoundingClientRect(), total = r.height - window.innerHeight;
      target = Math.min(1, Math.max(0, -r.top / (total || 1)));
      kick();
    }
    /* below laptop size (or on short screens): the steps are tabs over one screen at a time, which plays the same
       way and moves on by itself every few seconds while it's on screen; a tap picks a step */
    var TAB_MS = 5250, PLAY_MS = 2400, tabI = 0, tabTimer = 0, tabRaf = 0, tabFrom = 0, seen = false, inView = false;
    function tabShow(i) {
      tabI = i;
      steps.forEach(function (li, k) {
        li.classList.toggle("on", k === i); li.classList.toggle("done", k < i); li.classList.remove("run");
        li.setAttribute("aria-selected", String(k === i));
      });
      void sec.offsetWidth;                                   // restart the progress line on the active tab
      if (!reduce && inView) steps[i].classList.add("run");
      stack(i);
      panels.forEach(function (p) { p._lp = p._ready = undefined; });
      fitStage();
      tabFrom = performance.now();
      cancelAnimationFrame(tabRaf);
      (function tick(now) {
        var t = reduce ? 1 : Math.min(1, (now - tabFrom) / PLAY_MS);
        paint(i + t);
        if (t < 1 && sec.classList.contains("tabs")) tabRaf = requestAnimationFrame(tick);
      })(tabFrom);
      clearTimeout(tabTimer);
      if (!reduce) tabTimer = setTimeout(function () { if (sec.classList.contains("tabs") && inView) tabShow((tabI + 1) % N); }, TAB_MS);
    }
    var stage = sec.querySelector(".stage"), phone = window.matchMedia("(max-width: 620px)");
    function fitStage() {                // phones: the stage is as tall as the card on show, not the tallest card
      if (!stage) return;
      if (sec.classList.contains("tabs") && phone.matches) stage.style.height = panels[tabI].offsetHeight + "px";
      else stage.style.removeProperty("height");
    }
    window.addEventListener("resize", fitStage);
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) {
        inView = es[0].isIntersecting;
        if (!sec.classList.contains("tabs")) return;
        if (inView) tabShow(seen ? tabI : 0);                // start (or carry on) when it comes into view
        else { clearTimeout(tabTimer); steps.forEach(function (li) { li.classList.remove("run"); }); }
        seen = seen || inView;
      }, { threshold: 0.3 }).observe(sec.querySelector(".stage") || sec);
    } else inView = true;
    sec.style.setProperty("--tab-ms", TAB_MS + "ms");
    function apply() {
      sec.classList.toggle("js", mq.matches);
      sec.classList.toggle("tabs", !mq.matches);
      steps.forEach(function (li) {
        if (mq.matches) { li.removeAttribute("role"); li.removeAttribute("tabindex"); li.removeAttribute("aria-selected"); }
        else { li.setAttribute("role", "tab"); li.setAttribute("tabindex", "0"); }
      });
      if (!mq.matches) {
        panels.forEach(function (p) { p.classList.remove("on"); p.style.removeProperty("--lp"); });
        tabShow(tabI);
        return;
      }
      clearTimeout(tabTimer); cancelAnimationFrame(tabRaf); fitStage();
      steps.forEach(function (li) { li.classList.remove("run"); });
      stack(cur); measure(); eased = target; kick();
    }
    steps.forEach(function (li, k) {
      li.addEventListener("keydown", function (e) {
        if (sec.classList.contains("tabs") && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); tabShow(k); }
      });
      li.addEventListener("click", function () {
        if (sec.classList.contains("tabs")) { tabShow(k); return; }
        if (!sec.classList.contains("js")) return;
        var top = track.getBoundingClientRect().top + window.scrollY, total = track.offsetHeight - window.innerHeight;
        window.scrollTo({ top: top + total * (k + 0.55) / N, behavior: reduce ? "auto" : "smooth" });
      });
    });
    window.addEventListener("scroll", measure, { passive: true });
    window.addEventListener("resize", measure);
    if (mq.addEventListener) mq.addEventListener("change", apply); else mq.addListener(apply);
    apply();
  }
  // FAQ: one answer open at a time, opening and closing smoothly
  function faq() {
    var items = Array.prototype.slice.call(document.querySelectorAll(".faq details"));
    if (!items.length) return;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    items.forEach(function (d) { d.removeAttribute("name"); });   // JS handles exclusivity, so the animation isn't cut short
    function anim(el, from, to, ms, done) {
      if (reduce || !el.animate) { done && done(); return; }
      var a = el.animate([{ height: from + "px", opacity: from ? 1 : 0 }, { height: to + "px", opacity: to ? 1 : 0 }],
                         { duration: ms, easing: "cubic-bezier(.2,.8,.2,1)" });
      a.onfinish = function () { done && done(); };
    }
    function close(d) {
      var b = d.querySelector(".ans");
      if (d._busy) return; d._busy = true;
      anim(b, b.scrollHeight, 0, 280, function () { d.open = false; d._busy = false; });
      if (reduce || !b.animate) { d.open = false; d._busy = false; }
    }
    function open(d) {
      var b = d.querySelector(".ans");
      d.open = true;
      anim(b, 0, b.scrollHeight, 360);
    }
    items.forEach(function (d) {
      d.querySelector("summary").addEventListener("click", function (e) {
        e.preventDefault();
        if (d.open) { close(d); return; }
        items.forEach(function (o) { if (o !== d && o.open) close(o); });
        open(d);
      });
    });
  }
  // "Handles the calls you actually get": tabs play each conversation; auto-advances while on screen, pauses on hover
  function calls() {
    var box = document.querySelector(".calls"), sec = document.getElementById("cases");
    if (!box || !sec) return;
    var tabs = Array.prototype.slice.call(box.querySelectorAll(".ct")), panels = Array.prototype.slice.call(box.querySelectorAll(".cp"));
    var N = tabs.length, mm = function (q) { return window.matchMedia ? window.matchMedia(q) : { matches: false }; };
    var reduce = mm("(prefers-reduced-motion: reduce)").matches, wide = mm("(min-width: 1001px) and (min-height: 700px)");
    var cur = 0, visible = false, hovering = false, timer = null, DUR = 6500, scrolly = false, ticking = false;
    box.classList.add("js");
    // per panel: every timed element with its moment (seconds), and when the scene is complete
    var scenes = panels.map(function (p) {
      var els = Array.prototype.slice.call(p.querySelectorAll(".cm, .bts li, .bts-out")).map(function (el) {
        return { el: el, d: parseFloat(el.style.getPropertyValue("--d")) || 0, typing: el.classList.contains("typing") };
      });
      return { els: els, end: Math.max.apply(null, els.map(function (x) { return x.d; })) + 0.4 };
    });
    function showPanel(i) {
      if (i === cur && panels[i].classList.contains("on")) return;
      cur = i;
      tabs.forEach(function (t, k) { t.setAttribute("aria-selected", String(k === cur)); t.tabIndex = k === cur ? 0 : -1; });
      panels.forEach(function (p, k) { var on = k === cur; p.hidden = !on; p.classList.remove("on"); if (on) { void p.offsetWidth; p.classList.add("on"); } });
    }
    // ----- time-driven (phones, short screens): auto-play, pause on hover -----
    function select(i, focus) {
      showPanel((i + N) % N);
      DUR = Math.round((+tabs[cur].getAttribute("data-dur") || 6.5) * 1000);
      box.style.setProperty("--dur", DUR + "ms");
      box.classList.remove("playing"); void box.offsetWidth;
      if (focus) tabs[cur].focus();
      schedule();
    }
    function schedule() {
      clearTimeout(timer);
      var run = !scrolly && visible && !hovering && !reduce;
      box.classList.toggle("playing", run); box.classList.toggle("paused", !run);
      if (run) timer = setTimeout(function () { select(cur + 1); }, DUR);
    }
    // ----- scroll-driven (large screens): pinned; scrolling plays each conversation, scrolling back rewinds -----
    function pinTop() { return Math.min(70, window.innerHeight - sec.querySelector(".wrap").offsetHeight - 12); }
    function progress() {
      var spacer = sec.offsetHeight - sec.querySelector(".wrap").offsetHeight - parseFloat(getComputedStyle(sec).paddingTop)
        - parseFloat(getComputedStyle(sec).paddingBottom);
      var start = sec.getBoundingClientRect().top + parseFloat(getComputedStyle(sec).paddingTop);
      return Math.min(1, Math.max(0, (pinTop() - start) / (spacer || 1)));
    }
    function paint() {
      ticking = false;
      if (!scrolly) return;
      var g = progress() * N, i = Math.min(N - 1, Math.floor(g)), local = Math.min(1, (g - i) / 0.911);   // the conversation plays over the same scroll as before; the idle end of each call is 10% shorter
      showPanel(i);
      var sc = scenes[i], now = local * sc.end;
      sc.els.forEach(function (x) {
        var on = x.typing ? (now >= x.d && now < x.d + 0.8) : now >= x.d;
        if (x.el.classList.contains("shown") !== on) x.el.classList.toggle("shown", on);
      });
      tabs.forEach(function (t, k) { t.style.setProperty("--p", (k < i ? 100 : k > i ? 0 : Math.round(local * 100)) + "%"); });
    }
    function onScroll() { if (scrolly && !ticking) { ticking = true; requestAnimationFrame(paint); } }
    function mode() {
      scrolly = wide.matches;
      sec.classList.toggle("pin", scrolly); box.classList.toggle("scrolly", scrolly);
      sec.style.setProperty("--segs", N);
      if (scrolly) { sec.style.setProperty("--pin-top", pinTop() + "px"); clearTimeout(timer); box.classList.remove("playing"); paint(); }
      else { scenes.forEach(function (sc) { sc.els.forEach(function (x) { x.el.classList.remove("shown"); }); }); select(cur); }
    }
    tabs.forEach(function (t, k) {
      t.addEventListener("click", function () {
        if (!scrolly) return select(k);
        var spacer = sec.offsetHeight - sec.querySelector(".wrap").offsetHeight - parseFloat(getComputedStyle(sec).paddingTop) - parseFloat(getComputedStyle(sec).paddingBottom);
        var start = sec.getBoundingClientRect().top + window.scrollY + parseFloat(getComputedStyle(sec).paddingTop) - pinTop();
        window.scrollTo({ top: start + spacer * (k + 0.7) / N, behavior: reduce ? "auto" : "smooth" });
      });
      t.addEventListener("keydown", function (e) {
        var d = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
        if (d) { e.preventDefault(); tabs[(cur + d + N) % N].click(); tabs[(cur + d + N) % N].focus(); }
      });
    });
    // only a real mouse resting on it pauses the calls; a tap (phones, tablets, device emulation) fires a mouse
    // "enter" with no "leave", which used to pause them for good
    box.addEventListener("pointerenter", function (e) { if (e.pointerType === "mouse") { hovering = true; schedule(); } });
    box.addEventListener("pointerleave", function (e) { if (e.pointerType === "mouse" && hovering) { hovering = false; schedule(); } });
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", mode);
    if (wide.addEventListener) wide.addEventListener("change", mode);
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) { visible = es[0].isIntersecting; if (!scrolly) { if (visible) select(cur); else schedule(); } }, { threshold: 0.35 }).observe(box);
    } else visible = true;
    mode();
  }
  // the statement's words brighten one by one as it scrolls through the screen (and dim again going back up)
  function statement() {
    var el = document.querySelector(".stmt");
    if (!el) return;
    var words = Array.prototype.slice.call(el.querySelectorAll(".w")), n = words.length, ticking = false;
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    function paint() {
      ticking = false;
      var r = el.getBoundingClientRect(), vh = window.innerHeight;
      var p = Math.min(1, Math.max(0, (vh * 0.88 - r.top) / (vh * 0.55)));   // 0 as it enters, 1 by mid-screen
      words.forEach(function (w, i) {
        var o = 0.16 + 0.84 * Math.min(1, Math.max(0, p * (n + 2) - i));
        w.style.setProperty("--o", o.toFixed(3));
      });
    }
    function onScroll() { if (!ticking) { ticking = true; requestAnimationFrame(paint); } }
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    paint();
  }
  // review options: fade the pieces in once they come into view
  function reveal() {
    var els = document.querySelectorAll("[data-reveal]");
    if (!("IntersectionObserver" in window)) { els.forEach(function (el) { el.classList.add("in"); }); return; }
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } });
    }, { threshold: 0.3 });
    els.forEach(function (el) { io.observe(el); });
  }
  // diagram: draw a line from each card to the centre, wherever the cards sit
  function hubLines() {
    var hub = document.querySelector(".hub.scatter");
    if (!hub) return;
    var svg = hub.querySelector(".hub-lines"), core = hub.querySelector(".core");
    function draw() {
      var h = hub.getBoundingClientRect();
      if (!h.width) return;
      svg.setAttribute("viewBox", "0 0 " + h.width + " " + h.height);
      var c = core.getBoundingClientRect(), cx = c.left + c.width / 2 - h.left, cy = c.top + c.height / 2 - h.top, d = "";
      hub.querySelectorAll(".node").forEach(function (n) {
        var r = n.getBoundingClientRect();
        if (!r.width || getComputedStyle(n).display === "none") return;
        d += '<path d="M' + (r.left + r.width / 2 - h.left).toFixed(1) + " " + (r.top + r.height / 2 - h.top).toFixed(1) + " L" + cx.toFixed(1) + " " + cy.toFixed(1) + '"/>';
      });
      svg.innerHTML = d;
    }
    draw();
    window.addEventListener("resize", draw);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(draw);
  }
  // phone menu: close it after a tap on one of its links, on Escape, or on a tap outside
  function menu() {
    var m = document.querySelector(".mmenu");
    if (!m) return;
    var sum = m.querySelector("summary");
    function sync() { sum.setAttribute("aria-expanded", String(m.open)); }
    m.addEventListener("toggle", sync); sync();
    m.querySelectorAll(".mm-panel a").forEach(function (a) { a.addEventListener("click", function () { m.open = false; }); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && m.open) { m.open = false; sum.focus(); } });
    document.addEventListener("click", function (e) { if (m.open && !m.contains(e.target)) m.open = false; });
  }
  // sync auth: if visitor is logged in, show "Dashboard" instead of "Sign in"
  function syncAuth() {
    try {
      var t = sessionStorage.getItem("va_imp_token") || localStorage.getItem("va_admin_token");
      var loggedIn = !!(t && (t.indexOf("us_") === 0 || t.indexOf("sk_") === 0));
      document.querySelectorAll("a[href='/login'], a[data-auth-login]").forEach(function (a) {
        a.setAttribute("data-auth-login", "1");
        a.textContent = loggedIn ? "Dashboard" : "Sign in";
        a.href = loggedIn ? "/dashboard" : "/login";
        if (loggedIn) {
          a.classList.remove("ghost");
          a.classList.add("primary");
        } else {
          a.classList.remove("primary");
          a.classList.add("ghost");
        }
      });
      document.querySelectorAll(".nav-cta a[href*='/signup'], .mm-cta a[href*='/signup'], .cta a[href*='/signup']").forEach(function (a) {
        a.style.display = loggedIn ? "none" : "";
      });
    } catch (e) {}
  }
  /* "Works on the website you already have": still when every platform fits on one line; when it would
     wrap, one line that runs right to left like a news ticker (two copies, so the loop is seamless). */
  function ticker() {
    var ul = document.querySelector(".logos ul"), sec = document.querySelector(".logos"), lead = sec && sec.querySelector("p");
    if (!ul) return;
    var items = ul.innerHTML, still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    // when it runs, the line starts with "Works on the website you already have" instead of a row of its own
    var head = lead ? '<li class="tk-lead">' + lead.innerHTML + "</li>" : "";
    function fits() {
      sec.classList.remove("tk-on");
      ul.className = ""; ul.innerHTML = items; ul.style.removeProperty("--tk-dur");
      ul.classList.add("tk-measure");
      var over = ul.scrollWidth > ul.clientWidth + 2;
      ul.classList.remove("tk-measure");
      return !over;
    }
    function apply() {
      if (fits()) return;
      sec.classList.add("tk-on");
      if (still) { ul.classList.add("tk", "tk-still"); ul.innerHTML = head + items; return; }    // no motion wanted: one line you can swipe
      ul.classList.add("tk");
      ul.innerHTML = '<div class="tk-track"><div class="tk-g">' + head + items + '</div><div class="tk-g" aria-hidden="true">' + head + items + "</div></div>";
      var g = ul.querySelector(".tk-g");
      ul.style.setProperty("--tk-dur", Math.max(12, Math.round(g.scrollWidth / 45)) + "s");   // about 45px a second
    }
    var t, w = window.innerWidth;
    window.addEventListener("resize", function () {
      if (window.innerWidth === w) return;                    // phones fire resize on scroll (address bar)
      w = window.innerWidth; clearTimeout(t); t = setTimeout(apply, 150);
    });
    apply();
  }
  function init() { syncAuth(); menu(); bindDemo(); scrollStory(); faq(); calls(); statement(); reveal(); hubLines(); ticker(); }
  window.addEventListener("storage", function (e) { if (e.key === "va_admin_token") syncAuth(); });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
