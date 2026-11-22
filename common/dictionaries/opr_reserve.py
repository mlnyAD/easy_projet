

from common.constants.opr import (
    OPR_RESERVE_REFERENCE_LENGTH,
    OPR_RESERVE_TITLE_LENGTH,
)


OPR_RESERVE_DICTIONARY = {
    "entity": {
        "name": "opr_reserve",
        "label": "Réserve",
        "label_plural": "Réserves",
        "description": "Remarque relevée au cours d'une OPR.",
    },
    "fields": {
        "id": {
            "label": "Identifiant",
            "data_type": "uuid",
            "identifier": True,
            "generated": True,
        },
        "reference": {
            "label": "Référence",
            "data_type": "string",
            "required": False,
            "generated": True,
            "max_length": OPR_RESERVE_REFERENCE_LENGTH,
        },
        "title": {
            "label": "Titre",
            "data_type": "string",
            "required": True,
            "max_length": OPR_RESERVE_TITLE_LENGTH,
        },
        "status": {
            "label": "Statut",
            "data_type": "uuid",
            "required": True,
            "catalog": "OPR_RESERVE_STATUS",
        },
        "responsible": {
            "label": "Responsable",
            "data_type": "uuid",
            "required": False,
            "reference": "user",
        },
        "planned_resolution_date": {
            "label": "Échéance",
            "data_type": "date",
            "required": False,
        },
        "is_active": {
            "label": "Active",
            "data_type": "boolean",
            "required": True,
            "default": True,
        },
    },
}
