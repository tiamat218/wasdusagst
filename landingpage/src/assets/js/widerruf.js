/* Elektronische Widerrufsfunktion (§ 356a BGB).
   Sendet die Widerrufserklärung an /api/widerruf und zeigt die Bestätigung
   mit Inhalt, Datum und Uhrzeit sofort auf der Seite an. */
(function () {
  "use strict";

  var form = document.getElementById("widerruf-form-el");
  if (!form) return;

  var errorBox = document.getElementById("widerruf-error");
  var resultBox = document.getElementById("widerruf-result");
  var submit = document.getElementById("w-submit");

  function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
  }

  function line(label, value) {
    var p = document.createElement("p");
    p.style.margin = "4px 0";
    var strong = document.createElement("strong");
    strong.textContent = label + ": ";
    p.appendChild(strong);
    p.appendChild(document.createTextNode(value));
    return p;
  }

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    errorBox.hidden = true;

    var name = document.getElementById("w-name").value.trim();
    var email = document.getElementById("w-email").value.trim();
    var orderId = document.getElementById("w-order").value.trim();
    var message = document.getElementById("w-message").value.trim();
    var confirm = document.getElementById("w-confirm").checked;

    if (!name || !email || !confirm) {
      showError("Bitte gib deinen Namen und deine E-Mail-Adresse ein und bestätige den Widerruf.");
      return;
    }

    submit.disabled = true;
    submit.textContent = "Wird gesendet …";

    try {
      var response = await fetch("/api/widerruf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name,
          email: email,
          order_id: orderId || null,
          message: message || null,
          confirm: true,
        }),
      });
      var data = null;
      try {
        data = await response.json();
      } catch (e) {
        data = null;
      }
      if (!response.ok) {
        throw new Error((data && data.detail) || "Der Widerruf konnte nicht übermittelt werden.");
      }

      resultBox.innerHTML = "";
      var title = document.createElement("strong");
      title.textContent = "Dein Widerruf ist eingegangen.";
      resultBox.appendChild(title);
      resultBox.appendChild(line("Referenz", data.reference));
      resultBox.appendChild(line("Eingang (Datum, Uhrzeit)", data.received_at));
      resultBox.appendChild(line("Inhalt", name + " · " + email + (orderId ? " · Bestellnummer " + orderId : "") + (message ? " · " + message : "")));
      var note = document.createElement("p");
      note.style.margin = "8px 0 0";
      note.textContent = data.email_sent
        ? "Eine Bestätigung mit Inhalt, Datum und Uhrzeit haben wir dir zusätzlich per E-Mail geschickt."
        : "Speichere diese Seite oder mach einen Screenshot — sie ist deine Bestätigung mit Inhalt, Datum und Uhrzeit.";
      resultBox.appendChild(note);
      resultBox.hidden = false;
      form.hidden = true;
      resultBox.scrollIntoView({ block: "center", behavior: "smooth" });
    } catch (err) {
      showError(err.message || "Der Widerruf konnte nicht übermittelt werden. Bitte schreib uns eine E-Mail.");
      submit.disabled = false;
      submit.textContent = "Widerruf bestätigen";
    }
  });
})();
