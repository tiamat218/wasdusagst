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
  var paypalContainer = document.getElementById("paypal-container");
  var paypalFallback = document.getElementById("paypal-fallback");
  var errorBox = document.getElementById("checkout-error");
  var mockPanel = document.getElementById("mock-panel");
  var config = null;
  var paypalOrderId = null;
  var paypalOrderRef = null;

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

  async function createPayPalOrder() {
    clearError();
    var result = await common.api("/api/checkout/paypal", {
      method: "POST",
      body: JSON.stringify(payload()),
    });
    paypalOrderRef = result.order_id;
    paypalOrderId = result.paypal_order_id;
    common.track("checkout_start", { provider: "paypal", order_id: result.order_id });
    return result.paypal_order_id;
  }

  async function capturePayPalOrder() {
    var result;
    try {
      result = await common.api("/api/checkout/paypal/capture", {
        method: "POST",
        body: JSON.stringify({
          order_id: paypalOrderRef,
          paypal_order_id: paypalOrderId,
        }),
      });
    } catch (error) {
      // Bestellnummer mitgeben, damit ein evtl. abgebuchter Betrag sofort zuzuordnen ist.
      throw new Error(error.message + " (Bestellnummer: " + paypalOrderId + ")");
    }
    window.location.href = result.redirect || "/success.html?order_id=" + paypalOrderRef;
  }

  function paypalUnavailable(message, showMessage) {
    if (paypalBlock) paypalBlock.hidden = true;
    if (paypalFallback) {
      paypalFallback.hidden = !showMessage;
      paypalFallback.textContent = showMessage ? message : "";
    }
  }

  function loadPayPal(clientId) {
    if (!clientId) {
      paypalUnavailable("", false);
      return;
    }
    var script = document.createElement("script");
    script.src =
      "https://www.paypal.com/sdk/js?client-id=" +
      encodeURIComponent(clientId) +
      "&currency=EUR&intent=capture&locale=de_DE&components=buttons&disable-funding=card,credit,paylater";
    script.onload = function () {
      if (!window.paypal) {
        paypalUnavailable("PayPal konnte nicht geladen werden. Zahlung mit Karte funktioniert.", true);
        return;
      }
      window.paypal
        .Buttons({
          fundingSource: window.paypal.FUNDING.PAYPAL,
          style: { shape: "pill", color: "gold", layout: "vertical", label: "paypal", height: 48, tagline: false },
          // Validate before the PayPal window opens, so customers never see an empty popup.
          onClick: function (data, actions) {
            if (!formValid()) {
              showError(CONSENT_ERROR);
              return actions.reject();
            }
            clearError();
            return actions.resolve();
          },
          createOrder: function () {
            return createPayPalOrder();
          },
          onApprove: function () {
            return capturePayPalOrder();
          },
          onCancel: function () {
            common.track("checkout_cancel", { provider: "paypal" });
          },
          onError: function (error) {
            showError("PayPal-Zahlung fehlgeschlagen: " + (error && error.message ? error.message : "Unbekannter Fehler."));
            common.track("checkout_error", { provider: "paypal" });
          },
        })
        .render("#paypal-container");
    };
    script.onerror = function () {
      paypalUnavailable("PayPal konnte nicht geladen werden. Zahlung mit Karte funktioniert.", true);
    };
    document.head.appendChild(script);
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
      var stripeMethods = document.getElementById("stripe-methods");
      if (stripeMethods) stripeMethods.hidden = true;
      if (paypalBlock) paypalBlock.hidden = true;
      if (paypalFallback) paypalFallback.hidden = true;
      document.getElementById("mock-stripe").addEventListener("click", function () {
        mockCheckout("stripe");
      });
      document.getElementById("mock-paypal").addEventListener("click", function () {
        mockCheckout("paypal");
      });
      return;
    }
    stripeButton.addEventListener("click", startStripe);
    loadPayPal(config.paypal_client_id);
  }

  if (form) init();
})();
