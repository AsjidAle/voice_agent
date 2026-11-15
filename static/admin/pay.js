// Paddle's payment page (/pay?_ptxn=…): Paddle.js reads _ptxn and opens the checkout by itself.
(function () {
  var d = document.body.dataset, msg = document.getElementById("msg");
  if (!window.Paddle) { msg.textContent = "Couldn't load the secure checkout. Check your connection or ad blocker, then reload."; return; }
  if (d.env === "sandbox") Paddle.Environment.set("sandbox");
  var paid = false;
  Paddle.Initialize({
    token: d.token,
    checkout: { settings: { displayMode: "overlay", theme: "light", locale: "en", successUrl: location.origin + d.done } },
    eventCallback: function (e) {
      if (e.name === "checkout.completed") { paid = true; msg.textContent = "Payment received. Taking you back…"; }
      if (e.name === "checkout.closed" && !paid) location.href = d.back;
    }
  });
})();
