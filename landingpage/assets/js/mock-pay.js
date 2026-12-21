/* Mock payment page — only works when MOCK_MODE=1 on the server. */
(function () {
  "use strict";

  var common = window.CheckoutCommon;
  var params = new URLSearchParams(window.location.search);
  var orderId = params.get("order_id");
  var provider = params.get("provider") || "stripe";
  var orderEl = document.getElementById("mock-order");
  var providerEl = document.getElementById("mock-provider");
  var errorEl = document.getElementById("mock-error");
  var button = document.getElementById("mock-pay");

  if (orderEl) orderEl.textContent = orderId || "—";
  if (providerEl) providerEl.textContent = provider === "paypal" ? "PayPal (Test)" : "Stripe (Test)";

  if (button) {
    button.addEventListener("click", async function () {
      if (!orderId) {
        errorEl.textContent = "Keine Bestellung gefunden.";
        errorEl.hidden = false;
        return;
      }
      button.disabled = true;
      try {
        var result = await common.api("/api/mock/pay", {
          method: "POST",
          body: JSON.stringify({ order_id: orderId }),
        });
        window.location.href = result.redirect;
      } catch (error) {
        errorEl.textContent = error.message;
        errorEl.hidden = false;
        button.disabled = false;
      }
    });
  }
})();
