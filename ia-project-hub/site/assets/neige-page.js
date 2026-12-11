/* La neige à la demande (porte 4 du calendrier de l'avent) sur une page recopiée, sans les jetons du kit : les couleurs
   des flocons, et, dans un carrousel, les touches s (sommaire) et n (notes) du mot tapé défaites une fois le mot fini.
   La neige elle-même est neige.js, tirée du theme.js du kit par build.py. */
(function () {
  "use strict";
  var racine = document.documentElement, avant = [], tape = "", quand = 0;
  [["--snow-flake", "white"], ["--snow-edge", "lightsteelblue"]].forEach(function (c) {
    if (!getComputedStyle(racine).getPropertyValue(c[0]).trim()) { racine.style.setProperty(c[0], c[1]); }
  });
  var sommaire = document.querySelector(".somm");
  if (!sommaire) { return; }
  document.addEventListener("keydown", function (ev) {
    if (ev.ctrlKey || ev.metaKey || ev.altKey || (ev.key || "").length !== 1) { return; }
    if (Date.now() - quand > 1500) { tape = ""; avant = []; }
    quand = Date.now();
    tape = (tape + ev.key.toLowerCase()).slice(-8);
    avant.push([document.body.classList.contains("notes"), sommaire.classList.contains("on")]);
    avant = avant.slice(-8);
    var mot = /(neige|snow)$/.exec(tape), etat = mot && avant[avant.length - mot[1].length];
    if (!etat) { return; }
    tape = ""; avant = [];
    setTimeout(function () {
      document.body.classList.toggle("notes", etat[0]);
      sommaire.classList.toggle("on", etat[1]);
    }, 0);
  }, true);
}());
