"""The advent calendar of the IA Factory (Bruno, 30/11/2026: « un calendrier de l'avent de l'IA factory, avec des
petites portes qui s'ouvrent et qui affichent des nouveautés de l'IA factory tous les jours », at /adventcalendar).

Twenty-one doors from the 1st to the 24th of December 2026, one a day and one for each weekend
(Bruno, 03/12/2026: « merger les cases du weekend »), each one a novelty of the IA Factory that can be built in a
day; the 2nd is the seasonal theme (Bruno: « on pourra mettre en 2 le thème saisonnier »), the 22nd the Data Platform,
the 24th, the finale, the greeting card. A door opens on its day, Paris time (the TZ of the image): the server writes nothing of a door before its day, so its content cannot be read in the page. A tech admin previews them
all (?apercu=1). The first door is the CTO Office Portal (/portal, Bruno: « la case 1 serait le lien vers /portal »).

    DAYS     the doors, with their day (jour, and fin for two days), in French and in English: title, tagline, text, for whom, link (a path of the hub) or none;
             facultative: steps (etapes), a text after them (suite), the label of the button (bouton), a project
             whose Prod link the button opens (prod)
    doors    the doors of a day, each open or not, with its content only when it is open
    PLACES   where each door sits on the board, out of order as on a real calendar
"""

from __future__ import annotations

from datetime import date
from typing import Dict, List, Mapping, Optional, Set, Tuple, cast

YEAR = 2026
MONTH = 12

Door = Dict[str, object]

