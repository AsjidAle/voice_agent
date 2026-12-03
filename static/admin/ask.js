/* The confirm / prompt dialog shared by the owner dashboard and the platform admin (both load /app/app.css,
 * where its styles live under ".ask"). Replaces window.confirm / window.prompt / window.alert.
 *
 *   ask({ title, text, ok, cancel, tone, icon, note, preview })              -> Promise<boolean>
 *        preview: { title, body } shows the thing being acted on (e.g. the question and answer being deleted)
 *   ask({ ..., input: { label, value, placeholder, type, required, validate } }) -> Promise<string|null>
 *   ask({ ..., action: function (value) { return promise } })                -> runs the action with the OK button
 *        spinning; closes when it resolves (the promise resolves to true / the value), stays open and shows the
 *        error inside the dialog when it rejects, so the person can try again or cancel.
 *   ask.alert({ title, text, ok, tone, icon })                               -> Promise<void> (one button)
 *
 * tone: "danger" (red: deleting, removing, disconnecting), "warn" (amber: replaces or resets something),
 * "info" (blue, the default). icon: one of the names in ICONS below; defaults from the tone.
 * Esc, the backdrop and Cancel all cancel. For danger, Cancel gets the focus so Enter never deletes by accident.
 */
(function () {
  "use strict";
  var ICONS = {
    trash: "M4 7h16M10 11v6M14 11v6M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2l1-12M9 7V4h6v3",
    unlink: "M9.5 14.5 14.5 9.5M8 11 5.6 13.4a3.5 3.5 0 0 0 5 5L13 16M16 13l2.4-2.4a3.5 3.5 0 0 0-5-5L11 8M3 3l3 3M18 18l3 3",
    alert: "M12 9v4M12 17h.01M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z",
    question: "M9.1 9a3 3 0 0 1 5.8 1c0 2-3 2.5-3 4.5M12 18h.01M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z",
    info: "M12 16v-4M12 8h.01M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z",
    key: "M15.5 7.5 19 4M21 2l-2 2 3 3-3 3-3-3M10.6 11.4a5 5 0 1 1-7.1 7.1 5 5 0 0 1 7.1-7.1zM10.6 11.4 15.5 6.5",
    userx: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM17 8l5 5M22 8l-5 5",
    users: "M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8",
    refresh: "M21 12a9 9 0 0 1-15.5 6.2L3 16M3 12a9 9 0 0 1 15.5-6.2L21 8M21 3v5h-5M3 21v-5h5",
    link: "M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7",
    mail: "M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM22 6l-10 7L2 6",
    send: "M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z",
    globe: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20",
    shield: "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10zM9 12l2 2 4-4",
    calendarx: "M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM10 14l4 4M14 14l-4 4",
    clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 6v6l4 2",
    mic: "M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3zM19 10v2a7 7 0 0 1-14 0v-2M12 19v3",
    swap: "M16 3l4 4-4 4M20 7H4M8 21l-4-4 4-4M4 17h16",
    chat: "M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z",
    undo: "M3 7v6h6M3 13a9 9 0 1 0 2.6-6.4L3 9",
    check: "M20 6 9 17l-5-5"
  };
  var TONE_ICON = { danger: "trash", warn: "alert", info: "question" };
  var queue = Promise.resolve();

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function svg(name, size) {
    var s = size || 18, span = el("span", "ask-glyph");
    span.setAttribute("aria-hidden", "true");
    span.innerHTML = '<svg width="' + s + '" height="' + s + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
      + 'stroke-linecap="round" stroke-linejoin="round"><path d="' + (ICONS[name] || ICONS.question) + '"/></svg>';
    return span;
  }
  var uid = 0;

  function open(o) {
    o = o || {};
    var tone = o.tone === "danger" || o.tone === "warn" ? o.tone : "info";
    var single = !!o.single, hasInput = !!o.input, id = "ask-" + (++uid);
    var prevFocus = document.activeElement;
    var dlg = el("dialog", "ask ask-" + tone);
    dlg.setAttribute("aria-labelledby", id + "-t");
    if (o.text) dlg.setAttribute("aria-describedby", id + "-d");
    var card = el("div", "ask-card");
    var body = el("div", "ask-body");
    var head = el("div", "ask-head");
    var badge = el("div", "ask-badge");
    badge.appendChild(svg(o.icon || TONE_ICON[tone]));
    var words = el("div", "ask-words");
    var title = el("h2", "ask-title", o.title || "Are you sure?");
    title.id = id + "-t";
    words.appendChild(title);
    if (o.text) { var d = el("p", "ask-text", o.text); d.id = id + "-d"; words.appendChild(d); }
    head.appendChild(badge);
    head.appendChild(words);
    body.appendChild(head);
    if (o.preview && (o.preview.title || o.preview.body)) {
      var pv = el("div", "ask-preview");
      if (o.preview.title) pv.appendChild(el("p", "ask-preview-title", o.preview.title));
      if (o.preview.body) pv.appendChild(el("p", "ask-preview-body", o.preview.body));
      body.appendChild(pv);
    }
    if (o.note) body.appendChild(el("p", "ask-note", o.note));
    card.appendChild(body);

    var field = null, err = el("p", "ask-err");
    err.setAttribute("role", "alert");
    err.hidden = true;
    if (hasInput) {
      var wrap = el("label", "ask-field");
      if (o.input.label) wrap.appendChild(el("span", "ask-label", o.input.label));
      field = el("input", "ask-input");
      field.type = o.input.type || "text";
      field.value = o.input.value || "";
      if (o.input.placeholder) field.placeholder = o.input.placeholder;
      field.autocomplete = "off";
      field.spellcheck = false;
      wrap.appendChild(field);
      body.appendChild(wrap);
      field.addEventListener("input", function () { err.hidden = true; card.classList.remove("ask-bad"); });
    }
    body.appendChild(err);

    var actions = el("div", "ask-actions");
    var cancelBtn = el("button", "ask-btn ask-cancel", o.cancel || "Cancel");
    cancelBtn.type = "button";
    var okBtn = el("button", "ask-btn ask-ok", o.ok || (single ? "OK" : tone === "danger" ? "Delete" : "Continue"));
    okBtn.type = "button";
    var okLabel = el("span", "ask-ok-label", okBtn.textContent);
    okBtn.textContent = "";
    okBtn.appendChild(el("span", "ask-spin"));
    okBtn.appendChild(okLabel);
    if (!single) actions.appendChild(cancelBtn);
    actions.appendChild(okBtn);
    card.appendChild(actions);
    dlg.appendChild(card);
    document.body.appendChild(dlg);

    return new Promise(function (resolve) {
      var done = false, working = false;
      function finish(result) {
        if (done) return;
        done = true;
        dlg.classList.add("ask-out");
        var gone = false;
        function remove() {
          if (gone) return;
          gone = true;
          if (dlg.open) dlg.close();
          dlg.remove();
          if (prevFocus && prevFocus.focus && document.contains(prevFocus)) prevFocus.focus({ preventScroll: true });
        }
        card.addEventListener("animationend", function (e) { if (e.target === card) remove(); });
        setTimeout(remove, 260);   // reduced motion / no animation support
        resolve(result);
      }
      function cancel() { if (!working) finish(hasInput ? null : false); }
      function showError(msg) {
        err.textContent = msg;
        err.hidden = false;
        card.classList.remove("ask-bad");
        void card.offsetWidth;   // restart the shake
        card.classList.add("ask-bad");
      }
      function confirm() {
        if (working) return;
        var value = hasInput ? field.value.trim() : true;
        if (hasInput) {
          if (!value && o.input.required !== false) { showError(o.input.requiredMessage || "Fill this in first"); field.focus(); return; }
          var bad = o.input.validate ? o.input.validate(value) : "";
          if (bad) { showError(bad); field.focus(); return; }
        }
        if (!o.action) return finish(value);
        working = true;
        okBtn.disabled = cancelBtn.disabled = true;
        dlg.classList.add("ask-working");
        err.hidden = true;
        Promise.resolve().then(function () { return o.action(value); }).then(function () {
          working = false;
          finish(value);
        }, function (e) {
          working = false;
          okBtn.disabled = cancelBtn.disabled = false;
          dlg.classList.remove("ask-working");
          showError((e && e.message) || "Something went wrong. Try again.");
          (field || okBtn).focus();
        });
      }
      cancelBtn.addEventListener("click", cancel);
      okBtn.addEventListener("click", confirm);
      dlg.addEventListener("cancel", function (e) { e.preventDefault(); cancel(); });   // Esc
      dlg.addEventListener("mousedown", function (e) { if (e.target === dlg) dlg._down = true; });
      dlg.addEventListener("click", function (e) { if (e.target === dlg && dlg._down) cancel(); dlg._down = false; });   // the backdrop
      if (field) field.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); confirm(); } });
      if (dlg.showModal) dlg.showModal(); else dlg.setAttribute("open", "");
      requestAnimationFrame(function () {
        if (field) { field.focus(); field.select(); }
        else (tone === "danger" && !single ? cancelBtn : okBtn).focus();
      });
    });
  }

  /** One dialog at a time: a second ask() waits for the first to close. */
  function ask(o) {
    var p = queue.then(function () { return open(o); });
    queue = p.catch(function () {});
    return p;
  }
  ask.alert = function (o) {
    return ask(Object.assign({ icon: "info" }, o, { single: true })).then(function () {});
  };
  ask.ICONS = ICONS;
  window.ask = ask;
})();
