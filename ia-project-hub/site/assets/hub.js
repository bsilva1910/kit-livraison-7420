/* Les adresses des livrables (le menu Projets est refermé par theme.js, du kit).

   Adresses : réglées projet par projet (onglet Réglages), quatre liens par projet : Proto (le prototype), Dev, UAT et Prod
   (l'implémentation sur le serveur de dev, de recette et en production ; Prod s'appelait Int (Prod) du 16 au
   21/10/2026). Servie
   par l'application (16/10/2026), la page arrive avec les adresses de la base, les mêmes pour tout le monde sur ce serveur,
   et le formulaire part au serveur : <main class="page" data-adresses="serveur"> le dit, et ce script ne touche à rien.
   Ouverte depuis un dossier, sans l'application, la page garde les adresses dans le navigateur (localStorage) comme
   avant : une ancienne valeur (int, du 16 au 21/10/2026 ; dev / prod par livrable, avant le 16/10/2026 ; une seule
   adresse par livrable, avant le 25/09/2026) est relue comme Proto, Dev ou Prod. Un environnement décoché (case Actif,
   22/10/2026) est dans la liste off de son livrable : son lien est caché. */
(function () {
  var CLE = "hub-adresses";
  var SERVEUR = !!document.querySelector("main.page[data-adresses]");

  function lire() {
    var brut;
    try { brut = JSON.parse(localStorage.getItem(CLE) || "{}") || {}; } catch (e) { brut = {}; }
    var valeurs = {};
    Object.keys(brut).forEach(function (depot) {
      var v = brut[depot];
      valeurs[depot] = typeof v === "string" ? { dev: v } : (v && typeof v === "object" ? v : {});
    });
    return valeurs;
  }

  // L'adresse gardée pour un lien : une ancienne valeur dev d'un prototype vaut Proto, une ancienne int vaut Prod. Un
  // prototype qui a son propre lien Dev (projet sans implémentation, 22/10/2026) garde sa valeur dev pour Dev.
  function aSonDev(depot) {
    return !!document.querySelector('[data-adresse="' + depot + '"][data-env="dev"]');
  }

  function adresse(valeurs, depot, env) {
    var v = valeurs[depot] || {};
    return v[env] || (env === "proto" && !aSonDev(depot) ? v.dev : env === "prod" ? v["int"] : undefined);
  }

  function ecrire(valeurs) {
    try { localStorage.setItem(CLE, JSON.stringify(valeurs)); return true; } catch (e) { return false; }
  }

  function eteint(valeurs, depot, env) {
    var off = (valeurs[depot] || {}).off;
    return !!off && off.indexOf(env) >= 0;
  }

  function afficher(url) {
    return url.replace(/^https?:\/\//, "").replace(/\/$/, "");
  }

  function appliquer() {
    var valeurs = lire();
    var liens = document.querySelectorAll("a[data-adresse][data-env]");
    for (var i = 0; i < liens.length; i++) {
      var url = adresse(valeurs, liens[i].getAttribute("data-adresse"), liens[i].getAttribute("data-env"));
      if (eteint(valeurs, liens[i].getAttribute("data-adresse"), liens[i].getAttribute("data-env"))) {
        liens[i].hidden = true;
      } else if (url) {
        liens[i].href = url;
        if (!liens[i].hasAttribute("data-garder-texte")) liens[i].textContent = afficher(url);  // libellé gardé : Proto, Dev, badges
        liens[i].classList.remove("muted");
        liens[i].hidden = false;  // UAT et Prod : cachés tant que leur adresse n'est pas réglée
      }
    }
  }

  // Les messages de l'onglet Réglages, dans la langue de la page (site/ en français, site/en/ en anglais).
  var MESSAGES = {
    fr: { ok: "Enregistré.", defaut: "Adresses par défaut rétablies.", refus: "Ce navigateur refuse d'enregistrer." },
    en: { ok: "Saved.", defaut: "Default addresses restored.", refus: "This browser refuses to save." }
  };

  function message(cle) {
    return (MESSAGES[document.documentElement.lang] || MESSAGES.fr)[cle];
  }

  function reglages() {
    var form = document.getElementById("reglages");
    if (!form) return;
    var champs = form.querySelectorAll("input[data-adresse][data-env]");
    var etat = document.getElementById("etat");
    var valeurs = lire();
    for (var i = 0; i < champs.length; i++) {
      var v = adresse(valeurs, champs[i].getAttribute("data-adresse"), champs[i].getAttribute("data-env"));
      if (v) champs[i].value = v;
    }
    var cases = form.querySelectorAll("input[data-depot][data-env-actif]");
    for (var j = 0; j < cases.length; j++) {
      cases[j].checked = !eteint(valeurs, cases[j].getAttribute("data-depot"), cases[j].getAttribute("data-env-actif"));
    }
    // Ce formulaire ne porte que les livrables de ce projet : les réglages des autres projets restent tels quels.
    function enregistrer(parDefaut) {
      var toutes = lire();
      for (var i = 0; i < champs.length; i++) {
        var depot = champs[i].getAttribute("data-adresse"), env = champs[i].getAttribute("data-env");
        if (parDefaut) champs[i].value = champs[i].getAttribute("data-defaut");
        var v = champs[i].value.trim();
        toutes[depot] = toutes[depot] || {};
        if (env === "prod" || (env === "proto" && !aSonDev(depot))) delete toutes[depot][env === "proto" ? "dev" : "int"];  // l'ancienne clé, relue jusqu'ici
        if (v && v !== champs[i].getAttribute("data-defaut")) toutes[depot][env] = v; else delete toutes[depot][env];
        if (!Object.keys(toutes[depot]).length) delete toutes[depot];
      }
      for (var j = 0; j < cases.length; j++) {
        var livrable = cases[j].getAttribute("data-depot"), off = [];
        (toutes[livrable] && toutes[livrable].off || []).forEach(function (x) { off.push(x); });
        off = off.filter(function (x) { return x !== cases[j].getAttribute("data-env-actif"); });
        if (!cases[j].checked) off.push(cases[j].getAttribute("data-env-actif"));
        toutes[livrable] = toutes[livrable] || {};
        if (off.length) toutes[livrable].off = off; else delete toutes[livrable].off;
        if (!Object.keys(toutes[livrable]).length) delete toutes[livrable];
      }
      return ecrire(toutes);
    }
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      etat.textContent = message(enregistrer(false) ? "ok" : "refus");
    });
  }

  // Une exigence désignée par l'adresse (#EX-012, lien d'une livraison) : si la grille la cache (filtre, groupe replié),
  // on efface les filtres puis on déplie son groupe ; elle vient à l'écran.
  function exigenceVisee() {
    var cible = /^#(EX-\d{3}|EXPO-\d+)$/.test(location.hash) && document.getElementById(location.hash.slice(1));
    if (!cible) return;
    for (var n = cible.parentNode; n; n = n.parentNode) if (n.tagName === "DETAILS") n.open = true;
    var table = cible.closest("table");
    if (cible.hidden && table) {
      var effacer = document.querySelector("[data-datagrid-clear='" + table.id + "']");
      if (effacer && !effacer.disabled) effacer.click();
    }
    if (cible.hidden) {
      for (var r = cible.previousElementSibling; r; r = r.previousElementSibling) {
        if (r.classList.contains("datagrid-group-row")) {
          var bascule = r.querySelector(".datagrid-group-toggle");
          if (bascule) bascule.click();
          break;
        }
      }
    }
    cible.scrollIntoView({ block: "center" });
  }

  // La grille des exigences (atelier du 21/10/2026) : regroupée par persona tant que l'onglet n'a rien choisi d'autre
  // (data-groupe-defaut), et « Tout déplier » / « Tout replier » sur ses groupes.
  // data-filtre-defaut ({colonne: [valeurs]}, les exigences annulées laissées de côté, 03/12/2026) : le premier état de la
  // grille dans l'onglet, posé avant que le kit ne la dresse (hub.js passe avant DOMContentLoaded) ; ensuite, celui gardé.
  function filtresDefaut() {
    Array.prototype.forEach.call(document.querySelectorAll("table[data-filtre-defaut]"), function (table) {
      var cle = "grid:" + location.pathname + ":" + table.id, filtres = {};
      try {
        if (sessionStorage.getItem(cle)) return;
        var lus = JSON.parse(table.getAttribute("data-filtre-defaut"));
        Object.keys(lus).forEach(function (col) { filtres[col] = { list: lus[col] }; });
        var groupe = table.getAttribute("data-groupe-defaut");
        sessionStorage.setItem(cle, JSON.stringify({ sorts: [], filters: filtres, group: groupe ? +groupe : -1, folded: [] }));
        sessionStorage.setItem("hub-groupe:" + location.pathname + ":" + table.id, "1");
      } catch (e) { /* sans stockage : la grille montre tout */ }
    });
  }
  filtresDefaut();
  function grilles() {
    var tables = document.querySelectorAll("table[data-groupe-defaut]");
    for (var i = 0; i < tables.length; i++) {
      // la grille garde son état dès qu'elle s'affiche : le regroupement d'emblée se pose une fois par onglet
      var cle = "hub-groupe:" + location.pathname + ":" + tables[i].id, pose = null;
      try { pose = sessionStorage.getItem(cle); sessionStorage.setItem(cle, "1"); } catch (e) { pose = null; }
      var choix = document.querySelector("[data-datagrid-group='" + tables[i].id + "']");
      if (!pose && choix && !choix.value) {
        choix.value = tables[i].getAttribute("data-groupe-defaut");
        choix.dispatchEvent(new Event("change"));
      }
    }
  }
  document.addEventListener("click", function (ev) {
    var bouton = ev.target.closest && ev.target.closest("button[data-replier]");
    if (!bouton) return;
    var table = document.getElementById(bouton.getAttribute("data-replier"));
    if (!table) return;
    var replier = bouton.value === "1";
    var bascules = table.querySelectorAll(".datagrid-group-toggle");
    for (var i = 0; i < bascules.length; i++) {
      if ((bascules[i].getAttribute("aria-expanded") === "true") === replier) bascules[i].click();
    }
  });

  // Les plus récentes d'abord (Bruno, 02/11/2026) : sans regroupement, triées sur la colonne Ajoutée le, descendante.
  // Le tri du kit passe par un clic sur le titre : croissant, décroissant, aucun.
  document.addEventListener("click", function (ev) {
    var bouton = ev.target.closest && ev.target.closest("button[data-recentes]");
    if (!bouton) return;
    var id = bouton.getAttribute("data-recentes"), table = document.getElementById(id);
    var titre = table && table.querySelector(".datagrid-col[data-col='" + bouton.getAttribute("data-col") + "']");
    if (!titre) return;
    var choix = document.querySelector("[data-datagrid-group='" + id + "']");
    if (choix && choix.value) {
      choix.value = "";
      choix.dispatchEvent(new Event("change"));
    }
    var th = titre.closest("th");
    for (var i = 0; i < 3 && th.getAttribute("aria-sort") !== "descending"; i++) th.click();
  });

  // La saisie d'une exigence (atelier du 21/10/2026) : des listes seulement. Les écrans proposés sont ceux des personas
  // cochés, les sous-écrans ceux de l'écran choisi (plusieurs possibles) ; à côté s'affichent les exigences du même
  // persona et du même écran.
  function saisie() {
    var form = document.querySelector("form.exig-form");
    var donnees = document.getElementById("exig-ecrans-json");
    if (!form || !donnees) return;
    var lu = {};
    try { lu = JSON.parse(donnees.textContent || "{}"); } catch (e) { lu = {}; }
    var parPersona = lu.ecrans || {}, parEcran = lu.sous || {};
    var ecran = form.querySelector("select[name=fonction]"), sous = form.querySelector("[data-sous-ecrans]");
    var sousVide = form.querySelector("[data-sous-ecrans-vide]");
    var voisines = document.querySelectorAll("[data-voisines] li"), vide = document.querySelector("[data-voisines-vide]");
    function personas() {
      var cochees = form.querySelectorAll("input[name=persona]:checked"), out = [];
      for (var i = 0; i < cochees.length; i++) out.push(cochees[i].value);
      return out;
    }
    function ajouter(liste, x) { if (liste.indexOf(x) < 0) liste.push(x); }
    function ecrans(choisis) {
      var out = [];
      (choisis.length ? choisis : Object.keys(parPersona)).forEach(function (p) {
        (parPersona[p] || []).forEach(function (e) { ajouter(out, e); });
      });
      return out;
    }
    function sousEcrans() {
      var cochees = sous.querySelectorAll("input[name=ecran]:checked"), gardees = [];
      for (var i = 0; i < cochees.length; i++) gardees.push(cochees[i].value);
      var liste = (parEcran[ecran.value] || []).slice();
      gardees.forEach(function (x) { ajouter(liste, x); });  // un sous-écran coché ne disparaît pas sous la main
      sous.innerHTML = "";
      liste.forEach(function (x) {
        var label = document.createElement("label"), boite = document.createElement("input");
        boite.type = "checkbox"; boite.name = "ecran"; boite.value = x; boite.checked = gardees.indexOf(x) >= 0;
        label.appendChild(boite); label.appendChild(document.createTextNode(" " + x)); sous.appendChild(label);
      });
      if (sousVide) sousVide.hidden = liste.length > 0;
    }
    function listeEcrans(choisis) {
      var garde = ecran.value, offerts = ecrans(choisis);
      if (garde) ajouter(offerts, garde);
      while (ecran.options.length > 1) ecran.remove(1);
      offerts.forEach(function (e) { var o = document.createElement("option"); o.value = e; o.textContent = e; ecran.appendChild(o); });
      ecran.value = garde;
    }
    function voisinage(choisis) {
      var vu = 0, coches = [], boites = sous.querySelectorAll("input[name=ecran]:checked");
      for (var j = 0; j < boites.length; j++) coches.push(boites[j].value);
      for (var i = 0; i < voisines.length; i++) {
        // ses personas, joints par « , » : un libellé qui porte lui-même des virgules se cherche entier
        var li = voisines[i], siens = ", " + li.getAttribute("data-persona") + ", ";
        // avec des sous-écrans cochés : celles qui en partagent un, et celles de tout l'écran (sans sous-écran, « toutes »,
        // ou une adresse, qui n'est pas un sous-écran)
        var leurs = (li.getAttribute("data-sous") || "").split(",").map(function (x) { return x.trim(); })
          .filter(function (x) { return x && x.charAt(0) !== "/"; });
        var partout = !leurs.length || leurs.indexOf("toutes") >= 0;
        var montre = choisis.length > 0 && choisis.some(function (p) { return siens.indexOf(", " + p + ", ") >= 0; }) &&
          (!ecran.value || li.getAttribute("data-ecran") === ecran.value) &&
          (!coches.length || partout || coches.some(function (x) { return leurs.indexOf(x) >= 0; }));
        li.hidden = !montre;
        if (montre) vu += 1;
      }
      if (vide) vide.hidden = vu > 0;
    }
    form.addEventListener("change", function (ev) {
      var choisis = personas();
      if (ev.target.name === "persona") listeEcrans(choisis);
      if (ev.target.name === "persona" || ev.target === ecran) sousEcrans();
      voisinage(choisis);
    });
    voisinage(personas());
  }

  // Le mini-éditeur des champs d'une exigence (Bruno, 03/11/2026) : gras, italique, listes. Ce qui part reste le textarea,
  // en Markdown léger (exigences.py le dessine partout où l'exigence se lit) ; il n'est récrit qu'à la première frappe, un
  // champ qu'on n'a pas touché reste à la lettre près celui du dépôt.
  var BLOCS = /^(DIV|P|UL|OL|LI|H[1-6]|TR|BLOCKQUOTE|PRE|SECTION|ARTICLE|TABLE|TBODY)$/;

  function enMarkdown(zone) {
    var lignes = [""], fermeture = "";
    function saut() { if (lignes[lignes.length - 1] !== "") lignes.push(""); fermeture = ""; }
    function texte(brut, gras, italique) {
      var t = brut.replace(/\u00a0/g, " ").replace(/[\r\n\t ]+/g, " ");
      if (lignes[lignes.length - 1] === "") t = t.replace(/^ /, "");
      var coeur = t.trim(), marques = (gras ? "**" : "") + (italique ? "*" : "");
      var i = lignes.length - 1;
      if (!coeur || !marques) { lignes[i] += t; if (t) fermeture = ""; return; }
      var avant = t.slice(0, t.indexOf(coeur)), apres = t.slice(t.indexOf(coeur) + coeur.length);
      // deux morceaux de même graisse côte à côte n'en font qu'un : **a****b** se lirait mal
      if (!avant && fermeture === marques) lignes[i] = lignes[i].slice(0, -marques.length);
      else lignes[i] += avant + marques;
      lignes[i] += coeur + marques + apres;
      fermeture = apres ? "" : marques;
    }
    function parcourir(parent, gras, italique) {
      Array.prototype.forEach.call(parent.childNodes, function (n) {
        if (n.nodeType === 3) { texte(n.nodeValue, gras, italique); return; }
        if (n.nodeType !== 1) return;
        var nom = n.tagName;
        if (nom === "BR") {
          // le <br> que le navigateur laisse au bout d'un bloc n'est pas une ligne de plus
          if (!(BLOCS.test(parent.tagName) && !n.nextSibling && n.previousSibling)) { lignes.push(""); fermeture = ""; }
          return;
        }
        var g = gras || nom === "B" || nom === "STRONG" || (n.style && (n.style.fontWeight === "bold" || parseInt(n.style.fontWeight, 10) >= 600));
        var it = italique || nom === "I" || nom === "EM" || (n.style && n.style.fontStyle === "italic");
        if (nom === "UL" || nom === "OL") {
          var rang = 0;
          saut();
          Array.prototype.forEach.call(n.children, function (li) {
            if (li.tagName === "UL" || li.tagName === "OL") { parcourir({ childNodes: [li], tagName: "DIV" }, g, it); return; }
            if (!li.textContent.trim()) return;
            rang += 1;
            lignes[lignes.length - 1] = nom === "UL" ? "- " : rang + ". ";
            parcourir(li, g, it);
            saut();
          });
          return;
        }
        if (BLOCS.test(nom)) saut();
        parcourir(n, g, it);
        if (BLOCS.test(nom)) saut();
      });
    }
    parcourir(zone, false, false);
    return lignes.map(function (l) { return l.replace(/\s+$/, ""); }).join("\n").replace(/^\n+|\n+$/g, "").replace(/\n{3,}/g, "\n\n");
  }

  // Ce qu'on colle (Word, Teams, une page) : ses gras, italiques, listes et lignes, rien d'autre, ni style ni lien.
  function collePropre(source) {
    var doc = new DOMParser().parseFromString(source, "text/html"), sortie = document.createElement("div");
    function recopier(de, vers) {
      Array.prototype.forEach.call(de.childNodes, function (n) {
        if (n.nodeType === 3) { vers.appendChild(document.createTextNode(n.nodeValue)); return; }
        if (n.nodeType !== 1 || /^(SCRIPT|STYLE|META|LINK|TITLE|HEAD|XML)$/.test(n.tagName)) return;
        var nom = n.tagName, garde = null;
        if (nom === "BR") { vers.appendChild(document.createElement("br")); return; }
        if (nom === "B" || nom === "STRONG" || (n.style && (n.style.fontWeight === "bold" || parseInt(n.style.fontWeight, 10) >= 600))) garde = "b";
        else if (nom === "I" || nom === "EM" || (n.style && n.style.fontStyle === "italic")) garde = "i";
        else if (nom === "UL" || nom === "OL" || nom === "LI") garde = nom.toLowerCase();
        else if (BLOCS.test(nom)) garde = "div";
        var cible = garde ? document.createElement(garde) : vers;
        recopier(n, cible);
        if (garde) vers.appendChild(cible);
      });
    }
    recopier(doc.body, sortie);
    return sortie.innerHTML;
  }

  function editeurs() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-editeur]"), function (champ) {
      var zone = champ.querySelector(".editeur-zone"), source = champ.querySelector("textarea");
      var boutons = champ.querySelectorAll("[data-format]");
      if (!zone || !source) return;
      champ.querySelector(".editeur").hidden = false;
      source.classList.add("editeur-source");
      source.tabIndex = -1;
      source.setAttribute("aria-hidden", "true");
      zone.style.minHeight = (parseInt(zone.getAttribute("data-lignes"), 10) || 2) * 1.6 + "em";
      if (!zone.textContent.trim()) zone.innerHTML = "";
      function ecrire() {
        var md = enMarkdown(zone);
        source.value = md;
        if (!md) zone.innerHTML = "";  // le texte d'aide revient
        zone.classList.remove("input-error");
      }
      function etat() {
        if (document.activeElement !== zone) return;
        Array.prototype.forEach.call(boutons, function (b) {
          b.setAttribute("aria-pressed", String(document.queryCommandState(b.getAttribute("data-format"))));
        });
      }
      zone.addEventListener("input", ecrire);
      zone.addEventListener("paste", function (ev) {
        var presse = ev.clipboardData;
        if (!presse) return;
        ev.preventDefault();
        var riche = presse.getData("text/html");
        if (riche) document.execCommand("insertHTML", false, collePropre(riche));
        else document.execCommand("insertText", false, presse.getData("text/plain"));
      });
      document.addEventListener("selectionchange", etat);
      Array.prototype.forEach.call(boutons, function (b) {
        b.addEventListener("mousedown", function (ev) { ev.preventDefault(); });  // la sélection reste dans la zone
        b.addEventListener("click", function () {
          zone.focus();
          document.execCommand("styleWithCSS", false, false);
          document.execCommand(b.getAttribute("data-format"), false, null);
          ecrire();
          etat();
        });
      });
      // le champ obligatoire resté vide : le navigateur viserait un textarea qu'on ne voit pas
      source.addEventListener("invalid", function (ev) {
        ev.preventDefault();
        zone.classList.add("input-error");
        zone.focus();
      });
    });
  }

  // Un bouton qui attend le serveur (data-attente : la vérification d'une nouvelle exigence par l'IA, quelques secondes) :
  // son texte le dit, et il ne part pas deux fois.
  document.addEventListener("submit", function (ev) {
    var bouton = ev.submitter;
    if (!bouton || !bouton.hasAttribute("data-attente")) return;
    bouton.textContent = bouton.getAttribute("data-attente");
    bouton.setAttribute("aria-busy", "true");
    setTimeout(function () { bouton.disabled = true; }, 0);
  });

  // Droits d'accès (21/10/2026) : « Tout sélectionner » / « Tout désélectionner » coche ou décoche les cases du groupe
  // (data-cocher = leur nom), et le compte « n / N projets » suit chaque case.
  function compter(nom) {
    var compte = document.querySelector("[data-compte='" + nom + "']");
    if (!compte) return;
    var cases = document.querySelectorAll("input[type=checkbox][name='" + nom + "']");
    var cochees = document.querySelectorAll("input[type=checkbox][name='" + nom + "']:checked");
    compte.textContent = compte.getAttribute("data-modele").replace("%d", cochees.length).replace("%d", cases.length);
  }
  document.addEventListener("click", function (ev) {
    var bouton = ev.target.closest && ev.target.closest("button[data-cocher]");
    if (!bouton) return;
    var nom = bouton.getAttribute("data-cocher");
    var cases = bouton.form.querySelectorAll("input[type=checkbox][name='" + nom + "']");
    for (var i = 0; i < cases.length; i++) cases[i].checked = bouton.value === "1";
    compter(nom);
  });
  document.addEventListener("change", function (ev) {
    if (ev.target.type === "checkbox" && ev.target.name) compter(ev.target.name);
  });

  // Déposer un zip (Release, 22/10/2026) : glissé sur la zone (form[data-depot-zip]), il remplit le champ du bouton
  // .file-pick du kit et part tout de suite, comme quand on le choisit ; le nom du fichier dit qu'il est en route (les
  // noms quand ils sont plusieurs, page Release du menu, 03/11/2026).
  function nomsEnvoi(form, fichiers) {
    var nom = form.querySelector(".file-pick-name");
    if (nom) nom.textContent = form.getAttribute("data-envoi").replace("%s", Array.prototype.map.call(fichiers, function (f) { return f.name; }).join(", "));
  }
  function zoneZip(ev) {
    var form = ev.target.closest && ev.target.closest("form[data-depot-zip]");
    return form && ev.dataTransfer && Array.prototype.indexOf.call(ev.dataTransfer.types, "Files") >= 0 ? form : null;
  }
  ["dragenter", "dragover"].forEach(function (type) {
    document.addEventListener(type, function (ev) {
      var form = zoneZip(ev);
      if (!form) return;
      ev.preventDefault();
      ev.dataTransfer.dropEffect = "copy";
      form.classList.add("depot-survol");
    });
  });
  document.addEventListener("dragleave", function (ev) {
    var form = zoneZip(ev);
    if (form && !form.contains(ev.relatedTarget)) form.classList.remove("depot-survol");
  });
  document.addEventListener("drop", function (ev) {
    var form = zoneZip(ev);
    if (!form) return;
    ev.preventDefault();
    form.classList.remove("depot-survol");
    var fichiers = ev.dataTransfer.files, champ = form.querySelector("input[type=file]");
    if (!fichiers.length || !champ) return;
    champ.files = fichiers;
    nomsEnvoi(form, fichiers);
    if (form.requestSubmit) form.requestSubmit(); else form.submit();
  });
  document.addEventListener("change", function (ev) {
    var form = ev.target.form;
    if (!form || !form.hasAttribute("data-depot-zip") || !ev.target.files || !ev.target.files.length) return;
    nomsEnvoi(form, ev.target.files);
  });

  // Copier (28/10/2026, les variables à reporter d'une release) : button[data-copier] copie le texte de l'élément qu'il
  // nomme et dit data-copie deux secondes. Le presse-papiers du navigateur n'existe qu'en HTTPS : sinon, le texte
  // sélectionné et la commande copier, comme un Ctrl+C.
  document.addEventListener("click", function (ev) {
    var bouton = ev.target.closest && ev.target.closest("button[data-copier]");
    var champ = bouton && document.getElementById(bouton.getAttribute("data-copier"));
    if (!champ) return;
    var texte = champ.value !== undefined ? champ.value : champ.textContent;
    function fait() {
      var avant = bouton.textContent;
      bouton.textContent = bouton.getAttribute("data-copie") || avant;
      setTimeout(function () { bouton.textContent = avant; }, 2000);
    }
    function aLaMain() {
      if (champ.select) { champ.focus(); champ.select(); }
      try { if (document.execCommand("copy")) fait(); } catch (e) { /* le texte reste sélectionné : Ctrl+C */ }
    }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(texte).then(fait, aLaMain);
    else aLaMain();
  });

  // Les menus locaux (« Accéder à... », Spécifications, crayon des liens) : un seul ouvert, refermé au clic ailleurs
  // ou sur Échap (theme.js du kit ne s'occupe que des menus de l'en-tête).
  document.addEventListener("click", function (ev) {
    var ouverts = document.querySelectorAll("details.menu-local[open]");
    for (var i = 0; i < ouverts.length; i++) if (!ouverts[i].contains(ev.target)) ouverts[i].open = false;
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape") return;
    var ouverts = document.querySelectorAll("details.menu-local[open]");
    for (var i = 0; i < ouverts.length; i++) ouverts[i].open = false;
  });

  // La sélection des exigences à valider (Bruno, 30/10/2026) : la barre « Valider la sélection » ne paraît qu'une fois une
  // case cochée, et dit combien et lesquelles (data-un / data-plusieurs, leur %d, dans la langue de la page).
  function selection(id) {
    var form = document.getElementById(id);
    if (!form || !form.hasAttribute("data-selection")) return;
    var cochees = document.querySelectorAll("input[name='numeros'][form='" + id + "']:checked");
    var numeros = Array.prototype.map.call(cochees, function (c) { return c.value; });
    form.hidden = !numeros.length;
    Array.prototype.forEach.call(form.querySelectorAll("[data-selection-compte]"), function (el) {
      el.textContent = (el.getAttribute(numeros.length === 1 ? "data-un" : "data-plusieurs") || "").replace("%d", numeros.length);
    });
    Array.prototype.forEach.call(form.querySelectorAll("[data-selection-liste]"), function (el) {
      el.textContent = numeros.join(", ");
    });
  }
  document.addEventListener("change", function (ev) {
    if (ev.target.name === "numeros" && ev.target.getAttribute("form")) selection(ev.target.getAttribute("form"));
  });

  // « Valider tout » (Bruno, 30/11/2026 : « valider toute la sélection avec l'application des filtres ») : coche les
  // exigences à valider que les filtres laissent (grille, filtre d'environnement), décoche les autres, puis ouvre la
  // fenêtre de validation. Les groupes repliés de la grille sont dépliés d'abord : leurs lignes passent les filtres.
  document.addEventListener("click", function (ev) {
    var bouton = ev.target.closest && ev.target.closest("[data-valider-tout]");
    if (!bouton) return;
    var id = bouton.getAttribute("data-valider-tout");
    var cases = document.querySelectorAll("input[name='numeros'][form='" + id + "']");
    var grilles = [];
    Array.prototype.forEach.call(cases, function (c) {
      var g = c.closest("table");
      if (g && grilles.indexOf(g) < 0) grilles.push(g);
    });
    grilles.forEach(function (g) {
      for (var n = 0; n < 500; n++) {
        var replie = g.querySelector("tr.datagrid-group-row:not([hidden]) .datagrid-group-toggle[aria-expanded='false']");
        if (!replie) break;
        replie.click();
      }
    });
    var vues = 0;
    Array.prototype.forEach.call(cases, function (c) {
      c.checked = c.getClientRects().length > 0;
      if (c.checked) vues += 1;
    });
    selection(id);
    var fenetre = document.getElementById(id + "-fenetre");
    if (vues && fenetre && !fenetre.open) fenetre.showModal();
  });

  // La fiche figée d'une exigence (Bruno, 30/10/2026) : son numéro, dans une livraison ou Mes exigences à valider,
  // l'ouvre dans une fenêtre du kit (data-fiche : l'adresse de la fiche) ; sans réponse, le lien mène à la liste.
  document.addEventListener("click", function (ev) {
    var lien = ev.target.closest && ev.target.closest("a[data-fiche]");
    if (!lien || ev.ctrlKey || ev.metaKey || ev.shiftKey || typeof HTMLDialogElement === "undefined") return;
    ev.preventDefault();
    fetch(lien.getAttribute("data-fiche"), { credentials: "same-origin" }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.text();
    }).then(function (texte) {
      var fenetre = document.getElementById("exig-fenetre");
      if (!fenetre) {
        fenetre = document.createElement("dialog");
        fenetre.id = "exig-fenetre";
        fenetre.className = "modal modal-wide";
        fenetre.setAttribute("aria-labelledby", "exig-fenetre-titre");
        document.body.appendChild(fenetre);
      }
      fenetre.innerHTML = texte;
      if (!fenetre.open) fenetre.showModal();
    }).catch(function () { location.href = lien.href; });
  });

  // Le bonhomme du hub (Bruno, 18/11/2026) : Ctrl+Shift+B, B comme Bruno, le fait arriver là où le serveur l'a permis
  // (<body data-agent>, modèle de la banque allumé), en surimpression de la page : une fenêtre non modale (show, pas
  // showModal), la page reste utilisable derrière ; Échap ou Fermer le renvoient. Chaque réponse redessine la fenêtre
  // (data-agent-form).
  var ARRIVEE = 1250;  // ms : la fin de sa montée (hub.css, agent-monte), quand il touche le sol
  function fenetreAgent() {
    var fenetre = document.getElementById("agent-fenetre");
    if (!fenetre) {
      fenetre = document.createElement("dialog");
      fenetre.id = "agent-fenetre";
      fenetre.className = "agent-fenetre";
      fenetre.setAttribute("aria-labelledby", "agent-titre");
      document.body.appendChild(fenetre);
    }
    return fenetre;
  }
  var ouvreur = null;  // ce qui avait le focus avant lui : il y revient quand Bruno repart
  // Ce que Bruno vient de dire, pour un lecteur d'écran : hors de la fenêtre, redessinée à chaque réponse
  function annoncer(texte) {
    var dit = document.getElementById("agent-annonce");
    if (!dit) {
      dit = document.createElement("div");
      dit.id = "agent-annonce";
      dit.className = "sr-only";
      dit.setAttribute("role", "status");
      document.body.appendChild(dit);
    }
    dit.textContent = texte;
  }
  function focusAgent(fenetre) {
    var cible = fenetre.querySelector("[data-agent-premier]") || fenetre.querySelector("[data-agent-message]") ||
      fenetre.querySelector("[data-dialog-close]");
    if (cible) cible.focus();
  }
  function montrerAgent(texte) {
    var fenetre = fenetreAgent();
    if (!fenetre.open && !ouvreur) ouvreur = document.activeElement;
    var arrivee = !fenetre.open;
    fenetre.innerHTML = texte;
    fenetre.classList.toggle("agent-arrivee", arrivee);  // l'animation d'arrivée, pas à chaque réponse
    if (arrivee) fenetre.show();
    if (arrivee) setTimeout(function () { sursaut(7, -1.5); }, ARRIVEE);  // il atterrit, les genoux plient un peu
    else sursaut(0, 2.5);  // il acquiesce
    var fil = fenetre.querySelector(".agent-fil");
    if (fil) fil.scrollTop = fil.scrollHeight;
    focusAgent(fenetre);
    var dites = fenetre.querySelectorAll(".agent-fil .agent-agent .agent-texte");
    var souci = fenetre.querySelector("[data-agent-erreur]");
    annoncer(souci ? souci.textContent : dites.length ? dites[dites.length - 1].textContent : "");
    dictee.preparer(fenetre);
  }
  function envoyerAgent(url, donnees) {
    var arret = window.AbortController ? new AbortController() : null;
    var minuteur = setTimeout(function () { if (arret) arret.abort(); }, 75000);  // le serveur renonce bien avant (50 s)
    return fetch(url, { method: "POST", body: donnees, credentials: "same-origin", signal: arret ? arret.signal : undefined
    }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.text();
    }).then(montrerAgent).finally(function () { clearTimeout(minuteur); });
  }
  // Ce qui s'est passé, dit par la page quand le serveur n'a pas répondu (session expirée, réseau coupé)
  function souciAgent(erreur) {
    var fr = document.documentElement.lang === "fr";
    if (/^(401|404|403)$/.test(erreur && erreur.message)) {
      return fr ? "La connexion a expiré : recharge la page, l'entretien reprendra ici."
                : "The session has expired: reload the page, the interview will resume here.";
    }
    return fr ? "Bruno ne répond pas. Ce que tu as écrit est toujours là : réessaie."
              : "Bruno does not answer. What you wrote is still there: try again.";
  }
  // Pendant qu'il réfléchit : il le dit, sans laisser croire que tout est figé
  var PATIENCE = [[8, "Je relis ce que tu m'as dit...", "I am reading what you told me again..."],
    [20, "C'est plus long que d'habitude, je suis toujours là.", "It is taking longer than usual, I am still here."],
    [38, "Encore quelques secondes. Ta réponse est gardée.", "A few more seconds. Your answer is kept."]];
  function patienter(bulle) {
    var fr = document.documentElement.lang === "fr";
    PATIENCE.forEach(function (p) {
      setTimeout(function () {
        if (!bulle.isConnected) return;
        bulle.textContent = fr ? p[1] : p[2];
        annoncer(bulle.textContent);
      }, p[0] * 1000);
    });
  }
  // Sans Bruno ici (modèle éteint, pas installé), le raccourci dit pourquoi au lieu de ne rien faire (data-agent-off)
  function absent(texte) {
    var avis = document.getElementById("agent-absent");
    if (!avis) {
      avis = document.createElement("div");
      avis.id = "agent-absent";
      avis.className = "alert alert-warning agent-absent";
      avis.setAttribute("role", "status");
      document.body.appendChild(avis);
    }
    avis.textContent = texte;
    avis.hidden = false;
    clearTimeout(avis.minuteur);
    avis.minuteur = setTimeout(function () { avis.hidden = true; }, 7000);
  }
  // Écouté en phase de capture, sur window : aucun autre script de la page ne peut l'avaler avant lui
  window.addEventListener("keydown", function (ev) {
    var corps = document.body;
    if (!(ev.ctrlKey && ev.shiftKey && !ev.altKey && (ev.code === "KeyB" || ev.key === "B" || ev.key === "b"))) return;
    if (!corps || typeof HTMLDialogElement === "undefined") return;
    if (!corps.hasAttribute("data-agent")) {
      if (corps.hasAttribute("data-agent-off")) { ev.preventDefault(); absent(corps.getAttribute("data-agent-off")); }
      return;
    }
    ev.preventDefault();
    ev.stopPropagation();
    appeler(true);
  }, true);
  // Il vient (raccourci, ou bouton du CTO Office Portal, data-agent-bouton) ; le raccourci le renvoie aussi
  var appel = false;
  function appeler(renvoyer) {
    var corps = document.body, fenetre = document.getElementById("agent-fenetre");
    if (fenetre && fenetre.innerHTML) {  // l'entretien en cours : il revient, ou repart
      if (fenetre.open) {
        if (renvoyer) fenetre.close(); else focusAgent(fenetre);
        return;
      }
      ouvreur = document.activeElement;
      fenetre.classList.add("agent-arrivee");
      fenetre.show();
      focusAgent(fenetre);
      setTimeout(function () { sursaut(7, -1.5); }, ARRIVEE);
      return;
    }
    if (appel) return;
    appel = true;
    ouvreur = document.activeElement;
    var donnees = new FormData();
    donnees.append("csrf", corps.getAttribute("data-agent-csrf") || "");
    envoyerAgent(corps.getAttribute("data-agent"), donnees).catch(function (erreur) { absent(souciAgent(erreur)); })
      .finally(function () { appel = false; });
  }
  document.addEventListener("click", function (ev) {
    if (!(ev.target.closest && ev.target.closest("[data-agent-bouton]"))) return;
    var corps = document.body;
    if (corps.hasAttribute("data-agent") && typeof HTMLDialogElement !== "undefined") appeler(false);
    else absent(corps.getAttribute("data-agent-off") || souciAgent(null));
  });
  // On lui répond à la voix (24/11/2026, choix de Bruno : le pack de langue de Chrome, sinon on écrit). Seulement la
  // reconnaissance faite SUR LE POSTE (processLocally, Chrome récent) : la dictée ordinaire de Chrome ou d'Edge envoie
  // le son chez Google ou Microsoft, elle n'est jamais utilisée. Pack installé : bouton Parler ; pack téléchargeable :
  // le premier clic l'installe (le pack vient de Google, le son ne part jamais) ; sinon le bouton reste caché.
  var dictee = {
    ecoute: null,
    etat: null,  // la promesse de SpeechRecognition.available, une fois par page
    classe: function () { return window.SpeechRecognition || window.webkitSpeechRecognition || null; },
    code: function () { return document.documentElement.lang === "fr" ? "fr-FR" : "en-US"; },
    options: function () { return { langs: [dictee.code()], processLocally: true }; },
    disponible: function () {
      var R = dictee.classe();
      if (!R || typeof R.available !== "function") return Promise.resolve("unavailable");
      if (!dictee.etat) dictee.etat = R.available(dictee.options()).catch(function () { return "unavailable"; });
      return dictee.etat;
    },
    preparer: function (fenetre) {
      var bouton = fenetre.querySelector("[data-agent-micro]");
      if (!bouton) return;
      bouton.setAttribute("data-libelle", bouton.getAttribute("data-libelle") || bouton.textContent);
      dictee.disponible().then(function (etat) {
        bouton.hidden = !(etat === "available" || etat === "downloadable" || etat === "downloading");
        bouton.setAttribute("data-etat", etat);
      });
    },
    arreter: function () {
      if (dictee.ecoute) { try { dictee.ecoute.stop(); } catch (e) { /* déjà arrêtée */ } }
    },
    renoncer: function (bouton) {
      bouton.hidden = true;
      var champ = document.querySelector("#agent-fenetre [data-agent-message]");
      if (champ) { champ.placeholder = bouton.getAttribute("data-echec") || champ.placeholder; champ.focus(); }
    },
    ecouter: function (bouton) {
      var R = dictee.classe();
      var champ = document.querySelector("#agent-fenetre [data-agent-message]");
      if (!R || !champ) return;
      var r = new R();
      r.lang = dictee.code();
      r.processLocally = true;
      r.continuous = true;
      r.interimResults = true;
      var avant = champ.value ? champ.value.replace(/\s*$/, " ") : "";
      r.onresult = function (ev) {
        var dit = "";
        for (var i = 0; i < ev.results.length; i++) dit += ev.results[i][0].transcript;
        champ.value = avant + dit.trim();
      };
      r.onerror = function (ev) {
        if (ev.error === "not-allowed" || ev.error === "service-not-allowed" || ev.error === "language-not-supported") {
          dictee.renoncer(bouton);
        }
      };
      r.onend = function () {
        dictee.ecoute = null;
        bouton.classList.remove("agent-ecoute");
        bouton.setAttribute("aria-pressed", "false");
        bouton.textContent = bouton.getAttribute("data-libelle");
        champ.focus();
      };
      try { r.start(); } catch (e) { dictee.renoncer(bouton); return; }
      dictee.ecoute = r;
      bouton.classList.add("agent-ecoute");
      bouton.setAttribute("aria-pressed", "true");
      bouton.textContent = bouton.getAttribute("data-ecoute");
    }
  };
  document.addEventListener("click", function (ev) {
    var bouton = ev.target.closest && ev.target.closest("[data-agent-micro]");
    if (!bouton) return;
    if (dictee.ecoute) { dictee.arreter(); return; }
    var etat = bouton.getAttribute("data-etat");
    if (etat === "available") { dictee.ecouter(bouton); return; }
    var R = dictee.classe();
    if (!R || typeof R.install !== "function") { dictee.renoncer(bouton); return; }
    bouton.disabled = true;
    bouton.textContent = bouton.getAttribute("data-installe");
    R.install(dictee.options()).then(function (ok) {
      bouton.disabled = false;
      bouton.textContent = bouton.getAttribute("data-libelle");
      if (!ok) { dictee.renoncer(bouton); return; }
      dictee.etat = Promise.resolve("available");
      bouton.setAttribute("data-etat", "available");
      dictee.ecouter(bouton);
    }).catch(function () { bouton.disabled = false; dictee.renoncer(bouton); });
  });
  document.addEventListener("close", function (ev) {  // fenêtre renvoyée : il n'écoute plus
    if (ev.target && ev.target.id === "agent-fenetre") {
      dictee.arreter();
      if (ouvreur && ouvreur.isConnected && ouvreur.focus) ouvreur.focus();
      ouvreur = null;
    }
  }, true);
  document.addEventListener("submit", function (ev) {
    var form = ev.target;
    if (!form.hasAttribute || !form.hasAttribute("data-agent-form")) return;
    ev.preventDefault();
    if (form.closest("[data-agent-occupe]")) return;  // une réponse à la fois (Entrée deux fois)
    dictee.arreter();
    var bouton = ev.submitter || form.querySelector("button[type=submit]");
    var champ = form.querySelector("[data-agent-message]");
    var fil = document.querySelector("#agent-fenetre .agent-fil");
    var donnees = new FormData(form);
    var ecrit = champ ? champ.value.trim() : "", toutPret = bouton && bouton.getAttribute("data-texte");
    if (bouton && bouton.name === "message") donnees.set("message", ecrit || bouton.value);  // « Je ne sais pas »
    else if (bouton && bouton.name) donnees.append(bouton.name, bouton.value);  // « J'ai tout dit » (fin=1)
    var texte = champ ? ecrit || toutPret || "" : "";
    var enAttente = (bouton && bouton.getAttribute("data-attente")) || form.getAttribute("data-attente");
    var ajouts = [];
    if (fil && texte) {  // la réponse tout de suite dans le fil, et Bruno qui réfléchit
      var bulle = document.createElement("p");
      bulle.className = "agent-bulle agent-personne";
      bulle.textContent = texte;
      ajouts.push(fil.appendChild(bulle));
    }
    Array.prototype.forEach.call(document.querySelectorAll("#agent-fenetre [data-agent-erreur]"), function (e) { e.remove(); });
    if (fil && enAttente) {
      var attente = document.createElement("p");
      attente.className = "agent-bulle agent-agent agent-attente";
      attente.textContent = enAttente;
      ajouts.push(fil.appendChild(attente));
      annoncer(enAttente);
      patienter(attente);
      fil.scrollTop = fil.scrollHeight;
    }
    var corpsPanneau = form.closest(".agent");
    if (corpsPanneau) corpsPanneau.setAttribute("data-agent-occupe", "");
    var boutons = Array.prototype.slice.call(corpsPanneau ? corpsPanneau.querySelectorAll("button") : []);
    boutons.forEach(function (b) { b.disabled = true; });
    if (champ) { champ.readOnly = true; champ.value = ""; }
    var adresse = (bouton && bouton.getAttribute("formaction")) || form.getAttribute("action");
    envoyerAgent(adresse, donnees).catch(function (erreur) {  // rien n'est perdu : le texte reste dans le champ
      ajouts.forEach(function (el) { el.remove(); });
      boutons.forEach(function (b) { b.disabled = false; });
      if (corpsPanneau) corpsPanneau.removeAttribute("data-agent-occupe");
      if (champ) { champ.readOnly = false; champ.value = ecrit; champ.focus(); }
      if (!fil) return;
      var souci = document.createElement("div");
      souci.className = "alert alert-warning";
      souci.setAttribute("data-agent-erreur", "");
      souci.textContent = souciAgent(erreur);
      fil.appendChild(souci);
      fil.scrollTop = fil.scrollHeight;
      annoncer(souci.textContent);
    });
  });
  // Le panneau se tire par sa barre de titre (Bruno, 18/11/2026 : « le corps bouge comme le ferait un humain »). Bruno
  // est une marionnette (tête, buste, bras, jambes) : chaque articulation suit un ressort amorti, piloté par la vitesse
  // du panneau. Tiré sur le côté, il marche (jambes et bras opposés, le buste qui monte à chaque pas) et se penche dans
  // le sens de la marche ; soulevé ou descendu, ses jambes pendent et ballottent ; lâché, il se rattrape, la tête
  // encore un peu en retard. La position est gardée tant que la page est ouverte ; double-clic sur la barre : retour
  // dans son coin. Sans animation demandée par le système (prefers-reduced-motion), il glisse sans bouger.
  var calme = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function ressort(raideur, amorti) { return { v: 0, x: 0, k: raideur, a: amorti }; }
  function pas(r, cible) { r.v = (r.v + (cible - r.x) * r.k) * r.a; r.x += r.v; return r.x; }
  var corps = {
    tire: null, boucle: 0, vx: 0, vy: 0, phase: 0, foule: 0,
    penche: ressort(0.12, 0.78), tete: ressort(0.06, 0.82), pend: ressort(0.05, 0.9), foulee: ressort(0.2, 0.7),
    saut: ressort(0.09, 0.8)
  };
  function pieces(f) {
    var q = function (c) { return f.querySelector(".agent-" + c); };
    return { corps: q("corps"), haut: q("haut"), tete: q("tete"), bras: q("bras"), g: q("jambe-g"), d: q("jambe-d") };
  }
  function animer() {
    var f = document.getElementById("agent-fenetre");
    if (!f || !f.open) { corps.boucle = 0; return; }
    var p = pieces(f);
    if (!p.corps) { corps.boucle = 0; return; }
    var actif = !!corps.tire;
    // pas fixe de 1/60 s, quelle que soit la fréquence de l'écran (60, 120 Hz...) ; 4 pas au plus après une pause
    var maintenant = performance.now();
    var pasN = Math.max(1, Math.min(4, Math.round((maintenant - (corps.avant || maintenant - 16.7)) / 16.7)));
    corps.avant = maintenant;
    var vitesse, marche, foulee, penche, pend, tete, saut;
    for (var n = 0; n < pasN; n++) {
      if (!actif) { corps.vx *= 0.8; corps.vy *= 0.8; }
      vitesse = Math.abs(corps.vx);
      marche = vitesse > Math.abs(corps.vy) * 0.7;
      corps.phase += Math.min(vitesse, 40) * 0.07;
      foulee = pas(corps.foulee, marche ? Math.min(vitesse * 1.3, 14) : 0);
      penche = pas(corps.penche, Math.max(-7, Math.min(7, corps.vx * 0.45)));
      pend = pas(corps.pend, marche ? 0 : Math.max(-12, Math.min(12, -corps.vx * 1.2 + corps.vy * 0.2)));
      tete = pas(corps.tete, -penche * 0.6);
      saut = pas(corps.saut, 0);
    }
    var s = Math.sin(corps.phase);
    var monte = -Math.abs(Math.cos(corps.phase)) * foulee * 0.2 + (actif && corps.vy < -1 ? -4 : 0);
    p.corps.style.transform = "rotate(" + penche.toFixed(2) + "deg)";
    p.haut.style.transform = "translateY(" + (monte + saut).toFixed(2) + "px)";
    p.g.style.transform = "rotate(" + (s * foulee + pend - saut * 0.8).toFixed(2) + "deg)";
    p.d.style.transform = "rotate(" + (-s * foulee + pend * 0.85 + saut * 0.8).toFixed(2) + "deg)";
    p.bras.style.transform = "translateY(" + (monte + saut).toFixed(2) + "px) rotate(" +
      (s * foulee * 1.1 - penche * 0.6 + pend * 0.6).toFixed(2) + "deg)";
    p.tete.style.transform = "rotate(" + (tete + Math.sin(corps.phase * 2) * foulee * 0.05).toFixed(2) + "deg)";
    var repos = !actif && vitesse < 0.05 && Math.abs(corps.vy) < 0.05 && Math.abs(penche) + Math.abs(tete) +
      Math.abs(pend) + Math.abs(foulee) + Math.abs(saut) < 0.05 && Math.abs(corps.penche.v) + Math.abs(corps.tete.v) < 0.01;
    if (repos) {  // immobile : les transformations retirées, la respiration du CSS reprend
      [p.corps, p.haut, p.g, p.d, p.bras, p.tete].forEach(function (el) { el.style.transform = ""; });
      f.classList.remove("agent-bouge");
      corps.boucle = 0;
      corps.avant = 0;
      return;
    }
    corps.boucle = requestAnimationFrame(animer);
  }
  function reveiller() {
    if (calme) return;
    var f = document.getElementById("agent-fenetre");
    if (f) f.classList.add("agent-bouge");
    if (!corps.boucle) corps.boucle = requestAnimationFrame(animer);
  }
  // Un petit sursaut : à l'arrivée (il atterrit), et la tête qui acquiesce à chaque réponse
  function sursaut(force, hoche) {
    corps.saut.v += force;
    corps.tete.v += hoche;
    reveiller();
  }
  document.addEventListener("pointerdown", function (ev) {
    var barre = ev.target.closest && ev.target.closest("#agent-fenetre .drawer-head");
    if (!barre || ev.button !== 0 || ev.target.closest("button, a, input, textarea")) return;
    var fenetre = document.getElementById("agent-fenetre");
    var cadre = fenetre.getBoundingClientRect();
    corps.tire = { fenetre: fenetre, dx: ev.clientX - cadre.left, dy: ev.clientY - cadre.top, x: cadre.left, y: cadre.top };
    fenetre.classList.remove("agent-arrivee");
    fenetre.classList.add("agent-tire");
    try { barre.setPointerCapture(ev.pointerId); } catch (e) { /* le pointeur est déjà parti */ }
    ev.preventDefault();
    reveiller();
  });
  document.addEventListener("pointermove", function (ev) {
    var tire = corps.tire;
    if (!tire) return;
    var f = tire.fenetre;
    var x = Math.min(Math.max(ev.clientX - tire.dx, 0), window.innerWidth - f.offsetWidth);
    var y = Math.min(Math.max(ev.clientY - tire.dy, 0), window.innerHeight - f.offsetHeight);
    var maintenant = performance.now(), dt = Math.max(4, maintenant - (tire.t || maintenant - 16.7)) / 16.7;
    corps.vx = corps.vx * 0.6 + (x - tire.x) / dt * 0.4;  // la vitesse en pixels par 1/60 s, lissée
    corps.vy = corps.vy * 0.6 + (y - tire.y) / dt * 0.4;
    tire.t = maintenant;
    tire.x = x;
    tire.y = y;
    f.style.left = x + "px";
    f.style.top = y + "px";
    f.style.right = "auto";
    f.style.bottom = "auto";
  });
  function lacher() {
    if (!corps.tire) return;
    corps.tire.fenetre.classList.remove("agent-tire");
    corps.tire = null;
    reveiller();
  }
  document.addEventListener("pointerup", lacher);
  document.addEventListener("pointercancel", lacher);
  document.addEventListener("dblclick", function (ev) {
    var barre = ev.target.closest && ev.target.closest("#agent-fenetre .drawer-head");
    if (!barre || ev.target.closest("button")) return;
    var f = document.getElementById("agent-fenetre");
    ["left", "top", "right", "bottom"].forEach(function (c) { f.style.removeProperty(c); });
    sursaut(-6, 2);
  });
  // Échap le renvoie (une fenêtre non modale ne se ferme pas d'elle-même)
  document.addEventListener("keydown", function (ev) {
    var fenetre = document.getElementById("agent-fenetre");
    if (ev.key !== "Escape" || ev.defaultPrevented || !fenetre || !fenetre.open) return;
    if (document.querySelector("dialog:modal, details.user-menu[open]")) return;  // Échap ferme d'abord ce qui est devant lui
    fenetre.close();
  });
  // Entrée envoie la réponse, Maj+Entrée va à la ligne
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Enter" || ev.shiftKey || ev.isComposing || !ev.target.hasAttribute || !ev.target.hasAttribute("data-agent-message")) return;
    ev.preventDefault();
    if (ev.target.form && ev.target.value.trim()) ev.target.form.requestSubmit();
  });

  document.addEventListener("DOMContentLoaded", function () {
    if (document.body.hasAttribute("data-agent-ouvrir") && document.body.hasAttribute("data-agent")) appeler(false);
    Array.prototype.forEach.call(document.querySelectorAll("form[data-selection]"), function (f) { selection(f.id); });
    if (!SERVEUR) { appliquer(); reglages(); }  // servie par l'application : adresses et formulaire déjà faits
    grilles();
    saisie();
    editeurs();
    exigenceVisee();
  });
  window.addEventListener("hashchange", exigenceVisee);

  // Imprimer un document du projet, ou l'enregistrer en PDF par la fenêtre d'impression (30/11/2026) : button[data-imprimer].
  document.addEventListener("click", function (ev) {
    if (ev.target.closest && ev.target.closest("button[data-imprimer]")) window.print();
  });

  // CTO Office Portal (30/11/2026) : la recherche (input[data-portail-recherche]) cache les cartes qui ne correspondent pas ; la visite guidée (dialog[data-visite])
  // montre une étape à la fois, Précédent et Suivant, puis le bouton qui ouvre l'application.
  function filtrerPortail(page) {
    var champ = page.querySelector("input[data-portail-recherche]");
    var mot = champ ? champ.value.trim().toLowerCase() : "";
    var vues = 0;
    Array.prototype.forEach.call(page.querySelectorAll("[data-portail-carte]"), function (carte) {
      var ok = (!mot || (carte.getAttribute("data-texte") || "").indexOf(mot) >= 0);
      carte.hidden = !ok;
      if (ok) vues += 1;
    });
    var aucune = page.querySelector("[data-portail-aucune]");
    if (aucune) aucune.hidden = vues > 0;
  }
  document.addEventListener("input", function (ev) {
    var page = ev.target.matches && ev.target.matches("input[data-portail-recherche]") && ev.target.closest("[data-portail]");
    if (page) filtrerPortail(page);
  });
  function montrerEtape(visite, n) {
    var etapes = visite.querySelectorAll("[data-visite-etape]");
    if (!etapes.length) return;
    n = Math.max(0, Math.min(etapes.length - 1, n));
    visite.setAttribute("data-etape", String(n));
    Array.prototype.forEach.call(etapes, function (e, i) { e.hidden = i !== n; });
    var position = visite.querySelector("[data-visite-position]");
    if (position) position.textContent = (n + 1) + " / " + etapes.length;
    var prec = visite.querySelector("[data-visite-precedent]");
    var suiv = visite.querySelector("[data-visite-suivant]");
    var fin = visite.querySelector("[data-visite-fin]");
    if (prec) prec.disabled = n === 0;
    if (suiv) suiv.hidden = n === etapes.length - 1;
    if (fin) fin.hidden = n !== etapes.length - 1;
  }
  document.addEventListener("click", function (ev) {
    var ouvrir = ev.target.closest && ev.target.closest("[data-dialog-open]");
    var cible = ouvrir && document.getElementById(ouvrir.getAttribute("data-dialog-open"));
    if (cible && cible.hasAttribute("data-visite")) montrerEtape(cible, 0);
    var pas = ev.target.closest && ev.target.closest("[data-visite-precedent], [data-visite-suivant]");
    var visite = pas && pas.closest("dialog[data-visite]");
    if (!visite) return;
    var n = parseInt(visite.getAttribute("data-etape") || "0", 10);
    montrerEtape(visite, pas.hasAttribute("data-visite-suivant") ? n + 1 : n - 1);
  });
  document.addEventListener("keydown", function (ev) {
    var visite = document.querySelector("dialog[data-visite][open]");
    if (!visite || (ev.key !== "ArrowRight" && ev.key !== "ArrowLeft")) return;
    var n = parseInt(visite.getAttribute("data-etape") || "0", 10);
    montrerEtape(visite, ev.key === "ArrowRight" ? n + 1 : n - 1);
  });
})();

