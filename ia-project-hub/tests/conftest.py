"""Ce que chaque test partage : aucune application n'est lue sur le réseau par la météo du CTO Office Portal (porte 3 du
calendrier de l'avent) ; un test qui la veut passe son lecteur (create_app(..., state_reader=...))."""

from __future__ import annotations

import pytest

from ia_project_hub import vitrine


@pytest.fixture(autouse=True)
def meteo_sans_reseau(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vitrine, "read_state", lambda url, timeout=vitrine.STATE_TIMEOUT: vitrine.AVAILABLE)