# fmt: off
DAYS: List[Dict[str, object]] = [
    {"jour": 1,
     "fr": ("CTO Office Portal", "Votre cadeau : une seule adresse pour toutes nos applications.",
            "Vous cherchez le lien de TPRM Platform, le guide de HC Monitoring ou à qui demander un accès ? Le portail rassemble toutes les applications de l'IA Factory en production : pour chacune, à quoi elle sert, pour qui, son guide et, connecté, si vous y avez déjà accès. Ouvert à tous, sans se connecter : gardez-le en favori.",
            "Tout le monde"),
     "en": ("CTO Office Portal", "Your gift: one address for all our applications.",
            "Looking for the link to TPRM Platform, the guide of HC Monitoring or who to ask for access? The portal gathers every application of the IA Factory in production: for each one, what it is for, who it is for, its guide and, signed in, whether you already have access. Open to everybody, no sign-in needed: bookmark it.",
            "Everybody"),
     "bouton": {"fr": "Ouvrir mon cadeau", "en": "Open my gift"},
     "lien": "/portal"},
    {"jour": 2,
     "fr": ("Le thème de Noël", "Neige et rennes sur vos applications, en trois clics.",
            "Le hub et les applications de l'IA Factory passent en tenue de fête. Pour l'activer :",
            "Tout le monde"),
     "en": ("The Christmas theme", "Snow and reindeer on your applications, in three clicks.",
            "The hub and the applications of the IA Factory dress up for the holidays. To turn it on:",
            "Everybody"),
     "etapes": {"fr": ["Cliquez sur votre avatar, en haut à droite.",
                       "Dans **Thème**, choisissez **Saison**.",
                       "L'en-tête passe en tenue de Noël. Votre choix est gardé sur ce navigateur."],
                "en": ["Click your avatar, at the top right.",
                       "Under **Theme**, pick **Seasonal**.",
                       "The header dresses up for Christmas. Your choice is kept in this browser."]},
     "suite": {"fr": "À refaire une fois dans chaque application de l'IA Factory : chacune garde son propre choix. Pour revenir en arrière, choisissez Clair ou Sombre.",
               "en": "To do once in each application of the IA Factory: each one keeps its own choice. To go back, pick Light or Dark."},
     "lien": None},
    {"jour": 3,
     "fr": ("La météo des applications", "Disponible, perturbée ou indisponible : l'état de nos applications, sur le portail.",
            "Sur chaque carte du CTO Office Portal, un badge dit si l'application de production répond, et depuis quand elle ne répond plus. Une maintenance prévue est annoncée à l'avance, un incident en cours aussi, et une page Météo fait le point sur toutes les applications d'un coup d'oeil.",
            "Tout le monde"),
     "en": ("The applications weather", "Available, disrupted or down: the state of our applications, on the portal.",
            "On each card of the CTO Office Portal, a badge says whether the production application answers, and since when it no longer does. A planned maintenance is announced ahead, an incident in progress too, and a Weather page sums up all the applications at a glance.",
            "Everybody"),
     "bouton": {"fr": "Voir la météo", "en": "See the weather"},
     "lien": "/portal/meteo"},
    {"jour": 4,
     "fr": ("La neige à la demande", "Tapez neige ou snow, et il neige sur nos applications.",
            "Sur n'importe quel écran du hub et des applications de l'IA Factory en production, jusqu'au 24 décembre :",
            "Tout le monde"),
     "en": ("Snow on demand", "Type snow or neige, and it snows on our applications.",
            "On any screen of the hub and of the IA Factory applications in production, until the 24th of December:",
            "Everybody"),
     "etapes": {"fr": ["Cliquez sur le fond de la page (pas dans un champ ni dans la barre d'adresse).",
                       "Tapez **neige** ou **snow**, au choix.",
                       "La neige tombe dix secondes, puis s'arrête toute seule."],
                "en": ["Click the background of the page (not in a field nor in the address bar).",
                       "Type **snow** or **neige**, as you like.",
                       "Snow falls for ten seconds, then stops by itself."]},
     "suite": {"fr": "Un collègue qui doute ? Faites-lui la démonstration.",
               "en": "A colleague who doubts it? Show them."},
     "lien": None},
    {"jour": 5, "fin": 6,
     "fr": ("Le sapin de l'IA Factory", "Accrochez votre boule et votre vœu sur notre sapin.",
            "Un sapin pour toute l'équipe, sur sa page à lui, dans le menu du calendrier. Chacun y accroche sa boule :",
            "Tout le monde"),
     "en": ("The IA Factory tree", "Hang your bauble and your wish on our tree.",
            "One tree for the whole team, on a page of its own, in the menu of the calendar. Everybody hangs their bauble on it:",
            "Everybody"),
     "etapes": {"fr": ["Choisissez la couleur de votre boule.",
                       "Écrivez votre vœu, **80 caractères** au plus.",
                       "Accrochez-la : elle s'allume au milieu de celles des collègues. Au survol, chaque boule dit son vœu et qui l'a écrit."],
                "en": ["Pick the colour of your bauble.",
                       "Write your wish, **80 characters** at most.",
                       "Hang it: it lights up among those of your colleagues. On hover, each bauble says its wish and who wrote it."]},
     "suite": {"fr": "Une boule par personne : vous pouvez changer la vôtre tout le mois. Revenez voir le sapin se remplir.",
               "en": "One bauble per person: you can change yours all month long. Come back to see the tree fill up."},
     "bouton": {"fr": "Aller au sapin", "en": "Go to the tree"},
     "lien": "/adventcalendar/sapin"},
    {"jour": 7,
     "fr": ("La boîte à idées", "Votre idée, une boule sur le sapin.",
            "Une idée pour une application, ou pour une nouvelle ? Accrochez-la au sapin :",
            "Tout le monde"),
     "en": ("The idea box", "Your idea, a ball on the tree.",
            "An idea for an application, or for a new one? Hang it on the tree:",
            "Everybody"),
     "etapes": {"fr": ["Écrivez votre idée **en une phrase**, et choisissez l'application concernée.",
                       "Dites **« Moi aussi »** sur les idées des collègues qui vous plaisent.",
                       "Revenez lire **la réponse du PO** : à l'étude, retenue ou non retenue."],
                "en": ["Write your idea **in one sentence**, and pick the application concerned.",
                       "Say **“Me too”** on the ideas of your colleagues you like.",
                       "Come back to read **the answer of the PO**: under study, kept or not kept."]},
     "suite": {"fr": "Chaque idée est signée et lue de tous. Vous pouvez la modifier ou la retirer.",
               "en": "Every idea is signed and read by everybody. You can change it or take it back."},
     "bouton": {"fr": "Ouvrir la boîte à idées", "en": "Open the idea box"},
     "lien": "/portal/idees"},
    {"jour": 8,
     "fr": ("Votre avis en un clic", "Un pouce levé ou baissé, et un mot si vous voulez.",
            "Une application vous fait gagner du temps, ou vous agace ? Dites-le sur le CTO Office Portal :",
            "Utilisateurs des applications"),
     "en": ("Your feedback in one click", "Thumbs up or down, and a word if you like.",
            "Does an application save you time, or annoy you? Say so on the CTO Office Portal:",
            "Users of the applications"),
     "etapes": {"fr": ["Trouvez la carte de l'application.",
                       "Cliquez sur le **pouce levé** ou le **pouce baissé** : c'est enregistré.",
                       "Si vous voulez, **ajoutez un mot** : ce qui vous plaît, ce qui vous manque."],
                "en": ["Find the card of the application.",
                       "Click **thumbs up** or **thumbs down**: it is saved.",
                       "If you like, **add a word**: what you enjoy, what you miss."]},
     "suite": {"fr": "Un avis par personne et par application, que vous pouvez changer ou retirer. Le PO de l'application et le tech admin le lisent, avec votre nom et sa date. Et chaque mois, sur ses cinq premiers jours (ce mois-ci, du 8 au 12), trois questions en étoiles pour dire si vous êtes content.",
               "en": "One feedback per person and per application, which you can change or take back. The PO of the application and the tech admin read it, with your name and its date. And every month, on its first five days (this month, from the 8th to the 12th), three questions in stars to say whether you are happy."},
     "bouton": {"fr": "Donner mon avis", "en": "Give my feedback"},
     "lien": "/portal"},
    {"jour": 9,
     "fr": ("Votre personnage de Noël", "Six questions, et une tête pour votre badge.",
            "Lutin, renne ou pain d'épices ? Répondez au quiz : votre personnage remplace vos initiales dans le badge du compte.",
            "Tout le monde"),
     "en": ("Your Christmas character", "Six questions, and a face for your badge.",
            "Elf, reindeer or gingerbread? Take the quiz: your character replaces your initials in the account badge.",
            "Everybody"),
     "suite": {"fr": "Le quiz se refait et les initiales reviennent depuis le menu du compte.",
               "en": "Take the quiz again, or go back to your initials, from the account menu."},
     "bouton": {"fr": "Faire le quiz", "en": "Take the quiz"},
     "lien": "/adventcalendar/personnage"},
    {"jour": 10,
     "fr": ("Une question au PO", "Demandez, le PO répond, et tout le monde en profite.",
            "Sur la carte de chaque application du portail, posez votre question à son PO. Si elle a déjà sa réponse, vous la voyez aussitôt. Sinon le PO vous répond sur le portail, et peut publier la réponse dans les questions fréquentes, sans votre nom.",
            "Tout le monde"),
     "en": ("A question for the PO", "You ask, the PO answers, and everybody benefits.",
            "On the card of each application of the portal, ask its PO your question. If it is already answered, you see it at once. Otherwise the PO answers you on the portal, and may publish the answer in the frequent questions, without your name.",
            "Everybody"),
     "bouton": {"fr": "Ouvrir le portail", "en": "Open the portal"},
     "lien": "/portal"},
    {"jour": 11,
     "fr": ("L'élection", "Votez pour vos portes préférées.",
            "Trois coeurs par personne, à donner sous les portes de ce calendrier :",
            "Tout le monde"),
     "en": ("The election", "Vote for your favourite doors.",
            "Three hearts per person, to give below the doors of this calendar:",
            "Everybody"),
     "etapes": {"fr": ["Donnez un coeur à chacune de vos **trois portes préférées**, parmi celles déjà ouvertes.",
                       "Changez d'avis ? Reprenez un coeur et donnez-le ailleurs, jusqu'au **vendredi 18** au soir.",
                       "Le podium s'affiche en tête du calendrier le **lundi 21**."],
                "en": ["Give a heart to each of your **three favourite doors**, among those already open.",
                       "Changed your mind? Take a heart back and give it elsewhere, until **Friday the 18th** in the evening.",
                       "The podium stands at the head of the calendar on **Monday the 21st**."]},
     "suite": {"fr": "Votre vote reste secret, et personne ne voit les totaux avant le 21.",
               "en": "Your vote stays secret, and nobody sees the totals before the 21st."},
     "lien": None},
    {"jour": 12, "fin": 13,
     "fr": ("La tournée des livraisons", "Soixante-quinze secondes pour tout livrer avant l'aube.",
            "Le village dort, les maisons allument leur bougie. Chargez la luge à l'atelier, livrez le bon paquet à la bonne maison et gardez un œil sur les renards. Les dix meilleurs livreurs entrent au classement.",
            "Tout le monde"),
     "en": ("The delivery round", "Seventy-five seconds to deliver everything before dawn.",
            "The village is asleep and the houses light their candles. Load the sledge at the workshop, bring the right parcel to the right house and watch out for the foxes. The ten best drivers enter the ranking.",
            "Everybody"),
     "bouton": {"fr": "Jouer", "en": "Play"},
     "lien": "/adventcalendar/tournee"},
    {"jour": 14,
     "fr": ("Signaler un problème", "Un bouton sur chaque écran, et l'équipe a tout ce qu'il faut.",
            "Un mot suffit : l'écran, la version et l'heure partent avec lui, à l'équipe et au PO de l'application.",
            "Tout le monde"),
     "en": ("Report a problem", "A button on every screen, and the team has all it needs.",
            "One word is enough: the screen, the version and the time go with it, to the team and the PO of the application.",
            "Everybody"),
     "lien": None},
    {"jour": 15,
     "fr": ("Mini moi", "Une idée d'application ? Il demande du boulot.",
            "Bruno existe en version de poche. Racontez-lui votre idée : quelques questions, et si elle tient la route, elle part à l'équipe, besoin rédigé ; vous seul la voyez tant qu'elle n'est pas validée. Interrompu ? Il reprend où vous en étiez.",
            "Tout le monde"),
     "en": ("Mini me", "Got an idea for an application? He is looking for work.",
            "Bruno now comes in pocket size. Tell him your idea: a few questions, and if it holds up it goes to the team with its need written down; only you see it until it is accepted. Interrupted? He picks up where you left off.",
            "Everybody"),
     "bouton": {"fr": "Parler à Bruno", "en": "Talk to Bruno"},
     "lien": "/portal?bruno=1"},
    {"jour": 16,
     "fr": ("Mes préférences partout", "Votre langue et votre thème, choisis une seule fois.",
            "Ce que vous choisissez dans une application vous suit dans toutes les autres.",
            "Tout le monde"),
     "en": ("My preferences everywhere", "Your language and your theme, chosen only once.",
            "What you choose in one application follows you in all the others.",
            "Everybody"),
     "lien": None},
    {"jour": 17,
     "fr": ("Quoi de neuf ?", "Ce qui change dans nos applications, jour par jour.",
            "Le CTO Office Portal garde le journal de nos applications : chaque mise en production avec ce qu'elle vous apporte, et les incidents terminés. Une application vous intéresse plus que les autres ? Ne gardez qu'elle. Après une mise à jour, trois lignes vous le disent à l'ouverture.",
            "Tout le monde"),
     "en": ("What's new?", "What changes in our applications, day by day.",
            "The CTO Office Portal keeps the journal of our applications: each release to production with what it brings you, and the incidents that are over. One application matters more to you? Keep only that one. After an update, three lines tell you when you open it.",
            "Everybody"),
     "bouton": {"fr": "Lire le journal", "en": "Read the journal"},
     "lien": "/portal/nouveautes"},
    {"jour": 18,
     "fr": ("L'IA à la banque", "Le bon outil, pour le bon usage.",
            "Écrire, résumer, traduire, chercher, coder, analyser : une carte par outil dit à quoi il sert, comment l'obtenir, et ce qu'on peut y mettre ou non. Avec les règles d'or, et nos applications qui utilisent déjà l'IA.",
            "Tout le monde"),
     "en": ("AI at the bank", "The right tool for the right use.",
            "Write, summarise, translate, search, code, analyse: one card per tool says what it is for, how to get it, and what you may put in it or not. With the golden rules, and our applications that already use AI.",
            "Everybody"),
     "bouton": {"fr": "Trouver mon outil", "en": "Find my tool"},
     "lien": "/portal/ia"},
    {"jour": 19, "fin": 20,
     "fr": ("Demander un accès", "Une application vous manque ? Demandez-la à son PO.",
            "Sur la carte d'une application que vous n'avez pas encore, dites en un mot pourquoi vous en avez besoin. Le PO accepte ou refuse, puis ouvre lui-même l'accès dans son application. Vous suivez l'état de votre demande sur la carte.",
            "Tout le monde"),
     "en": ("Ask for access", "Missing an application? Ask its PO.",
            "On the card of an application you do not have yet, say in a word why you need it. The PO accepts or refuses, then opens the access in the application themselves. You follow your request on the card.",
            "Everybody"),
     "bouton": {"fr": "Ouvrir le portail", "en": "Open the portal"},
     "lien": "/portal"},
    {"jour": 21,
     "fr": ("Nos applications en chiffres", "Combien nous sommes à les utiliser, et le podium de l'élection.",
            "Combien nous sommes à utiliser nos applications, jour après jour, jamais qui. Et en tête de ce calendrier, le podium de vos portes préférées.",
            "Tout le monde"),
     "en": ("Our applications in figures", "How many of us use them, and the podium of the election.",
            "How many of us use our applications, day after day, never who. And at the head of this calendar, the podium of your favourite doors.",
            "Everybody"),
     "bouton": {"fr": "Voir les chiffres", "en": "See the figures"},
     "lien": "/portal/usage"},
    {"jour": 22,
     "fr": ("Data Platform", "La visite guidée de la Data Platform.",
            "Les données de la banque chargées une seule fois, servies à toutes nos applications. Suivez le guide :",
            "Tout le monde"),
     "en": ("Data Platform", "The guided tour of the Data Platform.",
            "The bank's data loaded only once, served to all our applications. Follow the guide:",
            "Everybody"),
     "etapes": {"fr": ["**Universes** : l'accueil, les univers de données avec leur propriétaire, leur steward et leur qualité ; cherchez un objet, un champ ou un terme depuis l'en-tête.",
                       "**Integrate** : chaque source, ses liaisons par environnement, ses chargements et les lignes mises de côté.",
                       "**Model** : les objets métier et leurs liens dessinés, d'où vient chaque champ et qui le lit.",
                       "**Quality** : six dimensions mesurées à chaque chargement, des anomalies qui s'ouvrent et se ferment seules.",
                       "**Publish** : les abonnements, chaque application ne lit que les champs et les lignes accordés.",
                       "**Govern** : le glossaire, la certification et les politiques."],
                "en": ["**Universes**: the home page, the data universes with their owner, their steward and their quality; search an object, a field or a term from the header.",
                       "**Integrate**: each source, its connections per environment, its loads and the rows set aside.",
                       "**Model**: the business objects and their links drawn, where each field comes from and who reads it.",
                       "**Quality**: six dimensions measured at each load, anomalies that open and close by themselves.",
                       "**Publish**: the subscriptions, each application reading only the fields and rows granted.",
                       "**Govern**: the glossary, the certification and the policies."]},
     "bouton": {"fr": "Commencer la visite", "en": "Start the tour"},
     "prod": "data",  # the Prod link of the Data Platform set in the hub, read when the page is served
     "lien": "/projets/data.html"},  # without it, the page of the project
    {"jour": 23,
     "fr": ("Vrai ou faux : l'IA", "Dix affirmations, votre verdict.",
            "Répondez à chacune, lisez l'explication, et découvrez combien de collègues se sont trompés.",
            "Tout le monde"),
     "en": ("True or false: AI", "Ten statements, your verdict.",
            "Answer each one, read the explanation, and find out how many colleagues got it wrong.",
            "Everybody"),
     "bouton": {"fr": "Commencer", "en": "Start"},
     "lien": "/adventcalendar/vrai-ou-faux"},
    {"jour": 24,
     "fr": ("La carte de vœux", "Un mot pour vous, et un regard sur 2027.",
            "L'équipe de l'IA Factory vous a écrit une carte. Ouvrez-la : le sapin y porte vos boules, et les lumières de 2027 brillent au loin.",
            "Tout le monde"),
     "en": ("The greeting card", "A word for you, and a glimpse of 2027.",
            "The IA Factory team wrote you a card. Open it: the tree wears your baubles, and the lights of 2027 shine far away.",
            "Everybody"),
     "suite": {"fr": "Vous pouvez l'enregistrer en image : personne n'y est nommé.",
               "en": "You can save it as an image: nobody is named in it."},
     "bouton": {"fr": "Ouvrir ma carte", "en": "Open my card"},
     "lien": "/adventcalendar/voeux"},
]
# fmt: on

