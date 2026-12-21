/* Success page: verify the order server-side and reveal download links. */
(function () {
  "use strict";

  var common = window.CheckoutCommon;
  var params = new URLSearchParams(window.location.search);
  var orderId = params.get("order_id");
  var sessionId = params.get("session_id");
  var paypalReturn = params.get("pp") === "1" ? params.get("token") : null;
  var title = document.getElementById("success-title");
  var lead = document.getElementById("success-lead");
  var downloads = document.getElementById("downloads");
  var downloadList = document.getElementById("download-list");
  var pending = document.getElementById("success-pending");
  var errorBox = document.getElementById("success-error");
  var attempts = 0;

  function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
    title.textContent = "Das hat nicht funktioniert.";
    lead.textContent = "Bitte lade die Seite neu oder schreib mir.";
  }

  function renderDownloads(order) {
    title.textContent = "Danke. Dein Buch ist bereit.";
    lead.textContent = "Du kannst die Dateien jetzt herunterladen. Speichere sie am besten sofort.";
    downloadList.innerHTML = "";
    order.downloads.forEach(function (item) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.className = "btn btn--primary btn--block";
      a.href = item.url;
      a.textContent = item.label + " herunterladen";
      a.setAttribute("download", "");
      li.appendChild(a);
      downloadList.appendChild(li);
    });
    downloads.hidden = false;
    pending.hidden = true;
    common.track("purchase", { order_id: order.id, value: order.amount, currency: order.currency });
  }

  async function capturePayPalReturn() {
    try {
      var result = await common.api("/api/checkout/paypal/capture", {
        method: "POST",
        body: JSON.stringify({ paypal_order_id: paypalReturn }),
      });
      window.location.replace(result.redirect || "/success.html?order_id=" + encodeURIComponent(paypalReturn));
    } catch (error) {
      showError(error.message + " (Bestellnummer: " + paypalReturn + ")");
    }
  }

  async function verify() {
    if (!orderId && !sessionId) {
      showError("Keine Bestellung gefunden.");
      return;
    }
    try {
      var query = new URLSearchParams();
      if (orderId) query.set("order_id", orderId);
      if (sessionId) query.set("session_id", sessionId);
      var order = await common.api("/api/orders/verify?" + query.toString());
      if (order.paid) {
        renderDownloads(order);
        return;
      }
      if (order.status === "failed") {
        showError("Die Zahlung ist fehlgeschlagen. Es wurde nichts belastet.");
        return;
      }
      attempts += 1;
      if (attempts < 6) {
        pending.hidden = false;
        window.setTimeout(verify, 2000);
      } else {
        pending.hidden = false;
        lead.textContent = "Die Zahlung ist noch nicht bestätigt. Bitte lade die Seite in einem Moment neu oder schreib mir.";
      }
    } catch (error) {
      showError(error.message);
    }
  }

  if (title) {
    if (paypalReturn) {
      capturePayPalReturn();
    } else {
      verify();
    }
  }
})();
