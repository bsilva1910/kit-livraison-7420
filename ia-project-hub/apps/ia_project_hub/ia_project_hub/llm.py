"""The language model of the bank, reached through cto-office, the library of the CTO Office, as GovCo does
(19/10/2026, Bruno: a new requirement checked against the existing ones of its project; 20/10/2026: challenged, so that
it can be developed without asking anything, in the light of the specifications of the project).

The only module that imports cto_office. Its settings are read by cto-office itself, from the environment of the
machine (LLM_CIB_API_URL, LLM_CIB_MODEL, LLM_CIB_TOKEN_URL, LLM_CIB_CLIENT_ID, LLM_CIB_CLIENT_SECRET and the two
certificates; without their LLM_CIB_ prefix until the CTO Office renamed them, 21/10/2026): the hub never reads their
values, never writes them, never shows them. It decides one thing, whether to ask the model at all (LLM_ENABLED, off by default).

Two calls. translate: the fields of a requirement saved on the portal into the other language (21/10/2026).
review: the new requirement goes to the model with what the project has written down (its initial need, its
specification documents as delivered: site/contexte-ia.json, written by tools/build.py) and its active requirements
(cancelled ones left out). The model says which existing requirements already ask the same thing (duplicates), which
ones the new one contradicts (conflicts), what a developer would still have to ask (questions), and proposes a rewritten
requirement when it can be made precise or freed of its contradiction from what the project already says. Whatever
happens, the screen gets an answer: a model that is off, absent, slow or unreadable gives a reason, the requirement can
still be saved, and the reason goes to the technical journal. The texts sent never do.

On the development machine, cto-office is a stand-in (libs/cto-office-standin) that never answers.
"""

from __future__ import annotations

import asyncio
import importlib
import importlib.metadata
import json
import logging
import re
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Mapping, Optional, Tuple

from ia_project_hub.settings import Settings

LOG = logging.getLogger("ia_project_hub.llm")

PACKAGE = "cto-office"
# What cto-office needs, prefixed LLM_CIB_ since the CTO Office renamed them (21/10/2026; API_URL, MODEL... before:
# under the old names cto-office no longer starts the model). ia-project-hub check names the missing ones, never their
# values; the two certificates too, which the error would otherwise only show at the first call. LLM_CIB_MODELS_URL is
# optional.
MODEL = "LLM_CIB_MODEL"
CERTIFICATES = ("LLM_CIB_CERT_FILE_PATH", "LLM_CIB_TLS_PRIVATE_KEY")
REQUIRED = ("LLM_CIB_API_URL", MODEL, "LLM_CIB_TOKEN_URL", "LLM_CIB_CLIENT_ID", "LLM_CIB_CLIENT_SECRET") + CERTIFICATES
# seconds given to cto-office for one call (the specifications of a project go with it: some 25 000 tokens for TPRM);
# the screen waits a little longer, then gives up
TIMEOUT = 60

REAL, STANDIN, ABSENT = "real", "stand-in", "absent"
LANGUAGES = {"fr": "French", "en": "English"}
# Characters of specification sent at most (82 000 for TPRM on 20/10/2026): beyond, the last documents (the oldest
# workshops) are left out, and the screen names them.
CONTEXT_LIMIT = 200_000
MAX_QUESTIONS = 5

REVIEW_SYSTEM = (
    "You review a new requirement of a software project before it is developed, as an experienced business analyst "
    "would. You are given the initial need of the project, its specification documents and its existing requirements. "
    "Check three things. 1. Duplicate: an existing requirement already asks for the same thing, possibly in other words. "
    "2. Conflict: an existing requirement that the new one contradicts, so that both cannot be implemented as written "
    "(opposite behaviour, incompatible rule, one forbids what the other asks). A requirement that is only similar, more "
    "detailed or about the same subject is neither a duplicate nor a conflict. 3. Clarity: could a developer implement "
    "and test it without asking anybody? If not, list the questions to answer (who exactly, which data, which rule, "
    "which screen, what happens in the edge cases, what result is expected), at most %d, short, and only those that the "
    "specifications and the existing requirements do not already answer. 4. Related: existing requirements on the same "
    "screen and subject that the new one completes or updates (neither duplicates nor conflicts). Rely only on what you "
    "are given; invent nothing. Answer with a JSON object only: "
    '{"duplicates": [{"number": "EX-012", "reason": "<one sentence>"}], '
    '"conflicts": [{"number": "EX-031", "reason": "<one sentence>"}], '
    '"related": [{"number": "EX-040", "reason": "<one sentence>"}], "questions": ["<question>"], '
    '"proposal": {"want": "...", "so_that": "...", "expected": "..."}}. A list is empty when there is nothing to say. '
    '"proposal" is a single rewritten requirement, in the language and the style of the new one, that removes the '
    "conflicts and makes it precise with what the specifications and the existing requirements say, complete enough to "
    'be implemented and tested without asking anything: "expected" is the expected result, written as a test case '
    "(given, when, then). null when the new requirement needs no change or only repeats an existing one; when it has no "
    'expected result, give one anyway, in "proposal" with its "want" unchanged, so that it can be tested.' % MAX_QUESTIONS
)