# Where each day sits on the board (row-major), out of order as on a real calendar; no hole, whether the board has six
# columns or four (tests/test_avent.py lays it out as the grid does: in four columns the 24th takes a third row)
PLACES = [7, 10, 22, 16, 21, 4, 1, 18, 11, 12, 24, 14, 3, 19, 17, 9, 23, 5, 15, 8, 2]
BIG = {24}  # two columns by two rows
WIDE = {1, 14, 22}  # two columns, like the doors of two days
LAST = 24
BY_DAY: Dict[int, Door] = {cast(int, door["jour"]): door for door in DAYS}


def revealed(day: int, today: date) -> bool:
    """Whether the day of December 2026 is reached (a door, or what it brings to the page: the tree of the 5th)."""
    return today >= date(YEAR, MONTH, day)


def last_day(day: int) -> int:
    """The last day of the door that opens on that day: the next one for a door of two days (a weekend)."""
    return cast(int, BY_DAY[day].get("fin") or day)


def label(day: int) -> str:
    """The number on a door: « 7 », « 12-13 » for a door of two days."""
    return str(day) if last_day(day) == day else "%d-%d" % (day, last_day(day))


def opened_until(today: date) -> int:
    """The last day reached: 0 before the 1st of December, 24 from the 24th."""
    if (today.year, today.month) < (YEAR, MONTH):
        return 0
    if (today.year, today.month) > (YEAR, MONTH):
        return LAST
    return min(today.day, LAST)


