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

  /* Se a foto de um docente não carregar, remove a imagem e revela as iniciais. */
  document.addEventListener("error", function (event) {
    var target = event.target;
    if (target && target.classList && (
      target.classList.contains("faculty-card__photo") ||
      target.classList.contains("docente-hero__photo") ||
      target.classList.contains("student-card__photo")
    )) {
      target.remove();
    }
  }, true);
})();
