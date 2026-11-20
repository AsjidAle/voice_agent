// Our checkout page (/checkout/<txn>): our order summary, with Paddle's card form inline on the right.
// Paddle.js runs only here, never inside the dashboard. Totals come from Paddle's own checkout events.
(function () {
  var d = document.body.dataset, msg = document.getElementById("msg");
  function $(id) { return document.getElementById(id); }
  if (!window.Paddle) { msg.textContent = "Couldn't load the secure payment form. Check your connection or ad blocker, then reload."; return; }
  if (d.env === "sandbox") Paddle.Environment.set("sandbox");

  var paid = false, prefilled = !!d.customer, cur = null;
  function money(v) {
    var n = Number(v) || 0;
    try { return new Intl.NumberFormat(undefined, { style: "currency", currency: cur || "USD", minimumFractionDigits: n % 1 ? 2 : 0 }).format(n); }
    catch (e) { return n.toFixed(2); }
  }
  function show(data) {
    if (!data || !data.totals) return;
    cur = data.currency_code || cur;
    var t = data.totals, r = data.recurring_totals || {}, item = (data.items || [])[0] || {};
    var cyc = (item.billing_cycle && item.billing_cycle.interval) || d.interval || "month";
    $("totals").hidden = false;
    $("t-sub").textContent = money(t.subtotal);
    $("t-tax").textContent = money(t.tax);
    $("t-total").textContent = money(t.total);
    var disc = Number(t.discount) || 0;
    $("r-disc").hidden = !disc;
    if (disc) {
      $("t-disc").textContent = "−" + money(disc);
      $("t-disc-l").textContent = (data.discount && (data.discount.description || data.discount.code)) || "Discount";
    }
    var head = $("headline");
    if (head && !head.textContent.trim() && r.total != null) head.innerHTML = "<b>" + money(r.total) + "</b> <span>/ " + cyc + "</span>";
    var name = $("plan-name");
    if (name && item.product && item.product.name) name.textContent = item.product.name;
    var then = r.total != null && Number(r.total) !== Number(t.total);
    $("then").textContent = Number(t.total) === 0 && r.total != null
      ? "Nothing to pay today. Then " + money(r.total) + " / " + cyc + " when your trial ends."
      : then ? "Then " + money(r.total) + " / " + cyc + "." : "Renews at " + money(t.total) + " / " + cyc + ".";
  }
  function open() {
    var o = {
      transactionId: d.txn,
      settings: { displayMode: "inline", frameTarget: "checkout-frame", frameInitialHeight: 450, variant: "one-page",
                  frameStyle: "width: 100%; min-width: 312px; background-color: transparent; border: none;",
                  theme: "light", locale: "en", showAddDiscounts: false }
    };
    if (prefilled) o.customer = d.address ? { id: d.customer, address: { id: d.address } } : { id: d.customer };
    Paddle.Checkout.open(o);
  }
  Paddle.Initialize({
    token: d.token,
    eventCallback: function (e) {
      var data = e.data;
      if (e.name && e.name.indexOf("checkout.") === 0) msg.hidden = true;   // Paddle's frame is showing something
      if (e.name === "checkout.loaded") show(data);
      else if (e.name === "checkout.updated") show(data);
      else if (e.name === "checkout.completed") {
        paid = true;
        document.querySelector(".summary").hidden = true; document.querySelector(".pay").hidden = true; $("done").hidden = false;
        setTimeout(function () { location.href = d.done; }, 2200);
      } else if (e.name === "checkout.error" && prefilled && !paid) {
        prefilled = false; Paddle.Checkout.close(); open();   // Paddle didn't take our saved details: let it ask
      }
    }
  });
  open();
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !paid) location.href = d.back; });
})();