def current(today: date) -> str:
    """The label of the last door open, empty before the first one."""
    reached = [day for day in BY_DAY if day <= opened_until(today)]
    return label(max(reached)) if reached else ""


def doors(today: date, lang: str, base: str = "", preview: bool = False, prod: Optional[Mapping[str, str]] = None) -> List[Door]:
    """The doors in their place on the board. An open door carries its content; a closed one its number and day only
    (« aujourd'hui » is the door of the day). preview: every door open (a tech admin). prod: {project: its Prod link},
    the link of a door that names a project ("prod"), else its own link."""
    until = LAST if preview else opened_until(today)
    out: List[Door] = []
    for day in PLACES:
        found = BY_DAY[day]
        door: Door = {
            "jour": day,
            "numero": label(day),
            "ouverte": day <= until,
            "du_jour": (today.year, today.month) == (YEAR, MONTH) and day <= today.day <= last_day(day),
            "taille": "grande" if day in BIG else "large" if day in WIDE or last_day(day) > day else "",
        }
        if door["ouverte"]:
            said = cast(Tuple[str, str, str, str], found["en" if lang == "en" else "fr"])
            titre, accroche, texte, pour = said
            lien = cast(Optional[str], found["lien"])
            if preview and lien and lien.startswith("/adventcalendar/"):  # a page still closed, previewed as well
                lien += "?apercu=1"
            said_lang = "en" if lang == "en" else "fr"
            etapes = cast(Dict[str, List[str]], found.get("etapes") or {}).get(said_lang, [])
            suite = cast(Dict[str, str], found.get("suite") or {}).get(said_lang, "")
            bouton = cast(Dict[str, str], found.get("bouton") or {}).get(said_lang, "")
            link = (prod or {}).get(str(found.get("prod") or ""), "") or (base + lien if lien else "")
            door.update(titre=titre, accroche=accroche, texte=texte, pour=pour, lien=link, etapes=etapes, suite=suite, bouton=bouton)
        out.append(door)
    return out


def prod_wanted(today: date, preview: bool = False) -> Set[str]:
    """The projects whose Prod link an open door gives (the 22nd: the Data Platform), so that the addresses are read
    only once such a door is open."""
    until = LAST if preview else opened_until(today)
    return {str(door["prod"]) for day, door in BY_DAY.items() if day <= until and door.get("prod")}


def next_day(today: date) -> Optional[date]:
    """The day the next door opens, none once they are all open."""
    coming = [day for day in BY_DAY if day > opened_until(today)]
    return date(YEAR, MONTH, min(coming)) if coming else None


def on_portal(today: date) -> bool:
    """Whether the CTO Office Portal leads to the calendar: from the 1st of December, its first door being the portal
    itself (Bruno: « après on aura accès au calendrier depuis le portail »), to the end of the month."""
    return (today.year, today.month) == (YEAR, MONTH)