/* La page Météo du CTO Office Portal se relit d'elle-même (01/12/2026, Bruno : « rafraîchi toutes les 5 minutes avec la
   petite date de refresh ») : data-rafraichir = secondes ; rien tant que l'onglet est caché, relue dès son retour. */
(function () {
  var zone = document.querySelector("[data-rafraichir]");
  if (!zone) return;
  var delai = parseInt(zone.getAttribute("data-rafraichir"), 10) * 1000;
  var depuis = Date.now();
  function relire() {
    if (!document.hidden && Date.now() - depuis >= delai) window.location.reload();
  }
  setInterval(relire, 15000);
  document.addEventListener("visibilitychange", relire);
})();

/* Le sondage du mois (03/12/2026) : « Répondre plus tard » le repropose le lendemain ; fermé (bouton, Échap, voile), il ne
   revient plus ce mois-ci. Le choix part au serveur, pour le portail comme pour les autres applications. */
(function () {
  var fenetre = document.querySelector("dialog[data-sondage]");
  if (!fenetre) return;
  var choix = "closed";
  fenetre.querySelector("[data-plus-tard]").addEventListener("click", function () { choix = "later"; });
  fenetre.addEventListener("close", function () {
    if (!choix || fenetre.hasAttribute("data-reopen")) return;
    var corps = new URLSearchParams({ csrf: fenetre.querySelector("[name=csrf]").value, choix: choix });
    choix = "";
    fetch(fenetre.getAttribute("data-sondage"), { method: "POST", credentials: "same-origin", keepalive: true, body: corps }).catch(function () {});
  });
})();

/* Les droits des applications (07/12/2026, droits partagés) : dans chaque application du formulaire
   ([data-droits-appli]), le rôle choisi montre ses champs de périmètre, les autres cachés et désactivés (ils ne partent
   pas) ; choisir un rôle coche l'application. Le select[data-droits-role] du kit regarde tout le formulaire : ici, une
   application à la fois. */
(function () {
  document.addEventListener("change", function (event) {
    var choix = event.target;
    if (!choix.matches || !choix.matches("select[data-droits-appli-role]")) return;
    var appli = choix.closest("[data-droits-appli]");
    Array.prototype.forEach.call(appli.querySelectorAll("fieldset[data-droits-appli-dims]"), function (champs) {
      var cache = champs.getAttribute("data-droits-appli-dims") !== choix.value;
      champs.hidden = cache;
      champs.disabled = cache;
    });
    var case_ = appli.querySelector("input[name=appli]");
    if (case_ && choix.value) case_.checked = true;
  });
})();
