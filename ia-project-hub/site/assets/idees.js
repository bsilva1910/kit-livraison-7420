/* La boîte à idées (porte 7) : cliquer une idée balance sa boule sur le sapin, cliquer une boule montre son idée. Sans
   script, la boule reste un lien vers son idée. */
(function () {
  "use strict";
  function balancer(numero) {
    var boule = document.getElementById("boule-" + numero);
    if (!boule) return;
    document.querySelectorAll(".idee-balance, .idee-posee").forEach(function (b) { b.classList.remove("idee-balance", "idee-posee"); });
    boule.getBoundingClientRect(); // relance l'animation de la même boule
    boule.classList.add("idee-balance");
    boule.closest("a").parentNode.appendChild(boule.closest("a")); // devant les autres
  }
  function viser(numero) {
    document.querySelectorAll(".idee").forEach(function (i) { i.classList.toggle("idee-visee", i.dataset.idee === numero); });
  }
  document.addEventListener("click", function (e) {
    var lien = e.target.closest("[data-vers]");
    if (lien) {
      var carte = document.getElementById("idee-" + lien.dataset.vers);
      if (!carte || e.metaKey || e.ctrlKey) return; // sur une autre page de la liste : le lien y mène
      e.preventDefault();
      var calme = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      carte.scrollIntoView({ block: "center", behavior: calme ? "auto" : "smooth" });
      viser(lien.dataset.vers);
      balancer(lien.dataset.vers);
      return;
    }
    var idee = e.target.closest("[data-idee]");
    var geste = e.target.closest("a, button, form, dialog");
    if (!idee || (geste && !geste.hasAttribute("data-boule"))) return;
    viser(idee.dataset.idee);
    balancer(idee.dataset.idee);
  });
})();
