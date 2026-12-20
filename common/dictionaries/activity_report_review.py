def _string_field(label: str) -> dict:
    return {
        "label": label,
        "data_type": "string",
        "required": False,
        "generated": True,
        "max_length": 200,
    }


ACTIVITY_REPORT_REVIEW_DICTIONARY = {
    "entity": {
        "name": "activity_report_review",
        "label": "Rapport d'activité à valider",
        "label_plural": "Rapports d'activité à valider",
        "description": (
            "Activité d'un collaborateur sur un projet, "
            "transmise pour validation."
        ),
    },
    "fields": {
        "id": {
            "label": "Identifiant",
            "data_type": "uuid",
            "identifier": True,
            "generated": True,
        },
        "week_display": _string_field("Semaine"),
        "project_display": _string_field("Projet"),
        "collaborator_display": _string_field("Collaborateur"),
        "regular_hours_display": _string_field("Heures"),
        "overtime_hours_display": _string_field("H. sup."),
        "total_hours_display": _string_field("Total"),
        "status_display": _string_field("État"),
    },
}
