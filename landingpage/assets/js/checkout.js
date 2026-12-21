/* Checkout page: ein Button „Zahlungspflichtig bestellen“ führt zum Stripe Checkout.
   Karte, Apple Pay, Google Pay, PayPal u. a. kommen aus den Stripe-Dashboard-Einstellungen.
   The server owns price, order creation and capture. */
(function () {
  "use strict";

  var common = window.CheckoutCommon;
  var form = document.getElementById("checkout-form");
  var agb = document.getElementById("consent-agb");
  var digital = document.getElementById("consent-digital");
  var health = document.getElementById("consent-health");
  var stripeButton = document.getElementById("stripe-button");
  var stripeButtonHtml = stripeButton ? stripeButton.innerHTML : "";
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
      stripeButton.innerHTML = stripeButtonHtml;
      showError(error.message);
      common.track("checkout_error", { provider: "stripe", message: error.message });
    }
  }

  async function mockCheckout() {
    if (!formValid()) {
      showError(CONSENT_ERROR);
      return;
    }
    clearError();
    try {
      var result = await common.api("/api/checkout/stripe", {
        method: "POST",
        body: JSON.stringify(payload()),
      });
      common.track("checkout_start", { provider: "stripe", order_id: result.order_id, mock: true });
      window.location.href =
        "/mock-pay.html?order_id=" + encodeURIComponent(result.order_id) + "&provider=stripe";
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
      document.getElementById("mock-stripe").addEventListener("click", function () {
        mockCheckout();
      });
      return;
    }
    stripeButton.addEventListener("click", startStripe);
  }

  if (form) init();
})();
