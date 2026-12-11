/* La tournée des livraisons (porte 12-13 du calendrier de l'avent, /adventcalendar/tournee). Une luge glisse dans la
   neige, ses paquets en file derrière elle ; les maisons allument une bougie, qui brûle ; la trace de la luge reste
   dessinée dans la neige et se voit à l'aube. Les règles viennent du serveur (data-regles, tournee.py), qui recompte le
   score d'après le journal de la partie. Version calme : les mêmes règles, un trajet à la fois, rien ne bouge. */
(function () {
  "use strict";
  var page = document.querySelector("[data-tournee]");
  if (!page) return;
  var R = JSON.parse(page.getAttribute("data-regles")), NOMS = JSON.parse(page.getAttribute("data-noms"));
  var T = JSON.parse(page.getAttribute("data-textes")), BASE = page.getAttribute("data-base"), CSRF = page.getAttribute("data-csrf");
  var sobre = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var L = 1200, H = 640, DUREE = R.duree * 1000, HORIZON = 112;
  var ETANG = { x: 862, y: 402, rx: 112, ry: 52 };
  var SAPINS = [[292, 326, 1], [262, 470, 1.15], [500, 262, .9], [706, 268, .95], [958, 318, 1.1], [600, 560, 1.1],
                [318, 640, .9], [900, 520, 1], [40, 300, 1.1], [1165, 310, 1.05], [60, 520, 1], [1150, 548, 1.1],
                [560, 170, .75], [640, 162, .7], [255, 168, .7], [935, 172, .75]];
  var TEINTES = [["#B01E32", "#7E1222", "#FBF7EF"], ["#E0B04F", "#9A6E1C", "#7E1222"], ["#2F7A5A", "#1D5C43", "#F3D48C"]];
  var NUIT = "#0A2A1F", NEIGE = "#FBF7EF", OR = "#E0B04F", ORPALE = "#F3D48C", HOUX = "#B01E32", ENCRE = "#13261E";
  var MURS = ["#8A5A36", "#B5533F", "#C9B48A", "#6E4730", "#A34A3C", "#C28A3A", "#5F5A50", "#B87B4B", "#7B5238", "#E7DCC6"];

  function un(nom) { return page.querySelector("[data-tournee-" + nom + "]"); }
  function dire(texte, n, m) { return texte.replace("%d", n).replace("%d", m); }
  var toile = un("toile"), ctx = toile.getContext("2d");
  var bord = un("bord"), annonce = un("annonce"), lieux = un("lieux"), pause = un("pause");
  var fond, traces, dpr = 1, S = null, boucle = 0, avant = 0, touches = {}, viseur = null, flocons = [];

  function calque() {
    var c = document.createElement("canvas");
    c.width = L * dpr; c.height = H * dpr;
    c.getContext("2d").setTransform(dpr, 0, 0, dpr, 0, 0);
    return c;
  }
  function entre(a, b, k) { return a + (b - a) * k; }
  function loin(ax, ay, bx, by) { return Math.hypot(ax - bx, ay - by); }
  function hasard(n) { return Math.floor(Math.random() * n); }

  // ------------------------------------------------------------------------------------------------- la partie

  function partie(calme, billet) {
    return { calme: calme, billet: billet, t: 0, x: R.atelier[0], y: R.atelier[1] + 62, vx: 0, vy: 0, cap: 0, charge: [], rang: 0,
             voeux: NOMS.map(function () { return null; }), repos: NOMS.map(function () { return -9999; }), prochain: 0, score: 0,
             livres: 0, eteintes: 0, journal: [], chemin: [], dedans: false, dernier: -9999, renards: [], mots: [], ou: -1, finie: false };
  }
  function graduel(couple, t) { return couple[0] + (couple[1] - couple[0]) * t / R.duree; }

  function souhaiter() {
    var libres = [];
    S.voeux.forEach(function (v, i) { if (!v && S.t - S.repos[i] > 2000) libres.push(i); });
    if (!libres.length) return;
    var i = libres[hasard(libres.length)];
    S.voeux[i] = { couleur: hasard(3), ne: S.t, dure: graduel(R.voeux.bougie, S.t / 1000) * 1000 };
  }
  function reste(v) { return Math.max(0, 1 - (S.t - v.ne) / v.dure); }

  function charger() {
    var voulus = S.voeux.filter(Boolean).sort(function (a, b) { return (a.ne + a.dure) - (b.ne + b.dure); })
      .map(function (v) { return v.couleur; }).slice(0, R.places);
    while (voulus.length < R.places) voulus.push((voulus.length + hasard(2)) % 3);
    S.charge = voulus; S.rang = 0; S.dernier = S.t;
    S.journal.push([Math.ceil(S.t), -1, 0]);
    bordDessine();
  }
  function manque() {  // un vœu allumé qu'aucun paquet à bord ne comble
    var a = S.charge.slice();
    return S.charge.length < R.places || S.voeux.some(function (v) {
      if (!v) return false;
      var i = a.indexOf(v.couleur);
      if (i < 0) return true;
      a.splice(i, 1);
      return false;
    });
  }
  function livrer(i) {
    var v = S.voeux[i], k = v ? S.charge.indexOf(v.couleur) : -1;
    if (k < 0) return false;
    var bougie = Math.ceil(R.points.bougie * reste(v)), gain = R.points.livraison + bougie + R.points.serie * S.rang;
    S.charge.splice(k, 1); S.rang += 1; S.livres += 1; S.score += gain;
    S.voeux[i] = null; S.repos[i] = S.t;
    S.journal.push([Math.ceil(S.t), i, bougie]);
    S.mots.push({ x: R.maisons[i][0], y: R.maisons[i][1] - 70, texte: "+" + gain, vie: 1, or: S.rang > 1 });
    if (S.rang === R.places) { annoncer(T.serie); } else if (S.calme) { annoncer(NOMS[i] + ", +" + gain); }
    bordDessine();
    return true;
  }
  // Le temps passe : les bougies s'allument à heures fixes (le serveur les compte aussi) et brûlent
  function couler(ms) {
    S.t = Math.min(DUREE, S.t + ms);
    while (S.t / 1000 >= S.prochain) { souhaiter(); S.prochain += graduel(R.voeux.tous, S.prochain); }
    S.voeux.forEach(function (v, i) {
      if (v && S.t - v.ne >= v.dure) { S.voeux[i] = null; S.repos[i] = S.t; S.eteintes += 1; if (!S.calme) return; annoncer(T.eteinte + " (" + NOMS[i] + ")"); }
    });
  }

  // ------------------------------------------------------------------------------------- la version vive : la glisse

  function pousse() {
    var x = (touches.ArrowRight || touches.KeyD ? 1 : 0) - (touches.ArrowLeft || touches.KeyA ? 1 : 0);
    var y = (touches.ArrowDown || touches.KeyS ? 1 : 0) - (touches.ArrowUp || touches.KeyW ? 1 : 0);
    if (x || y) { viseur = null; var n = Math.hypot(x, y); return [x / n, y / n]; }
    if (!viseur) return [0, 0];
    var dx = viseur[0] - S.x, dy = viseur[1] - S.y, d = Math.hypot(dx, dy);
    if (d < 14) return [0, 0];
    var f = Math.min(1, d / 90);
    return [dx / d * f, dy / d * f];
  }
  function repousser(x, y, r) {
    var d = loin(S.x, S.y, x, y);
    if (d >= r || d === 0) return;
    var nx = (S.x - x) / d, ny = (S.y - y) / d, v = S.vx * nx + S.vy * ny;
    S.x = x + nx * r; S.y = y + ny * r;
    if (v < 0) { S.vx -= 1.35 * v * nx; S.vy -= 1.35 * v * ny; }
  }
  function surGlace() { return Math.pow((S.x - ETANG.x) / ETANG.rx, 2) + Math.pow((S.y - ETANG.y) / ETANG.ry, 2) < 1; }

  function glisser(ms) {
    var dt = ms / 1000, p = pousse(), glace = surGlace(), px = S.x, py = S.y;
    var force = (glace ? 340 : 1080) * (1 - 0.05 * S.charge.length), frein = Math.exp(-(glace ? 0.5 : 2.9) * dt);
    S.vx = (S.vx + p[0] * force * dt) * frein; S.vy = (S.vy + p[1] * force * dt) * frein;
    var s = S.t / 1000, vent = s > 48 ? Math.sin((s - 48) * 0.9) * 90 : 0;  // la bise se lève sur la fin de la nuit
    S.vx += vent * dt;
    var v = Math.hypot(S.vx, S.vy), max = R.vitesse.max - 12;
    if (v > max) { S.vx *= max / v; S.vy *= max / v; }
    S.x += S.vx * dt; S.y += S.vy * dt;
    if (S.x < 24 || S.x > L - 24) { S.x = Math.max(24, Math.min(L - 24, S.x)); S.vx *= -0.4; }
    if (S.y < HORIZON + 40 || S.y > H - 18) { S.y = Math.max(HORIZON + 40, Math.min(H - 18, S.y)); S.vy *= -0.4; }
    repousser(R.atelier[0], R.atelier[1], 50);
    R.maisons.forEach(function (m) { repousser(m[0], m[1] - 6, 36); });
    SAPINS.forEach(function (a) { repousser(a[0], a[1] - 4, 18 * a[2]); });
    if (v > 12) S.cap = Math.atan2(S.vy, S.vx);
    tracer(px, py, S.x, S.y);
    if (!S.chemin.length || loin(S.x, S.y, S.chemin[0][0], S.chemin[0][1]) > 3) {
      S.chemin.unshift([S.x, S.y]);
      if (S.chemin.length > 90) S.chemin.length = 90;
    }
    var dedans = loin(S.x, S.y, R.atelier[0], R.atelier[1]) < R.rayons.atelier;
    if (dedans && manque() && (!S.dedans || S.t - S.dernier > 600)) {
      charger();
      S.mots.push({ x: R.atelier[0], y: R.atelier[1] - 96, texte: T.charge, vie: 1, or: false });
    }
    S.dedans = dedans;
    R.maisons.forEach(function (m, i) { if (loin(S.x, S.y, m[0], m[1]) < R.rayons.maison) livrer(i); });
    renards(dt);
  }
  function derriere(i) { var k = Math.min(S.chemin.length - 1, 9 * (i + 1)); return k < 0 ? [S.x, S.y] : S.chemin[k]; }

  // Les renards : un dès la 22e seconde, un second à la 45e ; ils visent le dernier paquet de la file, puis s'enfuient
  function renards(dt) {
    var s = S.t / 1000, voulus = s > 45 ? 2 : s > 22 ? 1 : 0;
    while (S.renards.length < voulus) S.renards.push({ x: S.renards.length ? L + 30 : -30, y: 300 + hasard(260), fuite: 0, butin: -1, cap: 0 });
    S.renards.forEach(function (f, n) {
      var but, vite = 128 + s * 0.8;
      if (f.fuite > 0) { f.fuite -= dt; but = [f.x < L / 2 ? -80 : L + 80, f.y + 20]; vite = 230; if (f.fuite <= 0) f.butin = -1; }
      else if (S.charge.length && loin(f.x, f.y, S.x, S.y) < 430 && !S.dedans) but = derriere(S.charge.length - 1);
      else but = [L * (n ? .72 : .28) + Math.cos(s * .5 + n * 2) * 150, 430 + Math.sin(s * .8 + n) * 110];
      var dx = but[0] - f.x, dy = but[1] - f.y, d = Math.hypot(dx, dy) || 1;
      f.x += dx / d * Math.min(vite * dt, d); f.y += dy / d * Math.min(vite * dt, d);
      f.cap = dx;
      if (f.fuite <= 0 && S.charge.length && !S.dedans) {
        var q = derriere(S.charge.length - 1);
        if (loin(f.x, f.y, q[0], q[1]) < 17) { f.butin = S.charge.pop(); f.fuite = 6; annoncer(T.renard); bordDessine(); }
      }
    });
  }

  function image(maintenant) {
    boucle = 0;
    if (!S || S.finie || S.arret) return;
    var ms = Math.min(34, maintenant - avant);
    avant = maintenant;
    couler(ms);
    glisser(ms);
    S.mots.forEach(function (m) { m.vie -= ms / 1300; m.y -= ms * 0.03; });
    S.mots = S.mots.filter(function (m) { return m.vie > 0; });
    dessiner();
    tableau();
    if (S.t >= DUREE) { finir(); return; }
    boucle = window.requestAnimationFrame(image);
  }
  function tourner() {
    if (boucle) return;
    avant = window.performance.now();
    boucle = window.requestAnimationFrame(image);
  }

  // --------------------------------------------------------------------------------- la version calme : un trajet à la fois

  function lieu(i) { return i < 0 ? [R.atelier[0], R.atelier[1] + 62] : [R.maisons[i][0], R.maisons[i][1] + 34]; }
  function trajet(i) {
    var a = lieu(i);
    return Math.max(1, Math.ceil(loin(S.x, S.y, a[0], a[1]) / R.vitesse.calme));
  }
  function aller(i) {
    if (!S || !S.calme || S.finie) return;
    annonce.textContent = "";
    var a = lieu(i), attente = trajet(i) * 1000;
    if (S.t + attente >= DUREE) { couler(DUREE - S.t); tableau(); finir(); return; }
    tracer(S.x, S.y, a[0], a[1]);
    S.cap = Math.atan2(a[1] - S.y, a[0] - S.x);
    S.x = a[0]; S.y = a[1]; S.ou = i;
    S.chemin = [];
    for (var k = 0; k < 90; k += 1) S.chemin.push([a[0] - k * 3.6 * (S.cap === 0 || Math.cos(S.cap) >= 0 ? 1 : -1), a[1] + 4]);
    couler(attente);
    if (i < 0) { charger(); annoncer(T.charge); } else if (!livrer(i) && !annonce.textContent) annoncer(NOMS[i] + ", " + T.vide.toLowerCase());
    S.mots = [];
    dessiner(); tableau(); boutons();
  }
  function boutons() {
    if (!lieux.children.length) {
      [-1].concat(NOMS.map(function (_n, i) { return i; })).forEach(function (i) {
        var b = document.createElement("button");
        b.type = "button"; b.className = "tournee-lieu";
        b.innerHTML = '<span class="tournee-lieu-nom"></span><span class="tournee-lieu-voeu"><span class="tournee-paquet"></span><span></span></span><span class="tournee-lieu-route"></span>';
        b.querySelector(".tournee-lieu-nom").textContent = i < 0 ? T.atelier : NOMS[i];
        b.addEventListener("click", function () { aller(i); });
        lieux.appendChild(b);
      });
    }
    Array.prototype.forEach.call(lieux.children, function (b, n) {
      var i = n - 1, v = i < 0 ? null : S.voeux[i], paquet = b.querySelector(".tournee-paquet"), prete = v && S.charge.indexOf(v.couleur) >= 0;
      paquet.hidden = !v;
      if (v) paquet.setAttribute("data-couleur", v.couleur);
      paquet.nextSibling.textContent = i < 0 ? "" : v
        ? T["cadeau" + v.couleur] + ", " + dire(T.reste, Math.ceil((v.ne + v.dure - S.t) / 1000)) + (prete ? " (" + T.a_bord + ")" : "") : T.vide;
      b.querySelector(".tournee-lieu-route").textContent = dire(T.trajet, trajet(i));
      b.classList.toggle("tournee-lieu-pret", !!prete);
      b.classList.toggle("tournee-lieu-ici", S.ou === i);
    });
  }

  // ------------------------------------------------------------------------------------------------- le tableau de bord

  function ecrire(element, texte) { if (element.textContent !== texte) element.textContent = texte; }
  function tableau() {
    var m = 23 * 60 + Math.floor(S.t / DUREE * 480), h = Math.floor(m / 60) % 24;
    ecrire(un("score"), String(S.score));
    ecrire(un("heure"), (h < 10 ? "0" : "") + h + ":" + ("0" + Math.floor(m % 60 / 10) * 10).slice(-2));
  }
  function bordDessine() {
    bord.textContent = "";
    for (var i = 0; i < R.places; i += 1) {
      var p = document.createElement("span"), c = S ? S.charge[i] : undefined;
      p.className = "tournee-paquet";
      if (c !== undefined) { p.setAttribute("data-couleur", c); p.setAttribute("role", "img"); p.setAttribute("aria-label", T["cadeau" + c]); }
      else p.setAttribute("aria-hidden", "true");
      bord.appendChild(p);
    }
  }
  var minuteur = 0;
  function annoncer(texte) {
    annonce.textContent = texte;
    clearTimeout(minuteur);
    if (!S || !S.calme) minuteur = setTimeout(function () { annonce.textContent = ""; }, 1800);
  }
  function carte(nom) {
    Array.prototype.forEach.call(page.querySelectorAll("[data-tournee-carte]"), function (c) { c.hidden = c.getAttribute("data-tournee-carte") !== nom; });
    pause.hidden = !!nom || (S && S.calme);
    if (nom) {
      var b = page.querySelector('[data-tournee-carte="' + nom + '"] .btn:not([hidden])');
      if (b && nom !== "depart") b.focus({ preventScroll: true });
    }
  }

  function poster(quoi, champs) {
    champs.csrf = CSRF;
    return fetch(BASE + quoi, { method: "POST", body: new URLSearchParams(champs), credentials: "same-origin" })
      .then(function (r) { return r.json(); });
  }
  function enCalme(oui) { lieux.hidden = !oui; page.classList.toggle("tournee-calme", oui); }
  var dernierMode = false, enDepart = false;
  function partir(calme) {
    if (enDepart) return;
    enDepart = true;
    dernierMode = calme;
    var billet = CSRF ? poster("/depart", { calme: calme ? "1" : "" }).then(function (r) { return r.billet || ""; }, function () { return ""; }) : Promise.resolve("");
    billet.then(function (b) {
      enDepart = false;
      S = partie(calme, b);
      traces = calque(); touches = {}; viseur = null; annonce.textContent = "";
      for (var i = 0; i < R.voeux.premiers; i += 1) { S.repos = S.repos.map(function () { return -9999; }); souhaiter(); }
      S.prochain = R.voeux.tous[0];
      charger();
      enCalme(calme);
      carte("");
      dessiner(); tableau();
      if (calme) { annoncer(T.depart); boutons(); lieux.children[1].focus({ preventScroll: true }); }
      else { toile.tabIndex = -1; toile.focus({ preventScroll: true }); tourner(); }
    });
  }
  function arreter() {
    if (!S || S.finie || S.arret || S.calme) return;
    S.arret = true; touches = {};
    carte("pause");
  }
  function reprendre() {
    if (!S || !S.arret) return;
    S.arret = false; viseur = null;
    carte("");
    toile.focus({ preventScroll: true });
    tourner();
  }
  function accueil() {
    S = null;
    enCalme(false); annonce.textContent = "";
    vitrine();
    carte("depart");
  }
  function finir() {
    S.finie = true; S.mots = [];
    enCalme(false); annonce.textContent = "";
    dessiner();
    var verdict = un("verdict");
    un("total").textContent = S.score;
    un("bilan").textContent = dire(S.livres === 1 ? T.livraison : T.livraisons, S.livres);
    verdict.textContent = CSRF ? (S.billet ? T.envoi : T.perdu) : T.sans_score;
    carte("fin");
    if (!CSRF || !S.billet) return;
    var mienne = S;
    poster("/score", { billet: S.billet, journal: JSON.stringify(S.journal) }).then(function (r) {
      if (r.ok) classer(r);
      if (S === mienne) verdict.textContent = !r.ok ? (r.raison || T.perdu)
        : (r.record ? T.record : dire(T.meilleur, r.meilleur)) + (r.moi ? " " + dire(T.place, r.moi.place, r.joueurs) : "");
    }, function () { if (S === mienne) verdict.textContent = T.perdu; });
  }
  function classer(r) {
    var liste = un("classement");
    liste.textContent = "";
    r.classement.forEach(function (x) {
      var li = document.createElement("li");
      function bout(type, classe, texte) { var e = document.createElement(type); e.className = classe; e.textContent = texte; li.appendChild(e); return e; }
      if (x.moi) { li.className = "tournee-moi"; li.setAttribute("aria-current", "true"); }
      bout("span", "tournee-rang", x.place);
      bout("span", "tournee-nom", x.nom);
      if (x.calme) { var l = bout("span", "tournee-lune", ""); l.title = T.calme; var c = document.createElement("span"); c.className = "sr-only"; c.textContent = T.calme; l.appendChild(c); }
      bout("strong", "", x.score);
      liste.appendChild(li);
    });
    liste.hidden = !r.classement.length;
    un("vide").hidden = !!r.classement.length;
    var place = un("place");
    place.hidden = !r.moi;
    if (r.moi) place.textContent = dire(T.place, r.moi.place, r.joueurs) + " " + dire(T.meilleur, r.moi.score);
  }

  // ------------------------------------------------------------------------------------------------------- le dessin

  function rond(c, x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, r); }
  function forme(c, points) { c.beginPath(); points.forEach(function (p, i) { if (i) c.lineTo(p[0], p[1]); else c.moveTo(p[0], p[1]); }); c.closePath(); c.fill(); }
  function ellipse(c, x, y, rx, ry) { c.beginPath(); c.ellipse(x, y, rx, ry, 0, 0, 7); c.fill(); }

  function graine(n) { var x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); }
  function peindreFond() {
    fond = calque();
    var c = fond.getContext("2d"), g = c.createLinearGradient(0, HORIZON - 20, 0, H), i;
    g.addColorStop(0, "#C7DAD0"); g.addColorStop(.5, "#E3EBE2"); g.addColorStop(1, "#F4F1E6");
    c.fillStyle = g; c.fillRect(0, HORIZON - 20, L, H);
    for (i = 0; i < 46; i += 1) {  // des congères : une ombre large, un liseré clair
      var x = graine(i) * L, y = HORIZON + 40 + graine(i + 50) * 480, w = 60 + graine(i + 90) * 130;
      c.fillStyle = "rgba(120,160,146,.16)"; ellipse(c, x, y + 5, w, 11);
      c.fillStyle = "rgba(255,255,255,.35)"; ellipse(c, x - 6, y, w * .9, 8);
    }
    c.strokeStyle = "rgba(255,255,255,.55)"; c.lineCap = "round"; c.lineWidth = 26;  // les chemins damés
    R.maisons.forEach(function (m, n) {
      c.beginPath(); c.moveTo(R.atelier[0], R.atelier[1] + 20);
      c.quadraticCurveTo((R.atelier[0] + m[0]) / 2 + (n % 2 ? 46 : -46), (R.atelier[1] + m[1]) / 2 + 24, m[0], m[1] + 18); c.stroke();
    });
    c.fillStyle = "#EFF4EE"; ellipse(c, ETANG.x, ETANG.y, ETANG.rx + 12, ETANG.ry + 9);
    g = c.createLinearGradient(ETANG.x - 100, ETANG.y - 50, ETANG.x + 100, ETANG.y + 50);
    g.addColorStop(0, "#7FB5A9"); g.addColorStop(.5, "#B8D9CF"); g.addColorStop(1, "#6FA598");
    c.fillStyle = g; ellipse(c, ETANG.x, ETANG.y, ETANG.rx, ETANG.ry);
    c.strokeStyle = "rgba(255,255,255,.65)"; c.lineWidth = 2;
    [[-62, -8, -18, -22], [-30, 16, 34, 2], [22, 26, 70, 12], [-84, 10, -56, 4]].forEach(function (t) {
      c.beginPath(); c.moveTo(ETANG.x + t[0], ETANG.y + t[1]); c.lineTo(ETANG.x + t[2], ETANG.y + t[3]); c.stroke();
    });
  }
  function tracer(ax, ay, bx, by) {
    var c = traces.getContext("2d"), d = loin(ax, ay, bx, by);
    if (d < .2) return;
    var nx = -(by - ay) / d * 7, ny = (bx - ax) / d * 5;
    c.strokeStyle = "rgba(92,140,124,.42)"; c.lineWidth = 2.2;
    [1, -1].forEach(function (s) { c.beginPath(); c.moveTo(ax + nx * s, ay + 8 + ny * s); c.lineTo(bx + nx * s, by + 8 + ny * s); c.stroke(); });
  }
  function ciel(k) {
    var aube = Math.max(0, (k - .62) / .38), g = ctx.createLinearGradient(0, 0, 0, HORIZON + 10), i;
    g.addColorStop(0, melange("#061D16", "#4C7F79", aube)); g.addColorStop(1, melange("#12402F", "#F3C08C", aube));
    ctx.fillStyle = g; ctx.fillRect(0, 0, L, HORIZON);
    ctx.fillStyle = NEIGE;
    for (i = 0; i < 70; i += 1) { ctx.globalAlpha = (.25 + graine(i + 7) * .6) * (1 - aube); ctx.fillRect(graine(i) * L, graine(i + 300) * 92, 1.6, 1.6); }
    ctx.globalAlpha = 1;
    var mx = 90 + k * 1020, my = 78 - Math.sin(k * Math.PI) * 46;  // la lune traverse la nuit : c'est l'horloge
    ctx.globalAlpha = 1 - aube * .75;
    g = ctx.createRadialGradient(mx, my, 4, mx, my, 62); g.addColorStop(0, "rgba(243,212,140,.5)"); g.addColorStop(1, "rgba(243,212,140,0)");
    ctx.fillStyle = g; ctx.fillRect(mx - 62, my - 62, 124, 124);
    ctx.fillStyle = ORPALE; ellipse(ctx, mx, my, 19, 19);
    ctx.fillStyle = "rgba(154,110,28,.25)"; ellipse(ctx, mx - 6, my - 3, 4, 4); ellipse(ctx, mx + 5, my + 6, 3, 3); ellipse(ctx, mx + 6, my - 7, 2, 2);
    ctx.globalAlpha = 1;
    ctx.fillStyle = melange("#17473A", "#86A897", aube);
    ctx.beginPath(); ctx.moveTo(0, HORIZON + 10);
    [[0, 84], [130, 52], [250, 92], [390, 62], [540, 98], [700, 58], [840, 94], [985, 50], [1110, 88], [1200, 66]].forEach(function (p) { ctx.lineTo(p[0], p[1]); });
    ctx.lineTo(L, HORIZON + 8);
    for (i = L; i >= 0; i -= 20) ctx.lineTo(i, HORIZON + 10 + Math.sin(i / 83) * 6 + Math.sin(i / 37) * 3);  // la neige monte au pied des collines
    ctx.closePath(); ctx.fill();
  }
  function melange(a, b, k) {
    function lire(x) { return [1, 3, 5].map(function (i) { return parseInt(x.substr(i, 2), 16); }); }
    var p = lire(a), q = lire(b);
    return "rgb(" + p.map(function (v, i) { return Math.round(entre(v, q[i], k)); }).join(",") + ")";
  }
  function lueur(x, y, r, force, c) {
    var g = ctx.createRadialGradient(x, y, 2, x, y, r);
    g.addColorStop(0, "rgba(" + (c || "255,206,120") + "," + force + ")"); g.addColorStop(1, "rgba(" + (c || "255,206,120") + ",0)");
    ctx.fillStyle = g; ctx.fillRect(x - r, y - r, r * 2, r * 2);
  }
  function sapin(x, y, e) {
    ctx.fillStyle = "rgba(10,42,31,.28)"; ellipse(ctx, x + 6, y + 2, 22 * e, 6 * e);
    ctx.fillStyle = "#5A3A22"; ctx.fillRect(x - 3 * e, y - 8 * e, 6 * e, 9 * e);
    [[26, -6, 30], [21, -24, 26], [15, -40, 22]].forEach(function (b, n) {
      var by = y + b[1] * e, w = b[0] * e, h = b[2] * e;
      ctx.fillStyle = n % 2 ? "#1F5F46" : "#1A523C"; forme(ctx, [[x - w, by], [x, by - h], [x + w, by]]);
      ctx.fillStyle = "rgba(251,247,239,.88)"; forme(ctx, [[x - w * .5, by - h * .5], [x, by - h], [x + w * .42, by - h * .58], [x + w * .12, by - h * .46], [x - w * .12, by - h * .56]]);
    });
  }
  function fenetre(x, y, w, h, vive) {
    ctx.fillStyle = vive ? "#FFD98A" : "#33503F"; rond(ctx, x, y, w, h, 2); ctx.fill();
    ctx.fillStyle = "rgba(60,36,18,.7)"; ctx.fillRect(x + w / 2 - .7, y, 1.4, h); ctx.fillRect(x, y + h / 2 - .7, w, 1.4);
  }
  function toit(x, y, w, h) {
    ctx.fillStyle = "#5C3426"; forme(ctx, [[x - w, y + 3], [x, y - h], [x + w, y + 3]]);
    ctx.fillStyle = NEIGE; ctx.beginPath(); ctx.moveTo(x - w - 3, y + 1); ctx.lineTo(x, y - h - 6); ctx.lineTo(x + w + 3, y + 1);
    ctx.quadraticCurveTo(x + w - 5, y + 6, x + w - 10, y - 2); ctx.quadraticCurveTo(x + w * .5, y - h * .3, x + w * .34, y - h * .42);
    ctx.quadraticCurveTo(x + w * .1, y - h * .42, x, y - h * .62); ctx.quadraticCurveTo(x - w * .15, y - h * .38, x - w * .4, y - h * .4);
    ctx.quadraticCurveTo(x - w * .6, y - h * .1, x - w + 9, y - 2); ctx.quadraticCurveTo(x - w + 3, y + 6, x - w - 3, y + 1); ctx.fill();
  }
  function maison(i, t) {
    var x = R.maisons[i][0], y = R.maisons[i][1], v = S && !S.finie ? S.voeux[i] : null, vive = !!v;
    var w = i === 8 ? 40 : i === 2 ? 36 : 31, h = i === 2 ? 46 : 36;
    ctx.fillStyle = "rgba(10,42,31,.3)"; ellipse(ctx, x + 6, y + 2, w + 12, 9);
    if (i === 9) {  // le phare
      ctx.fillStyle = MURS[9]; forme(ctx, [[x - 17, y], [x - 11, y - 62], [x + 11, y - 62], [x + 17, y]]);
      ctx.fillStyle = HOUX; forme(ctx, [[x - 15.4, y - 16], [x - 13.8, y - 33], [x + 13.8, y - 33], [x + 15.4, y - 16]]);
      fenetre(x - 10, y - 78, 20, 16, vive); ctx.fillStyle = "#5C3426"; ctx.fillRect(x - 15, y - 63, 30, 4); toit(x, y - 78, 15, 12);
      ctx.fillStyle = "#4A2C1A"; rond(ctx, x - 6, y - 14, 12, 14, [6, 6, 0, 0]); ctx.fill();
      return;
    }
    ctx.fillStyle = "#6B3A2C"; ctx.fillRect(x + w * .45, y - h - 26, 9, 22); ctx.fillStyle = NEIGE; rond(ctx, x + w * .45 - 2, y - h - 29, 13, 5, 2); ctx.fill();
    ctx.fillStyle = MURS[i]; rond(ctx, x - w, y - h, w * 2, h, 2); ctx.fill();
    ctx.fillStyle = "rgba(10,20,16,.16)"; ctx.fillRect(x + w * .35, y - h, w * .65, h);
    toit(x, y - h, w + 5, 27);
    ctx.fillStyle = "#4A2C1A"; rond(ctx, x - 7, y - 21, 14, 21, [7, 7, 0, 0]); ctx.fill();
    ctx.fillStyle = OR; ellipse(ctx, x + 3.5, y - 10, 1.4, 1.4);
    fenetre(x - w + 6, y - h + 11, 13, 13, vive); fenetre(x + w - 19, y - h + 11, 13, 13, vive);
    if (i === 0) {  // les ailes du moulin
      ctx.save(); ctx.translate(x, y - h - 12); ctx.rotate(S && !S.calme ? t / 2600 : .4); ctx.strokeStyle = "#E7DCC6"; ctx.lineWidth = 5;
      for (var k = 0; k < 4; k += 1) { ctx.rotate(Math.PI / 2); ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -32); ctx.stroke(); }
      ctx.fillStyle = "#5C3426"; ellipse(ctx, 0, 0, 4, 4); ctx.restore();
    } else if (i === 1) {  // la cloche de l'école
      ctx.fillStyle = "#5C3426"; ctx.fillRect(x - 8, y - h - 42, 3, 16); ctx.fillRect(x + 5, y - h - 42, 3, 16); toit(x, y - h - 42, 11, 9);
      ctx.fillStyle = OR; ellipse(ctx, x, y - h - 34, 4.5, 5);
    } else if (i === 2) {  // le drapeau de la mairie
      ctx.fillStyle = "#5C3426"; ctx.fillRect(x - 1, y - h - 56, 2, 26); ctx.fillStyle = HOUX; forme(ctx, [[x + 1, y - h - 56], [x + 19, y - h - 51], [x + 1, y - h - 45]]);
    } else if (i === 4) {  // l'horloge de la gare
      ctx.fillStyle = NEIGE; ellipse(ctx, x, y - h - 6, 8, 8); ctx.strokeStyle = ENCRE; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.moveTo(x, y - h - 11); ctx.lineTo(x, y - h - 6); ctx.lineTo(x + 4, y - h - 4); ctx.stroke();
    }
    if (vive && S && !S.calme) {  // la fumée de qui attend
      for (var f = 0; f < 3; f += 1) {
        var q = (t / 2400 + f / 3) % 1;
        ctx.fillStyle = "rgba(251,247,239," + (.34 * (1 - q)) + ")"; ellipse(ctx, x + w * .45 + 4 + Math.sin(q * 5 + f) * 6, y - h - 32 - q * 34, 4 + q * 7, 4 + q * 6);
      }
    }
  }
  function atelier() {
    var x = R.atelier[0], y = R.atelier[1], i;
    ctx.fillStyle = "rgba(10,42,31,.32)"; ellipse(ctx, x + 6, y + 8, 66, 13);
    ctx.fillStyle = HOUX; rond(ctx, x - 50, y - 44, 100, 50, 3); ctx.fill();
    ctx.fillStyle = "rgba(10,20,16,.14)"; for (i = 0; i < 5; i += 1) ctx.fillRect(x - 50, y - 36 + i * 9, 100, 1.4);
    toit(x, y - 44, 60, 40);
    ctx.fillStyle = "#FFD98A"; rond(ctx, x - 17, y - 32, 34, 38, [17, 17, 0, 0]); ctx.fill();
    ctx.fillStyle = "#8A5A36"; ctx.fillRect(x - 1, y - 32, 2, 38);
    fenetre(x - 42, y - 30, 17, 16, true); fenetre(x + 25, y - 30, 17, 16, true);
    ctx.save(); ctx.translate(x, y - 62); etoile(ctx, 10, ORPALE); ctx.restore();
    for (i = 0; i < 9; i += 1) { var gx = x - 48 + i * 12, gy = y - 41 + Math.sin(i / 8 * Math.PI) * 7; ctx.fillStyle = [ORPALE, "#4FBF8A", NEIGE][i % 3]; ellipse(ctx, gx, gy, 2.8, 3.4); }
    paquet(ctx, x - 62, y + 2, 20, 0); paquet(ctx, x + 60, y + 3, 18, 2); paquet(ctx, x + 73, y + 8, 14, 1);
  }
  function etoile(c, r, teinte) {
    c.fillStyle = teinte; c.beginPath();
    for (var i = 0; i < 10; i += 1) { var q = i % 2 ? r * .45 : r, a = -Math.PI / 2 + i * Math.PI / 5; c.lineTo(Math.cos(a) * q, Math.sin(a) * q); }
    c.closePath(); c.fill();
  }
  function paquet(c, x, y, e, n) {  // une couleur et un signe : étoile, cœur, sapin
    var k = e / 2, d = TEINTES[n];
    c.save(); c.translate(x, y - k);
    c.fillStyle = d[1]; rond(c, -k, -k, e, e, e * .12); c.fill();
    c.fillStyle = d[0]; rond(c, -k, -k, e, e * .86, e * .12); c.fill();
    c.fillStyle = d[2];
    if (n === 0) { c.translate(0, -k * .12); etoile(c, k * .68, d[2]); }
    else if (n === 1) {
      c.beginPath(); c.moveTo(0, k * .5); c.bezierCurveTo(-k * 1.1, -k * .15, -k * .5, -k * .9, 0, -k * .32); c.bezierCurveTo(k * .5, -k * .9, k * 1.1, -k * .15, 0, k * .5); c.fill();
    } else forme(c, [[0, -k * .78], [k * .55, 0], [k * .24, 0], [k * .62, k * .48], [-k * .62, k * .48], [-k * .24, 0], [-k * .55, 0]]);
    c.restore();
  }
  function etiquette(i) {  // ce que la maison attend, et ce qu'il reste de sa bougie
    var v = S.voeux[i];
    if (!v) return;
    var x = R.maisons[i][0], y = Math.max(4, R.maisons[i][1] - (i === 9 ? 148 : i === 2 ? 148 : i === 1 ? 138 : 118)), k = reste(v), prete = S.charge.indexOf(v.couleur) >= 0;
    ctx.fillStyle = "rgba(6,24,18,.4)"; rond(ctx, x - 31, y + 3, 64, 44, 9); ctx.fill();
    ctx.fillStyle = k < .28 ? "#F8D9CF" : NEIGE; rond(ctx, x - 32, y, 64, 44, 9); ctx.fill();
    forme(ctx, [[x - 7, y + 43], [x + 7, y + 43], [x, y + 52]]);
    if (prete) { ctx.strokeStyle = OR; ctx.lineWidth = 3; rond(ctx, x - 32, y, 64, 44, 9); ctx.stroke(); }
    paquet(ctx, x - 11, y + 36, 29, v.couleur);
    var haut = 4 + 23 * k;
    ctx.fillStyle = "#D8CCB2"; rond(ctx, x + 11, y + 35, 18, 4, 2); ctx.fill();
    ctx.fillStyle = k < .28 ? HOUX : "#C9A45A"; rond(ctx, x + 16, y + 35 - haut, 8, haut, 2); ctx.fill();
    ctx.fillStyle = "#F0902E"; ctx.beginPath(); ctx.moveTo(x + 20, y + 35 - haut - 9); ctx.quadraticCurveTo(x + 25, y + 35 - haut - 2, x + 20, y + 35 - haut); ctx.quadraticCurveTo(x + 15, y + 35 - haut - 2, x + 20, y + 35 - haut - 9); ctx.fill();
  }
  function luge() {
    var x = S.x, y = S.y, sens = Math.cos(S.cap) < -.05 ? -1 : 1, pente = Math.max(-.3, Math.min(.3, Math.sin(S.cap) * .35 * sens));
    ctx.save(); ctx.translate(x, y); ctx.scale(sens, 1); ctx.rotate(pente * sens * sens);
    ctx.fillStyle = "rgba(10,42,31,.32)"; ellipse(ctx, 0, 10, 26, 6);
    ctx.strokeStyle = "#6B3F1E"; ctx.lineWidth = 3; ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(-22, 9); ctx.lineTo(18, 9); ctx.quadraticCurveTo(28, 8, 26, -2); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(-12, 9); ctx.lineTo(-12, 2); ctx.moveTo(10, 9); ctx.lineTo(10, 2); ctx.stroke();
    ctx.fillStyle = HOUX; rond(ctx, -20, -3, 40, 7, 3); ctx.fill(); ctx.fillStyle = OR; ctx.fillRect(-20, 2, 40, 2);
    ctx.fillStyle = "#2F7A5A"; rond(ctx, -10, -20, 18, 19, [8, 8, 3, 3]); ctx.fill();  // le livreur : manteau, écharpe, bonnet
    ctx.fillStyle = OR; rond(ctx, -10, -21, 18, 5, 2); ctx.fill(); ctx.fillRect(-15, -20, 6, 4);
    ctx.fillStyle = "#F0C9A2"; ellipse(ctx, 1, -28, 8, 8);
    ctx.fillStyle = ENCRE; ellipse(ctx, 5, -29, 1.2, 1.5);
    ctx.fillStyle = HOUX; ctx.beginPath(); ctx.moveTo(-8, -30); ctx.quadraticCurveTo(0, -46, 8, -32); ctx.closePath(); ctx.fill();
    ctx.fillStyle = NEIGE; rond(ctx, -9, -34, 19, 5, 2.5); ctx.fill(); ellipse(ctx, -3, -42, 3.6, 3.6);
    ctx.strokeStyle = "#6B3F1E"; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(20, -2); ctx.lineTo(20, -18); ctx.stroke();  // la lanterne
    ctx.fillStyle = "#FFD98A"; rond(ctx, 16, -18, 8, 10, 3); ctx.fill();
    ctx.restore();
  }
  function wagon(i) {
    var p = derriere(i), x = p[0], y = p[1];
    ctx.fillStyle = "rgba(10,42,31,.28)"; ellipse(ctx, x, y + 10, 15, 4);
    ctx.strokeStyle = "#6B3F1E"; ctx.lineWidth = 2.4; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(x - 14, y + 9); ctx.lineTo(x + 14, y + 9); ctx.stroke();
    paquet(ctx, x, y + 7, 22, S.charge[i]);
  }
  function renard(f) {
    ctx.save(); ctx.translate(f.x, f.y); ctx.scale(f.cap < 0 ? -1 : 1, 1);
    ctx.fillStyle = "rgba(10,42,31,.28)"; ellipse(ctx, 0, 9, 20, 4);
    ctx.fillStyle = "#C8692B"; ctx.beginPath(); ctx.moveTo(-12, 2); ctx.quadraticCurveTo(-34, -2, -30, -18); ctx.quadraticCurveTo(-20, -10, -8, -5); ctx.fill();
    ctx.fillStyle = NEIGE; ellipse(ctx, -29, -14, 4, 5);
    ctx.fillStyle = "#C8692B"; ellipse(ctx, 0, -2, 15, 8); ctx.fillRect(-9, 2, 4, 8); ctx.fillRect(7, 2, 4, 8);
    forme(ctx, [[8, -14], [12, -24], [17, -15]]); forme(ctx, [[15, -15], [21, -23], [23, -13]]);
    forme(ctx, [[8, -14], [23, -14], [31, -5], [14, -2]]); ctx.fillStyle = NEIGE; forme(ctx, [[14, -3], [31, -5], [20, -8]]);
    ctx.fillStyle = ENCRE; ellipse(ctx, 30, -5, 2, 2); ellipse(ctx, 19, -11, 1.4, 1.6);
    if (f.butin >= 0) paquet(ctx, 32, 6, 17, f.butin);
    ctx.restore();
  }
  function dessiner() {
    if (!fond) return;
    var t = S ? S.t : 0, k = S ? t / DUREE : .22, aube = Math.max(0, (k - .62) / .38), choses = [];
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.drawImage(fond, 0, 0, L, H);
    if (traces) ctx.drawImage(traces, 0, 0, L, H);
    ctx.fillStyle = "rgba(10,62,57," + entre(.7, .06, aube) + ")"; ctx.fillRect(0, HORIZON - 20, L, H);
    if (aube > 0) { ctx.fillStyle = "rgba(243,176,120," + .2 * aube + ")"; ctx.fillRect(0, HORIZON - 20, L, H); }
    ciel(k);
    var nuit = 1 - aube * .8;
    lueur(R.atelier[0], R.atelier[1] + 10, 150, .55 * nuit);
    R.maisons.forEach(function (m, i) { lueur(m[0], m[1], S && S.voeux[i] && !S.finie ? 105 : 62, (S && S.voeux[i] && !S.finie ? .55 : .16) * nuit); });
    SAPINS.forEach(function (a) { choses.push([a[1], function () { sapin(a[0], a[1], a[2]); }]); });
    R.maisons.forEach(function (m, i) { choses.push([m[1], function () { maison(i, t); }]); });
    choses.push([R.atelier[1] + 4, atelier]);
    if (S) {
      lueur(S.x, S.y - 4, 120, .5 * nuit);
      choses.push([S.y + 8, luge]);
      S.charge.forEach(function (_c, i) { choses.push([derriere(i)[1] + 7, function () { wagon(i); }]); });
      S.renards.forEach(function (f) { choses.push([f.y + 8, function () { renard(f); }]); });
      if (S.charge.length && S.chemin.length) {  // la corde
        ctx.strokeStyle = "rgba(107,63,30,.8)"; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(S.x, S.y + 6);
        for (var j = 0; j < Math.min(S.chemin.length, 9 * S.charge.length + 1); j += 3) ctx.lineTo(S.chemin[j][0], S.chemin[j][1] + 6);
        ctx.stroke();
      }
    }
    choses.sort(function (a, b) { return a[0] - b[0]; }).forEach(function (c) { c[1](); });
    if (S && !S.finie) R.maisons.forEach(function (_m, i) { etiquette(i); });
    if (S && !S.calme) {
      ctx.fillStyle = NEIGE;
      flocons.forEach(function (f) {
        if (!S.arret) { f.y += f.v; f.x += Math.sin(t / 900 + f.d) * .4 + (t > 48000 ? Math.sin((t / 1000 - 48) * .9) * 2.4 : 0); if (f.y > H) f.y = -4; f.x = (f.x + L) % L; }
        ctx.globalAlpha = .5 * (1 - aube * .6); ellipse(ctx, f.x, f.y, f.r, f.r);
      });
      ctx.globalAlpha = 1;
    }
    if (S) {
      ctx.textAlign = "center"; ctx.font = "800 26px Fraunces, Georgia, serif"; ctx.lineJoin = "round";
      S.mots.forEach(function (m) {
        ctx.globalAlpha = Math.min(1, m.vie * 2); ctx.strokeStyle = NUIT; ctx.lineWidth = 5; ctx.strokeText(m.texte, m.x, m.y);
        ctx.fillStyle = m.or ? ORPALE : NEIGE; ctx.fillText(m.texte, m.x, m.y);
      });
      ctx.globalAlpha = 1;
    }
  }
  function vitrine() { traces = null; bordDessine(); un("score").textContent = "0"; un("heure").textContent = "23:00"; dessiner(); }

  // ------------------------------------------------------------------------------------------------------ les gestes

  var DIRECTIONS = { ArrowUp: 1, ArrowDown: 1, ArrowLeft: 1, ArrowRight: 1, KeyW: 1, KeyA: 1, KeyS: 1, KeyD: 1 };
  function champ(e) { return e && e.closest && e.closest("input, textarea, select, [contenteditable], dialog, .user-menu"); }
  window.addEventListener("keydown", function (ev) {
    if (!S || S.calme || S.finie || ev.ctrlKey || ev.metaKey || ev.altKey || champ(ev.target)) return;
    if (S.arret) { if (ev.key === "Escape") reprendre(); return; }
    if (DIRECTIONS[ev.code]) { touches[ev.code] = true; ev.preventDefault(); }
    else if ((ev.code === "Space" && !(ev.target.closest && ev.target.closest("button, a, summary"))) || ev.key === "Escape") { ev.preventDefault(); arreter(); }
  });
  window.addEventListener("keyup", function (ev) { delete touches[ev.code]; });
  function surToile(ev) { var b = toile.getBoundingClientRect(); return [(ev.clientX - b.left) * L / b.width, (ev.clientY - b.top) * H / b.height]; }
  toile.addEventListener("pointermove", function (ev) { if (S && !S.calme) viseur = surToile(ev); });
  toile.addEventListener("pointerdown", function (ev) {
    if (!S || S.finie) return;
    var p = surToile(ev);
    if (!S.calme) { viseur = p; return; }
    var choix = null;
    R.maisons.concat([R.atelier]).forEach(function (m, i) { if (loin(p[0], p[1], m[0], m[1] - 20) < 64) choix = i === NOMS.length ? -1 : i; });
    if (choix !== null) aller(choix);
  });
  window.addEventListener("blur", arreter);
  document.addEventListener("visibilitychange", function () { if (document.hidden) arreter(); });
  Array.prototype.forEach.call(page.querySelectorAll("[data-tournee-partir]"), function (b) {
    b.addEventListener("click", function () { partir(b.getAttribute("data-tournee-partir") === "calme"); });
  });
  pause.addEventListener("click", arreter);
  un("reprendre").addEventListener("click", reprendre);
  un("quitter").addEventListener("click", accueil);
  un("rejouer").addEventListener("click", function () { partir(dernierMode); });
  un("accueil").addEventListener("click", accueil);

  if (sobre) {  // moins d'animations demandées : la version calme, seule
    var vive = page.querySelector('[data-tournee-partir="vive"]'), calme = page.querySelector('[data-tournee-partir="calme"]');
    vive.hidden = true; un("vive").hidden = true; un("accueil").hidden = true;
    calme.className = "btn tournee-partir"; calme.textContent = T.partir;
  }
  dpr = Math.min(window.devicePixelRatio || 1, 2);
  toile.width = L * dpr; toile.height = H * dpr;
  for (var n = 0; n < 70; n += 1) flocons.push({ x: Math.random() * L, y: Math.random() * H, r: .8 + Math.random() * 1.8, v: .5 + Math.random() * .9, d: Math.random() * 6 });
  peindreFond();
  vitrine();
})();
