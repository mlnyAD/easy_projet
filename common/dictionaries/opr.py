from common.constants.opr import (
    OPR_LOCATION_LENGTH,
    OPR_REFERENCE_LENGTH,
)


OPR_DICTIONARY = {
    "entity": {
        "name": "opr",
        "label": "OPR",
        "label_plural": "OPR",
        "description": (
            "Opération préalable à la réception d'un projet."
        ),
    },
    "fields": {
        "id": {
            "label": "Identifiant",
            "data_type": "uuid",
            "identifier": True,
            "generated": True,
        },
        "project": {
            "label": "Projet",
            "data_type": "uuid",
            "required": True,
            "reference": "project",
        },
        "reference": {
            "label": "Référence",
            "data_type": "string",
            "required": False,
            "generated": True,
            "max_length": OPR_REFERENCE_LENGTH,
        },
        "held_at": {
            "label": "Date et heure",
            "data_type": "datetime",
            "required": True,
        },
        "location": {
            "label": "Lieu",
            "data_type": "string",
            "required": False,
            "max_length": OPR_LOCATION_LENGTH,
        },
        "responsible": {
            "label": "Responsable",
            "data_type": "uuid",
            "required": True,
            "reference": "user",
        },
        "is_active": {
            "label": "Active",
            "data_type": "boolean",
            "required": True,
            "default": True,
        },
    },
}
