/* Checkout page: Stripe Checkout (Karte, Apple Pay, Google Pay) + PayPal Orders.
   The server owns price, order creation and capture. Customers never type
   an e-mail address here: Stripe asks for it on its own page and PayPal
   supplies it with the payment. */
(function () {
  "use strict";

  var common = window.CheckoutCommon;
  var form = document.getElementById("checkout-form");
  var agb = document.getElementById("consent-agb");
  var digital = document.getElementById("consent-digital");
  var health = document.getElementById("consent-health");
  var stripeButton = document.getElementById("stripe-button");
  var paypalBlock = document.getElementById("paypal-block");
  var paypalButton = document.getElementById("paypal-button");
  var paypalButtonHtml = paypalButton ? paypalButton.innerHTML : "";
  var errorBox = document.getElementById("checkout-error");
  var mockPanel = document.getElementById("mock-panel");
  var config = null;

  var CONSENT_ERROR = "Bitte setze alle drei Haken, bevor du zahlst.";

  function formValid() {
    return agb.checked && digital.checked && health.checked;
  }

  function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
    errorBox.scrollIntoView({ block: "center", behavior: "smooth" });
  }

  function clearError() {
    errorBox.hidden = true;
    errorBox.textContent = "";
  }

  function payload() {
    return {
      consents: { agb: agb.checked, digital: digital.checked, health: health.checked },
    };
  }

  async function startStripe() {
    if (!formValid()) {
      showError(CONSENT_ERROR);
      return;
    }
    clearError();
    stripeButton.disabled = true;
    stripeButton.textContent = "Weiterleitung zu Stripe …";
    try {
      var result = await common.api("/api/checkout/stripe", {
        method: "POST",
        body: JSON.stringify(payload()),
      });
      common.track("checkout_start", { provider: "stripe", order_id: result.order_id });
      window.location.href = result.checkout_url;
    } catch (error) {
      stripeButton.disabled = false;
      stripeButton.textContent = stripeButton.dataset.label || "Zahlungspflichtig bestellen";
      showError(error.message);
      common.track("checkout_error", { provider: "stripe", message: error.message });
    }
  }

  async function startPayPal() {
    if (!formValid()) {
      showError(CONSENT_ERROR);
      return;
    }
    clearError();
    paypalButton.disabled = true;
    paypalButton.textContent = "Weiterleitung zu PayPal …";
    try {
      var result = await common.api("/api/checkout/paypal", {
        method: "POST",
        body: JSON.stringify(payload()),
      });
      common.track("checkout_start", { provider: "paypal", order_id: result.order_id });
      if (!result.approve_url) {
        throw new Error("PayPal konnte nicht gestartet werden. Bitte versuche es erneut oder zahle mit Karte.");
      }
      window.location.href = result.approve_url;
    } catch (error) {
      paypalButton.disabled = false;
      paypalButton.innerHTML = paypalButtonHtml;
      showError(error.message);
      common.track("checkout_error", { provider: "paypal", message: error.message });
    }
  }

  async function mockCheckout(provider) {
    if (!formValid()) {
      showError(CONSENT_ERROR);
      return;
    }
    clearError();
    try {
      var endpoint = provider === "stripe" ? "/api/checkout/stripe" : "/api/checkout/paypal";
      var result = await common.api(endpoint, {
        method: "POST",
        body: JSON.stringify(payload()),
      });
      common.track("checkout_start", { provider: provider, order_id: result.order_id, mock: true });
      var providerParam = provider === "stripe" ? "stripe" : "paypal";
      window.location.href =
        "/mock-pay.html?order_id=" + encodeURIComponent(result.order_id) + "&provider=" + providerParam;
    } catch (error) {
      showError(error.message);
    }
  }

  async function init() {
    if (new URLSearchParams(window.location.search).has("canceled")) {
      showError("Die Zahlung wurde abgebrochen. Du kannst es erneut versuchen.");
    }
    [agb, digital, health].forEach(function (input) {
      input.addEventListener("change", clearError);
    });
    try {
      config = await common.api("/api/config");
      var emailNote = document.getElementById("checkout-email-note");
      if (emailNote) emailNote.hidden = !config.email;
      common.track("checkout_view", { price: config.price });
    } catch (error) {
      common.track("checkout_view", { price: "unavailable" });
      showError("Der Checkout ist gerade nicht erreichbar. Bitte später erneut versuchen.");
      return;
    }
    if (config.mock_mode) {
      mockPanel.hidden = false;
      stripeButton.hidden = true;
      if (paypalBlock) paypalBlock.hidden = true;
      document.getElementById("mock-stripe").addEventListener("click", function () {
        mockCheckout("stripe");
      });
      document.getElementById("mock-paypal").addEventListener("click", function () {
        mockCheckout("paypal");
      });
      return;
    }
    stripeButton.addEventListener("click", startStripe);
    if (config.paypal_client_id && paypalButton) {
      paypalButton.addEventListener("click", startPayPal);
    } else if (paypalBlock) {
      paypalBlock.hidden = true;
    }
  }

  if (form) init();
})();
