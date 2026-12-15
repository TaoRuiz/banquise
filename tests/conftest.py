"""Configuration commune des tests : une config factice, sans appel réseau.

Les tests ne lisent jamais le vrai .env : chaque variable attendue par
`ops.config.Settings` reçoit une valeur fictive (les variables
d'environnement passent avant le fichier .env).
"""

from unittest.mock import MagicMock

import pytest

from ops.config import Settings, load_settings


@pytest.fixture(autouse=True)
def fake_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remplit toutes les variables de configuration avec des valeurs factices."""
    for field_name in Settings.model_fields:
        monkeypatch.setenv(field_name.upper(), f"http://fake-{field_name}")
    load_settings.cache_clear()


def build_fake_client_context() -> MagicMock:
    """Renvoie un faux `build_client()` utilisable dans un `with`.

    Le client produit est un MagicMock : aucun appel HTTP réel ne part.
    """
    fake_client = MagicMock()
    fake_context = MagicMock()
    fake_context.__enter__.return_value = fake_client
    fake_context.__exit__.return_value = False
    return MagicMock(return_value=fake_context)
