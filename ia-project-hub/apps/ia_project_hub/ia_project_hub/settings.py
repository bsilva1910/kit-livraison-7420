"""Settings of IA Project Hub: the common ones of bnp-shared (environment, sign-in, database, data folder...), read
from the environment and the .env file, and one of its own:

    HUB_LIENS_EN_LIGNE   the hub served online (caravelio.net, 30/09/2026): "depot=https://...,depot=https://..." gives
                         the online address of each deliverable; a deliverable not named has none, its link is taken
                         out. Empty (the workstation, the server of the bank): the links of the pages stay as written.
    HUB_MONITORING       applications shown on the Monitoring page besides those of the projects (01/10/2026; the
                         projects come by themselves since 21/10/2026): "Name=https://...,Name=https://..." in this
                         order; each one is read at its /health/details with MONITORING_TOKEN, the token shared by the
                         applications of the server (bnp-shared).
    HUB_RELEASE          the Release page (21/10/2026): on by itself in production (ENVIRONMENT=PROD), on elsewhere
                         with 1 (a trial on the development server). The zips and a-livrer.json, read by the Jenkins
                         job of the integrator, are in DATA_DIR/releases (no address, no token since 26/10/2026).
    HUB_SYNC_KEY         the key that signs the export of the requirements and checks it on the other hub (Tech admin >
                         Synchronisation, 26/10/2026): the same on both servers, at least 32 characters
                         (ia-project-hub new-secret). Empty, nothing is exported or imported.
    TECH_ADMINS          the UIDs (of the SSO) of the technical administrators, separated by commas (20/10/2026, as
                         GovCo): they manage the access rights (Tech admin menu) and the links of the projects; the
                         Access rights screen shows them and never changes them.
    LLM_ENABLED          the language model of the bank checks a new requirement against the existing ones (19/10/2026,
                         llm.py). Off unless asked; its own settings (LLM_CIB_API_URL, LLM_CIB_MODEL...) are read by
                         cto-office itself, never here.

Internal addresses are never written in the code: the delivery script replaces the generic placeholders with the real
values.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Tuple

from bnp_shared.auth import normalise_login
from bnp_shared.config import CoreSettings, core_values, read_values

APP = "ia_project_hub"
YES = ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings(CoreSettings):
    app: str = APP
    database_url: str = "sqlite:///data/ia_project_hub.db"
    liens_en_ligne: str = ""  # HUB_LIENS_EN_LIGNE
    monitoring: str = ""  # HUB_MONITORING
    llm_enabled: bool = False  # LLM_ENABLED
    tech_admins_raw: str = ""  # TECH_ADMINS
    release_asked: bool = False  # HUB_RELEASE
    sync_key: str = ""  # HUB_SYNC_KEY

    @property
    def own_env(self) -> str:
        """The environment of the applications this hub reads (07/12/2026, Bruno: « le dev regarde que la dev et la prod
        regarde que la prod »): its own, DEMO read as the dev; Release and the dev / prod sync read both all the same."""
        return "prod" if self.is_production else {"demo": "dev"}.get(self.env, self.env)

    @property
    def release_enabled(self) -> bool:
        """The Release page: in production, or when HUB_RELEASE asks for it; never online."""
        return (self.is_production or self.release_asked) and self.online_links is None

    @property
    def tech_admins(self) -> List[str]:
        """The UIDs of TECH_ADMINS (or logins of the SSO), written as the SSO gives them (bnp_shared.auth.normalise_login)."""
        logins = (normalise_login(part) for part in self.tech_admins_raw.split(","))
        return list(dict.fromkeys(login for login in logins if login))

    @property
    def online_links(self) -> Optional[Dict[str, str]]:
        """{depot: online address}, or None when the hub is not served online (the links stay as written)."""
        if not self.liens_en_ligne.strip():
            return None
        pairs = (part.split("=", 1) for part in self.liens_en_ligne.split(",") if "=" in part)
        return {depot.strip(): url.strip() for depot, url in pairs if depot.strip() and url.strip()}

    @property
    def monitored(self) -> List[Tuple[str, str]]:
        """[(name, address)] of the applications on the Monitoring page, in the order of the setting."""
        pairs = (part.split("=", 1) for part in self.monitoring.split(",") if "=" in part)
        return [(name.strip(), url.strip()) for name, url in pairs if name.strip() and url.strip()]


def load_settings(environ: Optional[Mapping[str, str]] = None, env_file: Optional[Path] = None) -> Settings:
    """Build the settings. Real environment variables win over the .env file."""
    values = read_values(environ, env_file)
    return Settings(
        **core_values(APP, values),
        liens_en_ligne=values.get("HUB_LIENS_EN_LIGNE", ""),
        monitoring=values.get("HUB_MONITORING", ""),
        llm_enabled=(values.get("LLM_ENABLED") or "").strip().lower() in YES,
        tech_admins_raw=values.get("TECH_ADMINS", ""),
        release_asked=(values.get("HUB_RELEASE") or "").strip().lower() in YES,
        sync_key=(values.get("HUB_SYNC_KEY") or "").strip(),
    )
