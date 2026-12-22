COMMERCIAL_VERSION_DICTIONARY = {
    "entity": {
        "name": "commercial_version",
        "label": "Version commerciale",
        "label_plural": "Versions commerciales",
        "description": (
            "Version commerciale d'Easy Projet communiquée aux clients."
        ),
    },

    "fields": {
        "id": {
            "label": "Identifiant",
            "data_type": "uuid",
            "identifier": True,
            "generated": True,
        },

        "version": {
            "label": "Version",
            "data_type": "string",
            "required": True,
            "max_length": 30,
        },

        "released_on": {
            "label": "Date",
            "data_type": "date",
            "required": True,
        },

        "changes": {
            "label": "Fonctionnalités modifiées",
            "data_type": "text",
            "required": True,
        },
    },
}
