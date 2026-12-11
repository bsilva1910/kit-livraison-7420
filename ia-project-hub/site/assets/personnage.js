/* Le quiz du personnage de Noël (porte 9 du calendrier de l'avent) : une question à la fois. Un clic sur une réponse passe
   à la suivante ; au clavier, les flèches choisissent et Suivante avance. Sans ce script, les six se suivent. */
(function () {
  var quiz = document.querySelector("[data-perso]");
  if (!quiz) { return; }
  var questions = Array.prototype.slice.call(quiz.querySelectorAll("[data-perso-question]"));
  var avance = quiz.querySelector("[data-perso-avance]"), texte = quiz.querySelector("[data-perso-texte]");
  var points = quiz.querySelectorAll(".perso-points i");
  var avant = quiz.querySelector("[data-perso-avant]"), apres = quiz.querySelector("[data-perso-apres]"), fin = quiz.querySelector("[data-perso-fin]");
  var rang = 0;
  function repondue(i) { return !!questions[i].querySelector("input:checked"); }
  function boutons() {
    var derniere = rang === questions.length - 1;
    avant.hidden = rang === 0;
    apres.hidden = derniere;
    fin.hidden = !derniere;
    apres.disabled = fin.disabled = !repondue(rang);
    Array.prototype.forEach.call(points, function (point, i) { point.className = i === rang ? "ici" : repondue(i) ? "fait" : ""; });
  }
  function montrer(i, placer) {
    rang = i;
    questions.forEach(function (question, n) { question.hidden = n !== i; });
    texte.textContent = texte.dataset.persoTexte.replace("%d", i + 1).replace("%d", questions.length);
    boutons();
    if (placer) { questions[i].querySelector("legend").focus(); }
  }
  quiz.noValidate = true;
  avance.hidden = false;
  quiz.addEventListener("change", boutons);
  quiz.addEventListener("click", function (event) {
    // a real click only: the arrows of the keyboard also « click » the answer they pick
    if (!event.detail || !event.target.closest(".perso-reponse") || event.target.tagName === "INPUT") { return; }
    var depuis = rang;
    if (depuis < questions.length - 1) { setTimeout(function () { if (rang === depuis && repondue(depuis)) { montrer(depuis + 1, true); } }, 220); }
  });
  avant.addEventListener("click", function () { montrer(rang - 1, true); });
  apres.addEventListener("click", function () { montrer(rang + 1, true); });
  quiz.addEventListener("submit", function (event) {  // Enter on an answer: the next question, not the end
    if (rang < questions.length - 1) { event.preventDefault(); if (repondue(rang)) { montrer(rang + 1, true); } }
  });
  montrer(0, false);
})();
