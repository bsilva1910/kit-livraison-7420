"""The little man on the CTO Office Portal, a door of the advent calendar (15 December 2026, Bruno: « mini moi »): a
button anybody sees opens the interview of agent.py, which only a shortcut opened on the pages of the hub.

Before the 15th the tech admin alone sees it there, in preview; never online. Nobody signed in (the portal is open to
all): the button goes to the SSO and comes back with the window open. A model that is off: the button stays and says so.
"""

from __future__ import annotations

from datetime import date
from typing import Dict, Optional

from ia_project_hub import agent, avent, llm
from ia_project_hub.access import User
from ia_project_hub.settings import Settings

DAY = 15  # its door: Tuesday 15 December 2026
OPEN = "bruno"  # /portal?bruno=1 opens the window (the link of the door, the way back from the SSO)


def shown(today: date, preview: bool = False) -> bool:
    return preview or avent.revealed(DAY, today)


def on_portal(
    settings: Settings, user: Optional[User], today: date, users_view: bool, call: Optional[llm.Caller], sign_in: str
) -> Optional[Dict[str, object]]:
    """What the button of the portal needs, None when it does not show. users_view: the tech admin looks as the users do."""
    preview = not avent.revealed(DAY, today)
    tech = user is not None and user.is_tech_admin and not users_view
    if settings.online_links is not None or not shown(today, tech):
        return None
    return {"apercu": preview, "connexion": sign_in if user is None and agent.available(settings, call) else ""}
