/* Melhorias progressivas do portal (não substituem o funcionamento sem JS). */
(function () {
  "use strict";

  function openHashDetails() {
    var hash = window.location.hash;
    if (!hash || hash.length < 2) return;
    var target = document.getElementById(decodeURIComponent(hash.slice(1)));
    if (target && target.tagName === "DETAILS") {
      target.open = true;
      window.requestAnimationFrame(function () {
        target.scrollIntoView({ block: "start" });
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", openHashDetails);
  } else {
    openHashDetails();
  }
  window.addEventListener("hashchange", openHashDetails);
})();
