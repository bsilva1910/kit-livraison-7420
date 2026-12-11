/* La carte de vœux (porte 24, /adventcalendar/voeux) : l'ouvrir, la refermer, la voir en plein écran, et l'enregistrer en
   PNG. L'image est faite ici, sur un canvas : le paysage tel qu'il est dans la page (couleurs en attributs), puis le mot
   sur les deux volets. Elle ne porte ni prénom ni vœu : la page n'en a pas, et [data-hors-image] est retiré. */
(function () {
  "use strict";
  var L = 2400, H = 1290, Q = L / 4;  // 1600 x 860, une fois et demie
  var SERIF = '"Fraunces", Georgia, serif';

  function paysage(svg) {
    var copie = svg.cloneNode(true);
    Array.prototype.forEach.call(copie.querySelectorAll("[data-hors-image], title"), function (n) { n.remove(); });
    copie.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    copie.setAttribute("width", L / 2);
    copie.setAttribute("height", H);
    var texte = new XMLSerializer().serializeToString(copie);
    return new Promise(function (ok, rate) {
      var image = new Image();
      image.onload = function () { ok(image); };
      image.onerror = rate;
      image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(texte);
    });
  }

  // Les lignes d'un texte, coupé aux espaces ordinaires
  function lignes(ctx, texte, large) {
    var sorties = [], ligne = "";
    texte.trim().split(/[ \n\t]+/).forEach(function (mot) {
      var essai = ligne ? ligne + " " + mot : mot;
      if (ligne && ctx.measureText(essai).width > large) { sorties.push(ligne); ligne = mot; } else ligne = essai;
    });
    if (ligne) sorties.push(ligne);
    return sorties;
  }

  // Un volet : son papier, puis ses textes centrés en hauteur, comme dans la page
  function volet(ctx, papier, x, gauche) {
    var fond = ctx.createLinearGradient(gauche ? x : x + Q, 0, gauche ? x + Q : x, 0);
    fond.addColorStop(0, "#FBF7EF"); fond.addColorStop(0.72, "#FBF7EF"); fond.addColorStop(1, "#E7DCC6");
    ctx.fillStyle = fond; ctx.fillRect(x, 0, Q, H);
    ctx.strokeStyle = "rgba(154, 110, 28, .6)"; ctx.lineWidth = 2; ctx.strokeRect(x + 18, 18, Q - 36, H - 36);
    var blocs = [], total = 0, marge = 56;
    Array.prototype.forEach.call(papier.querySelectorAll("h2, p"), function (n) {
      var titre = n.tagName === "H2", signe = n.classList.contains("voeux-signature");
      var taille = titre ? 78 : signe ? 41 : 36;
      var police = (signe ? "italic " : "") + (titre ? "800 " : signe ? "600 " : "400 ") + taille + "px " + SERIF;
      ctx.font = police;
      var large = Q - marge * 2, l = lignes(ctx, n.textContent, large);
      while (titre && large > 200 && lignes(ctx, n.textContent, large - 10).length === l.length) large -= 10;  // équilibré
      l = lignes(ctx, n.textContent, large);
      var pas = taille * (titre ? 1.05 : 1.42);
      blocs.push({ police: police, lignes: l, pas: pas, taille: taille, couleur: titre || signe ? "#B01E32" : "#13261E" });
      total += l.length * pas + 30;
    });
    var y = (H - total + 30) / 2;
    ctx.textBaseline = "alphabetic";
    blocs.forEach(function (b) {
      ctx.font = b.police; ctx.fillStyle = b.couleur;
      b.lignes.forEach(function (l) { ctx.fillText(l, x + marge, y + b.taille * 0.95); y += b.pas; });
      y += 30;
    });
  }

  function enregistrer(vue) {
    var svg = vue.querySelector("[data-voeux-paysage]"), etat = vue.querySelector("[data-voeux-etat]");
    var polices = document.fonts ? Promise.all(["400 33px Fraunces", "800 74px Fraunces", "italic 600 37px Fraunces"].map(function (p) {
      return document.fonts.load(p);
    })) : Promise.resolve();
    etat.textContent = "";
    return polices.then(function () { return paysage(svg); }).then(function (image) {
      var toile = document.createElement("canvas"), ctx = toile.getContext("2d");
      toile.width = L; toile.height = H;
      ctx.drawImage(image, Q, 0, L / 2, H);
      ctx.strokeStyle = "#E0B04F"; ctx.lineWidth = 6; ctx.strokeRect(Q + 3, 3, L / 2 - 6, H - 6);
      volet(ctx, vue.querySelector('[data-voeux-papier="gauche"]'), 0, true);
      volet(ctx, vue.querySelector('[data-voeux-papier="droite"]'), L - Q, false);
      return new Promise(function (ok, rate) { toile.toBlob(function (b) { if (b) ok(b); else rate(new Error("png")); }, "image/png"); });
    }).then(function (blob) {
      var lien = document.createElement("a"), adresse = URL.createObjectURL(blob);
      lien.href = adresse; lien.download = etat.getAttribute("data-fichier") + ".png";
      lien.setAttribute("data-no-busy", "");
      document.body.appendChild(lien); lien.click(); lien.remove();
      window.setTimeout(function () { URL.revokeObjectURL(adresse); }, 10000);
    }).catch(function () { etat.textContent = etat.getAttribute("data-echec"); });
  }

  document.addEventListener("DOMContentLoaded", function () {
    var vue = document.querySelector("[data-voeux]");
    if (!vue) return;
    var carte = vue.querySelector("[data-voeux-carte]"), ouvrir = vue.querySelector("[data-voeux-ouvrir]");
    var image = vue.querySelector("[data-voeux-image]"), plein = vue.querySelector("[data-voeux-plein]"), refermer = vue.querySelector("[data-voeux-refermer]");
    var voir = plein.textContent;
    function montrer(ouverte) {
      carte.classList.toggle("est-fermee", !ouverte);
      image.hidden = refermer.hidden = !ouverte;
      plein.hidden = !ouverte || !document.fullscreenEnabled;
      (ouverte ? refermer : ouvrir).focus({ preventScroll: true });
    }
    ouvrir.addEventListener("click", function () { montrer(true); });
    refermer.addEventListener("click", function () { montrer(false); });
    image.addEventListener("click", function () {
      image.disabled = true;
      enregistrer(vue).then(function () { image.disabled = false; });
    });
    plein.addEventListener("click", function () {
      if (document.fullscreenElement) document.exitFullscreen(); else vue.requestFullscreen().catch(function () { /* refusé : la carte reste dans la page */ });
    });
    document.addEventListener("fullscreenchange", function () {
      plein.textContent = document.fullscreenElement ? plein.getAttribute("data-quitter") : voir;
    });
  });
})();
