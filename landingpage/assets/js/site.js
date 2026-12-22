/* Was du sagst — landing page interactions.
   No cookies, no third-party tracking by default. */
(function () {
  "use strict";

  var body = document.body;
  var keyword = body.getAttribute("data-manychat-keyword") || "SCHULE";
  var search = new URLSearchParams(window.location.search);
  var debug = search.has("debug");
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
    if (debug) {
      console.debug("[track]", payload);
    }
  }

  /* Reading progress ------------------------------------------------------- */
  var progress = document.querySelector("[data-progress]");
  function updateProgress() {
    if (!progress) return;
    var doc = document.documentElement;
    var max = doc.scrollHeight - window.innerHeight;
    var value = max > 0 ? Math.min(1, window.scrollY / max) : 0;
    progress.style.width = (value * 100).toFixed(2) + "%";
  }
  window.addEventListener("scroll", updateProgress, { passive: true });
  window.addEventListener("resize", updateProgress);
  updateProgress();

  /* Reveal on scroll ------------------------------------------------------- */
  var revealItems = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && revealItems.length) {
    var revealObserver = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            revealObserver.unobserve(entry.target);
          }
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.08 }
    );
    revealItems.forEach(function (item) {
      revealObserver.observe(item);
    });
  } else {
    revealItems.forEach(function (item) {
      item.classList.add("is-visible");
    });
  }

  /* Safety net: content must never stay invisible if the observer misses. */
  window.setTimeout(function () {
    document.querySelectorAll(".reveal:not(.is-visible)").forEach(function (item) {
      item.classList.add("is-visible");
    });
  }, 2500);

  /* Sticky CTA ------------------------------------------------------------- */
  var sticky = document.querySelector("[data-sticky-cta]");
  var hero = document.querySelector(".hero");
  var offer = document.querySelector("#angebot");
  var finalCta = document.querySelector("#start");
  var footer = document.querySelector(".site-footer");

  if (sticky && hero) {
    var heroSeen = false;
    var offerVisible = false;
    var finalVisible = false;
    var footerVisible = false;

    function syncSticky() {
      var doc = document.documentElement;
      var nearBottom = window.scrollY + window.innerHeight > doc.scrollHeight - 140;
      var show = heroSeen && !offerVisible && !finalVisible && !footerVisible && !nearBottom;
      if (show) {
        sticky.hidden = false;
      } else {
        sticky.hidden = true;
      }
    }
    window.addEventListener("scroll", syncSticky, { passive: true });
    window.addEventListener("resize", syncSticky);

    var heroObserver = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          heroSeen = entry.intersectionRatio < 0.15;
        });
        syncSticky();
      },
      { threshold: [0, 0.15, 0.5] }
    );
    heroObserver.observe(hero);

    if (offer) {
      new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            offerVisible = entry.isIntersecting;
          });
          syncSticky();
        },
        { threshold: 0.18 }
      ).observe(offer);
    }

    if (finalCta) {
      new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            finalVisible = entry.isIntersecting;
          });
          syncSticky();
        },
        { threshold: 0.2 }
      ).observe(finalCta);
    }

    if (footer) {
      new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            footerVisible = entry.isIntersecting;
          });
          syncSticky();
        },
        { threshold: 0.05 }
      ).observe(footer);
    }
  }

  /* Checkout links --------------------------------------------------------- */
  var toast = document.querySelector("[data-toast]");
  var toastTimer = null;

  function showToast(message) {
    if (!toast) return;
    toast.textContent = message;
    toast.hidden = false;
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () {
      toast.hidden = true;
    }, 7000);
  }

  document.querySelectorAll("[data-checkout]").forEach(function (link) {
    var initial = link.getAttribute("href") || "";
    if (/^https?:\/\//i.test(initial) && Object.keys(utm).length) {
      try {
        var checkoutUrl = new URL(initial);
        Object.keys(utm).forEach(function (key) {
          checkoutUrl.searchParams.set(key, utm[key]);
        });
        link.setAttribute("href", checkoutUrl.toString());
      } catch (e) {
        /* keep the original href */
      }
    }
    link.addEventListener("click", function (event) {
      var href = link.getAttribute("href") || "";
      track("cta_click", {
        location: link.getAttribute("data-location") || "unknown",
        target: href,
      });
      if (!href || href === "#" || href === "#angebot") {
        event.preventDefault();
        showToast(
          "Der Checkout wird gerade eingerichtet. Schreib mir auf Instagram „" +
            keyword +
            "“ oder antworte auf meine DM — ich schicke dir den Link."
        );
        track("checkout_not_ready", {
          location: link.getAttribute("data-location") || "unknown",
        });
      }
    });
  });

  /* FAQ tracking ----------------------------------------------------------- */
  document.querySelectorAll(".faq details").forEach(function (detail, index) {
    detail.addEventListener("toggle", function () {
      if (detail.open) {
        var summary = detail.querySelector("summary");
        track("faq_open", {
          question: summary ? summary.textContent.trim() : "FAQ " + (index + 1),
        });
      }
    });
  });

  /* Scroll depth ----------------------------------------------------------- */
  var depth75 = false;
  window.addEventListener(
    "scroll",
    function () {
      if (depth75) return;
      var doc = document.documentElement;
      var max = doc.scrollHeight - window.innerHeight;
      if (max > 0 && window.scrollY / max >= 0.75) {
        depth75 = true;
        track("scroll_75");
      }
    },
    { passive: true }
  );
})();
