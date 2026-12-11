/* Le calendrier de l'avent de l'IA Factory (30/11/2026, /adventcalendar). La neige qui tombe sur la page (canvas, en
   pause quand l'onglet est caché, absente si l'on demande moins d'animations) ; une porte ouverte (li[data-ouverte])
   pivote sur sa charnière, lâche des paillettes d'or et reste ouverte d'une visite à l'autre (localStorage « hub-avent ») ;
   une porte fermée tremble et dit son jour. Connecté, la porte ouverte est aussi gardée par le hub (data-garder).  */
(function () {
  "use strict";
  var CLE = "hub-avent";
  var calme = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var ciel, ctx, flocons = [], eclats = [], largeur = 0, hauteur = 0, dpr = 1, tourne = false;

  // Connecté (SSO ou View as), la porte ouverte est gardée par le hub pour la personne, sur tous ses navigateurs
  function garder(page, jour) {
    var adresse = page.getAttribute("data-garder");
    if (!adresse || !window.fetch) return;
    var corps = new URLSearchParams({ jour: jour, csrf: page.getAttribute("data-garder-csrf") || "" });
    fetch(adresse, { method: "POST", body: corps, credentials: "same-origin" }).catch(function () { /* hors ligne : le navigateur la garde */ });
  }

  function ouvertes() {
    try { return JSON.parse(localStorage.getItem(CLE) || "[]"); } catch (e) { return []; }
  }

  function dimensionner() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    largeur = window.innerWidth; hauteur = window.innerHeight;
    ciel.width = largeur * dpr; ciel.height = hauteur * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var voulus = Math.round(Math.min(160, largeur * hauteur / 9000));
    while (flocons.length < voulus) flocons.push(flocon(true));
    flocons.length = voulus;
  }

  function flocon(partout) {
    var r = Math.random() * 2.4 + 0.6;
    return { x: Math.random() * largeur, y: partout ? Math.random() * hauteur : -10, r: r,
             v: 0.25 + r * 0.28, d: Math.random() * Math.PI * 2, a: 0.35 + Math.random() * 0.55 };
  }

  function paillettes(porte) {
    if (!ctx || calme) return;
    var b = porte.getBoundingClientRect();
    var couleurs = ["#F3D48C", "#E0B04F", "#FBF7EF", "#D2384C", "#4FBF8A"];
    for (var i = 0; i < 70; i += 1) {
      var angle = Math.random() * Math.PI * 2, vitesse = 2 + Math.random() * 5;
      eclats.push({ x: b.left + b.width / 2, y: b.top + b.height / 2, vx: Math.cos(angle) * vitesse, vy: Math.sin(angle) * vitesse - 3,
                    r: 1.5 + Math.random() * 2.5, c: couleurs[i % couleurs.length], vie: 1, rot: Math.random() * 6, etoile: i % 3 === 0 });
    }
    demarrer();
  }

  function etoile(x, y, r, rot) {
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.beginPath();
    for (var i = 0; i < 10; i += 1) {
      var rr = i % 2 ? r * 0.45 : r * 1.6, a = i * Math.PI / 5;
      ctx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr);
    }
    ctx.closePath(); ctx.fill(); ctx.restore();
  }

  function image() {
    if (!tourne) return;
    ctx.clearRect(0, 0, largeur, hauteur);
    ctx.fillStyle = "#FBF7EF";
    flocons.forEach(function (f, i) {
      f.d += 0.01; f.y += f.v; f.x += Math.sin(f.d) * 0.35;
      if (f.y > hauteur + 10 || f.x < -10 || f.x > largeur + 10) flocons[i] = flocon(false);
      ctx.globalAlpha = f.a; ctx.beginPath(); ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2); ctx.fill();
    });
    eclats = eclats.filter(function (e) { return e.vie > 0; });
    eclats.forEach(function (e) {
      e.vy += 0.16; e.vx *= 0.985; e.x += e.vx; e.y += e.vy; e.vie -= 0.014; e.rot += 0.12;
      ctx.globalAlpha = Math.max(0, e.vie); ctx.fillStyle = e.c;
      if (e.etoile) etoile(e.x, e.y, e.r * 1.4, e.rot);
      else { ctx.beginPath(); ctx.arc(e.x, e.y, e.r, 0, Math.PI * 2); ctx.fill(); }
    });
    ctx.globalAlpha = 1;
    window.requestAnimationFrame(image);
  }

  function demarrer() {
    if (tourne || document.hidden) return;
    tourne = true; window.requestAnimationFrame(image);
  }

  function ouvrir(porte, elan) {
    porte.classList.toggle("sans-elan", !elan);
    porte.classList.add("est-ouverte");
    Array.prototype.forEach.call(porte.querySelectorAll("[data-avent-battant]"), function (b) {
      b.setAttribute("tabindex", "-1"); b.setAttribute("aria-hidden", "true");
    });
    var voir = porte.querySelector("[data-dialog-open]");
    if (voir) voir.removeAttribute("tabindex");
    return voir;
  }

  function refermer(porte) {
    porte.classList.remove("est-ouverte", "sans-elan");
    porte.classList.add("deja-vue");
    var voir = porte.querySelector("[data-dialog-open]");
    if (voir) voir.setAttribute("tabindex", "-1");
    var premier = null;
    Array.prototype.forEach.call(porte.querySelectorAll("[data-avent-battant]"), function (b) {
      b.removeAttribute("tabindex"); b.removeAttribute("aria-hidden"); premier = premier || b;
    });
    if (premier) premier.focus({ preventScroll: true });
  }

  document.addEventListener("click", function (ev) {
    var dedans = ev.target.closest && ev.target.closest("[data-avent-refermer]");
    if (dedans && !ev.target.closest("button, a")) {
      var ouverte = dedans.closest(".avent-porte.est-ouverte");
      if (ouverte) refermer(ouverte);
      return;
    }
    var battant = ev.target.closest && ev.target.closest("[data-avent-battant]");
    var porte = battant && battant.closest("[data-avent-porte]");
    var page = porte && porte.closest("[data-avent]");
    if (!page) return;
    var message = page.querySelector("[data-avent-message]");
    if (!porte.hasAttribute("data-ouverte")) {
      porte.classList.remove("avent-secoue");
      void porte.offsetWidth;  // relance le tremblement
      porte.classList.add("avent-secoue");
      if (message) message.textContent = (page.getAttribute("data-patience") || "%s").replace("%s", battant.getAttribute("data-date") || "");
      return;
    }
    if (message) message.textContent = "";
    var voir = ouvrir(porte, true);
    window.setTimeout(function () { paillettes(porte); }, calme ? 0 : 280);
    var jour = porte.getAttribute("data-avent-porte"), liste = ouvertes();
    if (!page.hasAttribute("data-apercu") && liste.indexOf(jour) < 0) {  // l'aperçu du tech admin ne garde rien
      liste.push(jour);
      try { localStorage.setItem(CLE, JSON.stringify(liste)); } catch (e) { /* stockage refusé : elle se refermera */ }
    }
    if (!porte.hasAttribute("data-vue")) { porte.setAttribute("data-vue", ""); garder(page, jour); }
    if (voir) window.setTimeout(function () { voir.focus({ preventScroll: true }); }, calme ? 0 : 700);
  });

  document.addEventListener("animationend", function (ev) {
    var porte = ev.target.closest && ev.target.closest(".avent-secoue");
    if (porte && ev.animationName === "avent-secoue") porte.classList.remove("avent-secoue");
  });

  // Le sapin : ce qu'il reste de caractères au vœu (80 au plus, contrôlé aussi par le serveur)
  function reste(champ) {
    var dit = document.querySelector("[data-sapin-reste]");
    if (!dit) return;
    var max = parseInt(champ.getAttribute("maxlength"), 10) || 80, n = max - champ.value.length;
    var anglais = document.documentElement.lang === "en";
    dit.textContent = "(" + n + (anglais ? (n === 1 ? " character left)" : " characters left)") : (n > 1 ? " caractères restants)" : " caractère restant)"));
  }
  document.addEventListener("input", function (ev) {
    if (ev.target.matches && ev.target.matches("[data-sapin-voeu]")) reste(ev.target);
  });

  document.addEventListener("DOMContentLoaded", function () {
    var voeu = document.querySelector("[data-sapin-voeu]");
    if (voeu) reste(voeu);
    var liste = ouvertes();
    Array.prototype.forEach.call(document.querySelectorAll("[data-avent]:not([data-apercu]) li[data-ouverte]"), function (porte) {
      var jour = porte.getAttribute("data-avent-porte"), ici = liste.indexOf(jour) >= 0;
      if (porte.hasAttribute("data-vue") || ici) ouvrir(porte, false);
      if (ici && !porte.hasAttribute("data-vue")) {  // ouverte sur ce navigateur avant de se connecter : le hub la garde aussi
        porte.setAttribute("data-vue", ""); garder(porte.closest("[data-avent]"), jour);
      }
    });
    ciel = document.querySelector("[data-avent-ciel]");
    if (!ciel || calme || !ciel.getContext) return;
    ctx = ciel.getContext("2d");
    dimensionner();
    window.addEventListener("resize", dimensionner);
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) tourne = false; else demarrer();
    });
    demarrer();
  });
})();
