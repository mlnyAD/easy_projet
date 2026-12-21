"""
Paramètres propres à chaque fournisseur d'intégration.

Chaque fournisseur déclare ici les réglages que l'IHM doit demander
(adresse, clé, secret…). Le formulaire d'intégration est construit à
partir de cette déclaration ; les adaptateurs lisent les valeurs par
``IntegrationParameters``.

Ajouter un fournisseur = déclarer ses paramètres ici + fournir son
adaptateur (le protocole d'échange reste du code livré).
"""

from __future__ import annotations

from dataclasses import dataclass


KIND_TEXT = "text"
KIND_URL = "url"
KIND_SECRET = "secret"


@dataclass(frozen=True, slots=True)
class ParameterSpec:
    name: str
    label: str
    kind: str = KIND_TEXT
    required: bool = True
    help_text: str = ""

    # Réglage Django utilisé à défaut pour une intégration globale
    # (reprise des anciens réglages de settings.py).
    fallback_setting: str = ""

    @property
    def is_secret(self) -> bool:
        return self.kind == KIND_SECRET


PROVIDER_PARAMETERS: dict[str, tuple[ParameterSpec, ...]] = {
    "ONLYOFFICE": (
        ParameterSpec(
            name="server_url",
            label="Adresse du serveur ONLYOFFICE",
            kind=KIND_URL,
            help_text=(
                "Adresse de ONLYOFFICE Docs, accessible depuis le "
                "navigateur des utilisateurs."
            ),
            fallback_setting="ONLYOFFICE_URL",
        ),
        ParameterSpec(
            name="jwt_secret",
            label="Secret JWT",
            kind=KIND_SECRET,
            help_text=(
                "Secret partagé configuré dans ONLYOFFICE Docs."
            ),
            fallback_setting="ONLYOFFICE_JWT_SECRET",
        ),
    ),
    "CADVIEWER": (
        ParameterSpec(
            name="frontend_url",
            label="Adresse du visualiseur (frontend)",
            kind=KIND_URL,
            fallback_setting="CADVIEWER_FRONTEND_URL",
        ),
        ParameterSpec(
            name="backend_url",
            label="Adresse du service (backend)",
            kind=KIND_URL,
            fallback_setting="CADVIEWER_BACKEND_URL",
        ),
        ParameterSpec(
            name="cvkey",
            label="Clé de licence CADViewer",
            kind=KIND_SECRET,
            fallback_setting="CADVIEWER_CVKEY",
        ),
    ),
    "DOCUMENSO": (
        ParameterSpec(
            name="base_url",
            label="Adresse de l'API Documenso",
            kind=KIND_URL,
            required=False,
            help_text=(
                "Laisser vide pour utiliser le service "
                "https://app.documenso.com/api/v2."
            ),
        ),
        ParameterSpec(
            name="api_key",
            label="Clé d'API",
            kind=KIND_SECRET,
            required=False,
            help_text=(
                "Remplace la référence de variable d'environnement "
                "lorsqu'elle est renseignée."
            ),
        ),
        ParameterSpec(
            name="webhook_secret",
            label="Secret des notifications (webhook)",
            kind=KIND_SECRET,
            required=False,
        ),
    ),
}


def get_parameter_specs(
    provider_code: str | None,
) -> tuple[ParameterSpec, ...]:
    if not provider_code:
        return ()

    return PROVIDER_PARAMETERS.get(provider_code.strip().upper(), ())


def form_field_name(provider_code: str, name: str) -> str:
    """
    Nom du champ de formulaire d'un paramètre de fournisseur.
    """

    return f"param__{provider_code}__{name}"
