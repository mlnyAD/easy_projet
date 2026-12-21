from __future__ import annotations

import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def _get_fernet() -> Fernet:
    """
    Fernet construit sur la clé serveur ``INTEGRATION_SECRETS_KEY``.

    En développement (DEBUG au démarrage), une clé dérivée de SECRET_KEY sert de
    secours ; en production la clé dédiée est obligatoire, sinon les
    secrets seraient liés à la clé de signature de Django.
    """

    key = (settings.INTEGRATION_SECRETS_KEY or "").strip()

    if not key:
        if not settings.INTEGRATION_SECRETS_ALLOW_DERIVED_KEY:
            raise ImproperlyConfigured(
                "EASY_PROJET_INTEGRATION_SECRETS_KEY n'est pas "
                "définie : les secrets des intégrations ne peuvent "
                "pas être chiffrés."
            )

        digest = hashlib.sha256(
            settings.SECRET_KEY.encode("utf-8")
        ).digest()
        key = base64.urlsafe_b64encode(digest).decode("ascii")

    return Fernet(key.encode("ascii"))


def encrypt_secrets(values: dict[str, str]) -> str:
    """
    Chiffre un dictionnaire de secrets (chaîne vide si aucun).
    """

    values = {
        name: value
        for name, value in values.items()
        if value
    }

    if not values:
        return ""

    payload = json.dumps(values).encode("utf-8")

    return _get_fernet().encrypt(payload).decode("ascii")


def decrypt_secrets(token: str) -> dict[str, str]:
    """
    Déchiffre les secrets ; un jeton illisible (clé changée,
    donnée altérée) est signalé par une erreur explicite.
    """

    if not token:
        return {}

    try:
        payload = _get_fernet().decrypt(token.encode("ascii"))
    except InvalidToken as exc:
        raise ValueError(
            "Les secrets de l'intégration ne peuvent pas être "
            "déchiffrés (clé de chiffrement modifiée ?). "
            "Saisissez-les à nouveau."
        ) from exc

    data = json.loads(payload.decode("utf-8"))

    return {str(k): str(v) for k, v in data.items()}
