from common.constants import TITLE_LENGTH


def _template_dictionary(
    *,
    name: str,
    label: str,
    label_plural: str,
    description: str,
) -> dict:
    """
    Dictionnaire d'un modèle configurable par environnement client.
    """

    return {
        "entity": {
            "name": name,
            "label": label,
            "label_plural": label_plural,
            "description": description,
        },
        "fields": {
            "id": {
                "label": "Identifiant",
                "data_type": "uuid",
                "identifier": True,
                "generated": True,
            },
            "client_environment": {
                "label": "Environnement client",
                "data_type": "uuid",
                "required": True,
                "reference": "client_environment",
            },
            "name": {
                "label": "Nom",
                "data_type": "string",
                "required": True,
                "max_length": TITLE_LENGTH,
            },
            "description": {
                "label": "Description",
                "data_type": "text",
                "required": False,
                "max_length": 2000,
            },
            "is_active": {
                "label": "Actif",
                "data_type": "boolean",
                "required": True,
                "default": True,
            },
        },
    }


DOE_TEMPLATE_DICTIONARY = _template_dictionary(
    name="doe_template",
    label="Modèle de DOE",
    label_plural="Modèles de DOE",
    description="Structure de DOE réutilisable.",
)

DOCUMENT_FOLDER_TEMPLATE_DICTIONARY = _template_dictionary(
    name="document_folder_template",
    label="Arborescence documentaire",
    label_plural="Arborescences documentaires",
    description="Arborescence de dossiers réutilisable.",
)


def _generated(label: str, data_type: str = "string") -> dict:
    return {
        "label": label,
        "data_type": data_type,
        "required": False,
        "generated": True,
        **({"max_length": 200} if data_type == "string" else {}),
    }


CLIENT_ENVIRONMENT_DICTIONARY = {
    "entity": {
        "name": "client_environment",
        "label": "Environnement client",
        "label_plural": "Environnements clients",
        "description": (
            "Espace d'un client, dont les paramétrages sont communs "
            "à ses projets."
        ),
    },
    "fields": {
        "id": {
            "label": "Identifiant",
            "data_type": "uuid",
            "identifier": True,
            "generated": True,
        },
        "company_display": _generated("Société"),
        "siret_display": _generated("SIRET"),
        "city_display": _generated("Ville"),
        "folder_template_count": _generated(
            "Arborescences", "integer"
        ),
        "doe_template_count": _generated(
            "Modèles de DOE", "integer"
        ),
    },
}
