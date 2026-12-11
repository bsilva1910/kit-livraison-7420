"""The screens of the questions to the PO (door 10 of the advent calendar, questions.py) and of the access requests (door
19, acces_demandes.py): the line of the cards of the CTO Office Portal, the page of the questions of an application, and
/demandes, where the PO answers. create_app gives what it knows in Tools and calls register; never online."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable, Dict, List, Optional, Sequence
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from bnp_shared import sso
from ia_project_hub import acces_demandes, access, adresses, avent, langue, portail, questions, vitrine
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import AccessRequest, Question
from ia_project_hub.pages import Site
from ia_project_hub.settings import Settings

LOG = logging.getLogger("ia_project_hub.demandes")
MISSING = "Cette application n'est pas sur le portail."
NO_PAGE = "Cette page n'existe pas."
MESSAGES = {
    "envoyee": "Votre question est envoyée au PO. Sa réponse s'affichera ici.",
    "acces": "Votre demande est envoyée au PO.",
    "repondue": "La réponse est enregistrée : son auteur la lit sur le portail.",
    "decidee": "La décision est enregistrée : son auteur la lit sur le portail.",
}


@dataclass(frozen=True)
class Tools:
    """What create_app lends to these screens."""

    settings: Settings
    base: str
    known: Callable[[], Site]
    session: Callable[[], Session]
    who: Callable[[Request], User]
    checked: Callable[[Request, str], User]
    csrf: Callable[[User], str]
    language: Callable[[Request], str]
    today: Callable[[], date]
    screen: Callable[..., Response]
    refusal: Callable[..., Response]
    said: Callable[[Request, AdminError], str]
    portal_screen: Callable[..., Response]  # request, key, template, status and values: a page of an application
    portal_app: Callable[[Request, User, str], Optional[vitrine.App]]  # the application, with the access of the person
    users_view: Callable[[Request, Optional[User]], bool]


class Demandes:
    def __init__(self, tools: Tools) -> None:
        self.tools = tools

    # What shows, and to whom --------------------------------------------------------------------------------------------

    def _preview(self, user: Optional[User], users_view: bool) -> bool:
        return user is not None and user.is_tech_admin and not users_view

    def questions_on(self, user: Optional[User], users_view: bool = False) -> bool:
        return self.tools.settings.online_links is None and questions.shown(self.tools.today(), self._preview(user, users_view))

    def access_on(self, user: Optional[User], users_view: bool = False) -> bool:
        return self.tools.settings.online_links is None and acces_demandes.shown(self.tools.today(), self._preview(user, users_view))

    def everything_shown(self) -> bool:
        return questions.shown(self.tools.today()) and acces_demandes.shown(self.tools.today())

    def _free(self) -> bool:
        """Nobody knows who has access without the SSO, and the tech admin tries it before its day on any application."""
        return self.tools.settings.auth_mode != "sso" or acces_demandes.trying(self.tools.today())

    def _open_day(self, day: int, lang: str) -> str:
        return portail.day(datetime(avent.YEAR, avent.MONTH, day), lang == langue.EN)

    def sign_in(self, then: str) -> str:
        if self.tools.settings.auth_mode == "sso":
            return "%s%s?%s" % (self.tools.base, sso.START_PATH, urlencode({"then": then}))
        return self.tools.base + "/index.html"  # View as, in the account menu of the hub

    # The cards of the portal --------------------------------------------------------------------------------------------

    def on_cards(self, request: Request, user: Optional[User], lang: str, users_view: bool) -> Optional[Dict[str, object]]:
        """What the cards of the portal say: None when neither shows. Two queries at most, whatever the applications."""
        asks, opens = self.questions_on(user, users_view), self.access_on(user, users_view)
        if not asks and not opens:
            return None
        day, login = self.tools.today(), user.login if user is not None else ""
        news: Dict[str, int] = {}
        requests: Dict[str, AccessRequest] = {}
        if login:
            with self.tools.session() as db:
                news = questions.news(db, login, questions.trying(day)) if asks else {}
                requests = acces_demandes.mine(db, login, acces_demandes.trying(day)) if opens else {}
        return {
            "questions": asks,
            "acces": opens,
            "apercu": [
                (text, self._open_day(number, lang))
                for text, number, trial in (
                    ("Aperçu : les questions au PO seront visibles de tous le %s", questions.DAY, questions.trying(day)),
                    ("Aperçu : les demandes d'accès seront visibles de tous le %s", acces_demandes.DAY, acces_demandes.trying(day)),
                )
                if trial
            ],
            "nouvelles": news,
            "miennes": requests,
            "libre": self._free(),
            "etats": acces_demandes.STATES,
            "tons": acces_demandes.TONES,
            "motif_max": acces_demandes.REASON_MAX,
            "jeton": self.tools.csrf(user) if user is not None and login else "",
            "connexion": self.sign_in(self.tools.base + "/portal"),
            "jour": lambda when: portail.day(when, lang == langue.EN),
            "appli": request.query_params.get("appli", ""),
            "message": langue.t(lang, MESSAGES["acces"]) if request.query_params.get("demande") == "acces" else "",
        }

    # The PO -------------------------------------------------------------------------------------------------------------

    def projects_of(self, user: User) -> List[str]:
        return [key for key in self.tools.known().projects if user.may_edit(key)]

    def to_answer(self, user: User) -> Optional[int]:
        """How many questions and access requests wait for this PO; None when the screen is not theirs."""
        asks, opens = self.questions_on(user), self.access_on(user)
        projects = self.projects_of(user) if asks or opens else []
        if not projects:
            return None
        day = self.tools.today()
        with self.tools.session() as db:
            counts = [questions.to_count(projects, questions.trying(day))] if asks else []
            counts += [acces_demandes.to_count(projects, acces_demandes.trying(day))] if opens else []
            found = db.execute(select(*(count.scalar_subquery() for count in counts))).one()  # on every page: one query
            return sum(int(n or 0) for n in found)


def register(app: FastAPI, tools: Tools) -> Demandes:
    found = Demandes(tools)
    base = tools.base

    def questions_page(
        request: Request, user: User, key: str, text: str = "", similar: Sequence[Question] = (), error: str = "", status: int = 200
    ) -> Response:
        lang, trial = tools.language(request), questions.trying(tools.today())
        with tools.session() as db:
            own = questions.mine(db, user.login, key, trial)
            new = questions.read(own, datetime.now())
            db.commit()
            public = questions.published(db, key, trial)
            notice = MESSAGES["envoyee"] if request.query_params.get("demande") == "envoyee" else ""
            return tools.portal_screen(
                request,
                key,
                "portail_questions.html",
                status=status,
                questions=own,
                neuves=new,
                faq=public,
                texte=text,
                proches=similar,
                texte_de=lambda q: questions.shown_text(q, user.login),
                erreur=error,
                message=langue.t(lang, notice) if notice else "",
                apercu=found._open_day(questions.DAY, lang) if trial else "",
                texte_max=questions.TEXT_MAX,
                jeton=tools.csrf(user) if user.login else "",
                se_connecter=found.sign_in("%s/portal/%s/questions" % (base, key)),
                jour=lambda when: portail.day(when, lang == langue.EN),
            )

    @app.get("/portal/{key}/questions", include_in_schema=False)
    def portal_questions(request: Request, key: str) -> Response:
        """The questions of an application: ask, read the answers to one's own, the frequent questions."""
        user = tools.who(request)  # nobody signed in through the SSO: sent to it, back here
        if not found.questions_on(user, tools.users_view(request, user)):
            return tools.refusal(request, user, 404, "Page introuvable", NO_PAGE)
        return questions_page(request, user, key)

    @app.post("/portal/{key}/questions", include_in_schema=False)
    def portal_ask(
        request: Request, key: str, texte: str = Form(""), confirme: str = Form(""), token: str = Form("", alias="csrf")
    ) -> Response:
        """Asks; first, the answered questions that look like it, then the question is sent if it is confirmed. The text
        is never written in the log."""
        try:
            user = tools.checked(request, token)
        except access.AccessDenied as exc:
            return tools.refusal(request, tools.who(request), 403, "Action refusée", str(exc))
        if not found.questions_on(user) or tools.portal_app(request, user, key) is None:
            return tools.refusal(request, user, 404, "Page introuvable", MISSING)
        trial = questions.trying(tools.today())
        with tools.session() as db:
            close = questions.similar(db, key, texte, user.login, trial) if user.login and not confirme else []
        if close and len(questions.clean(texte)) <= questions.TEXT_MAX:
            return questions_page(request, user, key, texte, close)
        with tools.session() as db:
            try:
                asked = questions.ask(db, user.login, user.name, key, texte, datetime.now(), trial)
                number = asked.id
                db.commit()
            except AdminError as exc:
                db.rollback()
                return questions_page(request, user, key, texte, error=tools.said(request, exc), status=422)
        LOG.info("Question %d on %s asked by %s", number, key, user.login)
        return RedirectResponse("%s/portal/%s/questions?demande=envoyee" % (base, key), status_code=303)

    @app.post("/portal/{key}/acces", include_in_schema=False)
    def portal_access(request: Request, key: str, motif: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        """Asks the PO of an application for an access; nothing is opened by the hub."""
        try:
            user = tools.checked(request, token)
        except access.AccessDenied as exc:
            return tools.refusal(request, tools.who(request), 403, "Action refusée", str(exc))
        shown = tools.portal_app(request, user, key) if found.access_on(user) and key != "hub" else None
        if shown is None:
            return tools.refusal(request, user, 404, "Page introuvable", MISSING)
        if not (shown.get("sans_acces") or found._free()):
            return tools.refusal(request, user, 409, "Action refusée", "Vous avez déjà accès à cette application.")
        with tools.session() as db:
            try:
                acces_demandes.ask(db, user, key, motif, datetime.now(), acces_demandes.trying(tools.today()))
                db.commit()
            except AdminError as exc:
                db.rollback()
                return tools.refusal(request, user, 422, "Action refusée", exc.text, *exc.values)
        LOG.info("Access to %s asked by %s", key, user.login)
        return RedirectResponse("%s/portal?%s#demandes-%s" % (base, urlencode({"appli": key, "demande": "acces"}), key), status_code=303)

    # The PO -------------------------------------------------------------------------------------------------------------

    def po_screen(request: Request, user: User, vue: str, error: str = "", concerned: int = 0, status: int = 200) -> Response:
        lang, day, known = tools.language(request), tools.today(), tools.known()
        asks, opens = found.questions_on(user), found.access_on(user)
        projects = found.projects_of(user)
        if not projects:
            return tools.refusal(request, user, 403, "Action refusée", "Réservé aux PO.")
        if not asks and not opens:
            return tools.refusal(request, user, 404, "Page introuvable", NO_PAGE)
        vue = "acces" if opens and (vue == "acces" or not asks) else "questions"
        with tools.session() as db:
            q_trial, a_trial = questions.trying(day), acces_demandes.trying(day)
            q_held, q_done = questions.received(db, projects, q_trial) if asks and vue == "questions" else ([], [])
            a_held, a_done = acces_demandes.received(db, projects, a_trial) if opens and vue == "acces" else ([], [])
            q_count = len(q_held) if vue == "questions" else questions.waiting(db, projects, q_trial) if asks else 0
            a_count = len(a_held) if vue == "acces" else acces_demandes.waiting(db, projects, a_trial) if opens else 0
            read = adresses.read(db)
            links = {p: vitrine.prod_link(p, known.deployed, read) for p in projects} if vue == "acces" else {}
            trial = q_trial if vue == "questions" else a_trial
            notice = MESSAGES.get(request.query_params.get("etat", ""), "")
            return tools.screen(
                request,
                user,
                "Questions et demandes d'accès",
                "demandes.html",
                status=status,
                vue=vue,
                avec_questions=asks,
                avec_acces=opens,
                n_questions=q_count,
                n_acces=a_count,
                questions=q_held,
                repondues=q_done,
                demandes=a_held,
                traitees=a_done,
                noms=known.projects,
                ecrans={p: acces_demandes.screen_of(p, url) for p, url in links.items()},
                etats=acces_demandes.STATES,
                tons=acces_demandes.TONES,
                max_reponse=questions.ANSWER_MAX,
                max_texte=questions.TEXT_MAX,
                max_mot=acces_demandes.WORD_MAX,
                historique=questions.HISTORY,
                apercu=found._open_day(questions.DAY if vue == "questions" else acces_demandes.DAY, lang) if trial else "",
                notice=langue.t(lang, notice) if notice and not error else "",
                erreur=error,
                erreur_id=concerned,
                jour=lambda when: portail.day(when, lang == langue.EN),
            )

    @app.get("/demandes", include_in_schema=False)
    def requests_screen(request: Request, vue: str = "") -> Response:
        """What the PO has to answer, all their applications together: the questions, then the access requests."""
        return po_screen(request, tools.who(request), vue)

    def answered(request: Request, vue: str, number: int, token: str, change: Callable[[Session, User], str], done: str) -> Response:
        """An answer of the PO, then the screen again. The texts are never written in the log."""
        try:
            user = tools.checked(request, token)
        except access.AccessDenied as exc:
            return tools.refusal(request, tools.who(request), 403, "Action refusée", str(exc))
        if not (found.questions_on(user) if vue == "questions" else found.access_on(user)):
            return tools.refusal(request, user, 404, "Page introuvable", NO_PAGE)
        with tools.session() as db:
            try:
                what = change(db, user)
                db.commit()
            except LookupError:
                return tools.refusal(request, user, 404, "Page introuvable", NO_PAGE)
            except AdminError as exc:
                db.rollback()
                return po_screen(request, user, vue, tools.said(request, exc), number, 422)
        LOG.info("%s %d: %s by %s", "Question" if vue == "questions" else "Access request", number, what, user.login)
        return RedirectResponse("%s/demandes?%s" % (base, urlencode({"vue": vue, "etat": done})), status_code=303)

    @app.post("/demandes/questions/{number}", include_in_schema=False)
    def question_reply(
        request: Request,
        number: int,
        reponse: str = Form(""),
        publier: str = Form(""),
        question_publiee: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        def change(db: Session, user: User) -> str:
            asked = db.get(Question, number)
            if asked is None or asked.trial != questions.trying(tools.today()) or not user.may_edit(asked.project):
                raise LookupError()
            questions.reply(db, user, asked, reponse, bool(publier), question_publiee, datetime.now())
            return "answered, %s" % ("published" if publier else "not published")

        return answered(request, "questions", number, token, change, "repondue")

    @app.post("/demandes/acces/{number}", include_in_schema=False)
    def access_decide(
        request: Request, number: int, decision: str = Form(""), mot: str = Form(""), token: str = Form("", alias="csrf")
    ) -> Response:
        def change(db: Session, user: User) -> str:
            asked = db.get(AccessRequest, number)
            if asked is None or asked.trial != acces_demandes.trying(tools.today()) or not user.may_edit(asked.project):
                raise LookupError()
            acces_demandes.decide(db, user, asked, decision, mot, datetime.now())
            return asked.state

        return answered(request, "acces", number, token, change, "decidee")

    return found