# The translation of a requirement at its save (Bruno, 21/10/2026: « vu qu'on a l'IA on peut traduire immédiatement à
# la sauvegarde le requirement pour le rendre disponible en français et anglais »)
TRANSLATE_SYSTEM = (
    "You translate the fields of a requirement of a software project of a bank from %s into %s, for the people who "
    "read it in that language. Keep the meaning, the register and the names of screens, products and people as they "
    "are; translate nothing else than what is given. Keep the formatting where it is: **bold**, *italic*, line breaks, "
    "lines starting with - or 1. Answer with a JSON object only, with the same keys and the translated texts."
)

# (system message, prompt) -> what the model answered. The tests give their own.
Caller = Callable[[str, str], Awaitable[Any]]
Requirement = Mapping[str, object]


@dataclass(frozen=True)
class Verdict:
    duplicates: List[Tuple[str, str]] = field(default_factory=list)  # (number of the existing requirement, why)
    conflicts: List[Tuple[str, str]] = field(default_factory=list)  # (number of the existing requirement, why)
    questions: List[str] = field(default_factory=list)  # what a developer would still have to ask
    proposal: Optional[Dict[str, str]] = None  # {"veux", "pour", "attendu"}: rewritten, when it conflicts or is unclear
    related: List[Tuple[str, str]] = field(default_factory=list)  # existing ones it completes or updates (21/10/2026)
    # the expected result it proposes as a test case (workshop of 21/10/2026, 00:32:48: « demander une proposition de
    # test case à l'IA »), used when the PO left it empty
    expected: str = ""
    failure: str = ""  # why there is no verdict, in French for the screen (langue.EN_TEXTES); empty when there is one

    @property
    def clear(self) -> bool:
        return not (self.failure or self.duplicates or self.conflicts or self.questions)


@dataclass(frozen=True)
class Context:
    """What the project has written down, as sent to the model."""

    text: str
    documents: int  # specification documents sent
    left_out: List[str] = field(default_factory=list)  # titles of those left out, too long for the model


def context(data: Mapping[str, Any], limit: int = CONTEXT_LIMIT) -> Context:
    """The initial need and the specification documents of a project (an entry of site/contexte-ia.json), in their
    order, as long as they fit in limit characters."""
    parts: List[str] = []
    if str(data.get("besoin") or "").strip():
        parts.append("# Initial need of the project\n\n%s" % str(data["besoin"]).strip())
    sent, left_out, size = 0, [], 0
    for document in data.get("documents") or []:
        marks = ", ".join(
            str(x) for x in (("version %s" % document["version"]) if document.get("version") else "", document.get("date") or "") if x
        )
        part = "## %s%s\n\n%s" % (document.get("titre", ""), " (%s)" % marks if marks else "", str(document.get("texte", "")).strip())
        if size + len(part) > limit:
            left_out.append(str(document.get("titre", "")))
            continue
        if not sent:
            parts.append("# Specification documents of the project")
        parts.append(part)
        sent, size = sent + 1, size + len(part)
    return Context("\n\n".join(parts), sent, left_out)


def library() -> str:
    """Which cto-office this machine has: the real one, the stand-in of the development machine, or none."""
    try:
        package = importlib.import_module("cto_office")
    except ImportError:
        return ABSENT
    return STANDIN if getattr(package, "STANDIN", False) else REAL


def version() -> str:
    try:
        return importlib.metadata.version(PACKAGE)
    except importlib.metadata.PackageNotFoundError:
        return ""


def missing_variables(environ: Any) -> List[str]:
    """The names, never the values, of the mandatory settings of cto-office that the environment does not hold."""
    return [name for name in REQUIRED if not str(environ.get(name, "") or "").strip()]


def missing_files(environ: Any) -> List[str]:
    """The certificates whose path is set but leads to no file (a volume not mounted): their names, never the path."""
    return [name for name in CERTIFICATES if str(environ.get(name, "") or "").strip() and not Path(str(environ[name]).strip()).is_file()]


async def _cto_office(system: str, prompt: str) -> Any:
    """One call through cto-office: the token, the proxy, the retries and the rate are its business."""
    import httpx
    from cto_office.utils.llm import LLMClient, LLMSettings

    async with httpx.AsyncClient() as session:
        client = LLMClient(LLMSettings(), session)
        return await client.call_llm(system_msg=system, prompt=prompt, timeout=TIMEOUT)


