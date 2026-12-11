/* L'élection du calendrier de l'avent (porte 11) : un coeur donné ou repris redessine sa seule section, sans recharger la
   page ; sans script ou en cas d'échec, le formulaire part comme d'habitude. */
(function () {
  "use strict";
  var occupe = false;
  document.addEventListener("submit", function (ev) {
    var forme = ev.target;
    if (!forme.matches || !forme.matches("form[data-election]") || !window.fetch || !window.DOMParser) return;
    ev.preventDefault();
    if (occupe) return;
    occupe = true;
    var bouton = forme.querySelector("[data-election-porte]"), porte = bouton.getAttribute("data-election-porte");
    fetch(forme.action, { method: "POST", body: new URLSearchParams(new FormData(forme)), credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function (texte) {
        var neuve = new DOMParser().parseFromString(texte, "text/html").getElementById("election");
        if (!neuve) throw new Error("election");
        document.getElementById("election").replaceWith(neuve);
        var suivant = neuve.querySelector('[data-election-porte="' + porte + '"]');
        if (suivant) suivant.focus({ preventScroll: true });
        occupe = false;
      })
      .catch(function () { window.location.reload(); });
  });
})();
