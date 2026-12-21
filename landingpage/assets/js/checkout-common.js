/* Shared checkout helpers: API calls, UTM capture, tracking. */
(function () {
  "use strict";

  var search = new URLSearchParams(window.location.search);
  var utm = {};
  ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"].forEach(
    function (key) {
      var value = search.get(key);
      if (value) utm[key] = value;
    }
  );

  function track(event, params) {
    var payload = Object.assign({ event: event }, utm, params || {});
    window.dataLayer = window.dataLayer || [];
    window.dataLayer.push(payload);
    if (typeof window.plausible === "function") {
      window.plausible(event, { props: params || {} });
    }
    if (search.has("debug")) console.debug("[track]", payload);
  }

  async function api(path, options) {
    var response = await fetch(path, Object.assign({
      headers: { "Content-Type": "application/json" },
    }, options || {}));
    var data = null;
    try {
      data = await response.json();
    } catch (e) {
      data = null;
    }
    if (!response.ok) {
      var detail = data && data.detail ? data.detail : "Die Anfrage ist fehlgeschlagen.";
      throw new Error(detail);
    }
    return data;
  }

  window.CheckoutCommon = { api: api, track: track, utm: utm };
})();