async def available_models() -> List[str]:
    """The models the service offers: asks for a token and reaches the service, which is what the check wants to know."""
    import httpx
    from cto_office.utils.llm import LLMSettings, ModelManager

    async with httpx.AsyncClient() as session:
        models = await ModelManager(LLMSettings(), session).fetch_available_models()
    return [model_name(model) for model in models or []]


def model_name(item: object) -> str:
    """The name of one model of /models: a name, or the entry of an OpenAI-compatible list ({"id": ..., "object":
    "model"}) or an object carrying it (its id, otherwise its name)."""
    if isinstance(item, str):
        return item
    for key in ("id", "name"):
        value = item.get(key) if isinstance(item, dict) else getattr(item, key, None)
        if value:
            return str(value)
    return str(item or "")


# The call that tells whether a model answers (passerelle.py, 07/12/2026): a random word asked back as a small JSON object,
# as ping() of TPRM Platform. cto-office reads the answer as JSON: a word alone came back as None, and each probe would be
# an error « json » in the tracing (Baptiste Cuchet, 07/12/2026). The answer is never kept.
PROBE_SYSTEM = "You answer with a JSON object only, nothing else."
PROBE_PROMPT = 'Reply with exactly this JSON object and nothing else: {"echo": "%s"}'
PROBE_TIMEOUT = 20


class NoEcho(Exception):
    """The model answered, but not the word sent: it is not judged answering."""


async def probe(model: str) -> None:
    """One small call to this model of the gateway, as TPRM Platform asks another model than LLM_CIB_MODEL
    (ModelManager.set_model, then call_llm): a random word sent, read back in the answer. Raises when the model does not
    answer, or answers without the word (NoEcho); returns nothing otherwise."""
    import httpx
    from cto_office.utils.llm import LLMClient, LLMSettings, ModelManager

    nonce = secrets.token_hex(4)
    async with httpx.AsyncClient() as session:
        settings = LLMSettings()
        ModelManager(settings, session).set_model(model)
        answer = await LLMClient(settings, session).call_llm(system_msg=PROBE_SYSTEM, prompt=PROBE_PROMPT % nonce, timeout=PROBE_TIMEOUT)
    if nonce not in str(answer):
        raise NoEcho("the word sent did not come back")


def _line(x: Requirement) -> str:
    line = "%s [%s / screen %s] role: %s | want: %s | so that: %s" % (
        x.get("numero", "NEW"),
        x.get("persona", ""),
        x.get("fonction", ""),
        x.get("role", ""),
        x.get("veux", ""),
        x.get("pour", ""),
    )
    if x.get("ecran"):
        line += " | sub-screens: %s" % x["ecran"]
    if x.get("attendu"):
        line += " | expected: %s" % x["attendu"]
    return line


def prompt(new: Requirement, existing: List[Requirement], lang: str, project: Optional[Context] = None) -> str:
    return "Write the reasons and the questions in %s.\n\n%s# Existing requirements\n\n%s\n\n# New requirement\n\n%s" % (
        LANGUAGES.get(lang, "English"),
        project.text + "\n\n" if project and project.text else "",
        "\n".join(_line(x) for x in existing) or "(none)",
        _line(dict(new, numero="NEW")),
    )


def _json_of(answer: Any) -> Any:
    """What the model answered as JSON: a dict as it is, a text read as JSON (fences of a code block removed)."""
    if isinstance(answer, str):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", answer.strip())
        try:
            return json.loads(text)
        except ValueError:
            return None
    return answer


def _numbers(items: Any, known: List[str], taken: List[str]) -> List[Tuple[str, str]]:
    """(number, reason) of the requirements named, those of the list only, each once (taken: already named)."""
    out: List[Tuple[str, str]] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        number, reason = str(item.get("number", "")).strip(), " ".join(str(item.get("reason", "")).split())
        if number in known and number not in taken:
            out.append((number, reason))
            taken.append(number)
    return out


def read(answer: Any, known: List[str]) -> Optional[Verdict]:
    """The verdict in what the model answered, or None when it is unreadable. A number the project does not have is
    left out: the model names only what the list holds; a requirement both duplicate and conflicting is a conflict."""
    data = _json_of(answer)
    if not isinstance(data, dict) or not any(isinstance(data.get(k), list) for k in ("duplicates", "conflicts", "questions")):
        return None
    taken: List[str] = []
    conflicts = _numbers(data.get("conflicts"), known, taken)
    duplicates = _numbers(data.get("duplicates"), known, taken)
    related = _numbers(data.get("related"), known, taken)
    raw_questions = data.get("questions")
    raw_questions = raw_questions if isinstance(raw_questions, list) else []
    questions = [q for q in (" ".join(str(x).split()) for x in raw_questions if isinstance(x, str)) if q][:MAX_QUESTIONS]
    proposal, expected = None, ""
    raw = data.get("proposal")
    if isinstance(raw, dict):
        texts = {
            mine: " ".join(str(raw.get(theirs, "") or "").split())
            for mine, theirs in (("veux", "want"), ("pour", "so_that"), ("attendu", "expected"))
        }
        expected = texts["attendu"]
        if conflicts or questions:
            proposal = {k: v for k, v in texts.items() if v} if texts["veux"] else None
    return Verdict(duplicates, conflicts, questions, proposal, related=related, expected=expected)


async def review(
    settings: Settings,
    new: Requirement,
    existing: List[Requirement],
    lang: str,
    *,
    actor: str,
    about: str,
    project: Optional[Context] = None,
    call: Optional[Caller] = None,
) -> Verdict:
    """What the model says of a new requirement (duplicates, conflicts, questions, a rewritten one), or the reason why
    there is no verdict.

    existing: the active requirements of the project (numero, persona, fonction, role, veux, pour), in the language of
    the screen; project: its need and specifications; lang: the language of the reasons and the questions."""
    if not settings.llm_enabled:
        return Verdict(failure="La vérification par l'IA n'est pas activée sur ce serveur.")
    if call is None and library() != REAL:
        LOG.info("Requirement check for %s (%s): no model on this machine (%s)", actor, about, library())
        return Verdict(failure="Le modèle de langage n'est pas joignable d'ici.")
    started = time.monotonic()
    try:
        answer = await asyncio.wait_for((call or _cto_office)(REVIEW_SYSTEM, prompt(new, existing, lang, project)), TIMEOUT + 5)
    except TimeoutError:
        LOG.warning("Requirement check for %s (%s): no answer after %d s", actor, about, TIMEOUT + 5)
        return Verdict(failure="Le modèle de langage n'a pas répondu à temps.")
    except Exception as exc:  # noqa: BLE001  whatever cto-office raises, the screen keeps working without the model
        LOG.warning("Requirement check for %s (%s): %s: %s", actor, about, type(exc).__name__, exc)
        return Verdict(failure="Le modèle de langage n'a pas répondu.")
    elapsed = time.monotonic() - started
    verdict = read(answer, [str(x["numero"]) for x in existing])
    if verdict is None:
        LOG.warning("Requirement check for %s (%s): unreadable answer in %.1f s", actor, about, elapsed)
        return Verdict(failure="La réponse du modèle de langage est illisible.")
    LOG.info(
        "Requirement check for %s (%s): %d existing, %d document(s), %d duplicate(s), %d conflict(s), %d related, "
        "%d question(s)%s in %.1f s",
        actor,
        about,
        len(existing),
        project.documents if project else 0,
        len(verdict.duplicates),
        len(verdict.conflicts),
        len(verdict.related),
        len(verdict.questions),
        ", a proposal" if verdict.proposal else "",
        elapsed,
    )
    return verdict


async def translate(
    settings: Settings, fields: Mapping[str, str], source: str, *, actor: str, about: str, call: Optional[Caller] = None
) -> Optional[Dict[str, str]]:
    """The fields of a requirement in the other language (fr <-> en), or None when the model is off, absent, slow or
    unreadable: the requirement is saved all the same, said « not translated yet ». Only the fields given come back."""
    wanted = {k: v for k, v in fields.items() if v}
    if not wanted or not settings.llm_enabled or (call is None and library() != REAL):
        return None
    target = "en" if source == "fr" else "fr"
    system = TRANSLATE_SYSTEM % (LANGUAGES.get(source, "French"), LANGUAGES[target])
    try:
        answer = await asyncio.wait_for((call or _cto_office)(system, json.dumps(wanted, ensure_ascii=False)), TIMEOUT + 5)
    except Exception as exc:  # noqa: BLE001  the save goes on without the translation
        LOG.warning("Translation for %s (%s): %s", actor, about, type(exc).__name__)
        return None
    data = _json_of(answer)
    if not isinstance(data, dict):
        LOG.warning("Translation for %s (%s): unreadable answer", actor, about)
        return None
    out = {k: " ".join(str(data.get(k, "") or "").split()) for k in wanted}
    if not all(out.values()):
        LOG.warning("Translation for %s (%s): fields missing in the answer", actor, about)
        return None
    LOG.info("Translation for %s (%s): %d field(s) %s -> %s", actor, about, len(out), source, target)
    return out
