

from framework.form import (
    FieldDefinition,
    FormCollectionColumnDefinition,
    FormCollectionDefinition,
    FormDefinition,
    SectionDefinition,
)
from framework.types.field_width import FieldWidth


OPR_RESERVE_FORM_DEFINITION = FormDefinition(
    name="opr_reserve",
    title="Réserve",
    sections=[
        SectionDefinition(
            title="Identification",
            fields=[
                FieldDefinition(name="opr", width=FieldWidth.MD),
                FieldDefinition(name="reference", width=FieldWidth.XS),
                FieldDefinition(name="title", width=FieldWidth.FULL),
                FieldDefinition(name="status", width=FieldWidth.SM),
                FieldDefinition(name="responsible", width=FieldWidth.MD),
                FieldDefinition(
                    name="planned_resolution_date",
                    width=FieldWidth.SM,
                ),
            ],
        ),
        SectionDefinition(
            title="Constat",
            fields=[
                FieldDefinition(name="description", width=FieldWidth.FULL),
                FieldDefinition(name="location_1", width=FieldWidth.MD),
                FieldDefinition(name="location_2", width=FieldWidth.MD),
                FieldDefinition(name="plan_document", width=FieldWidth.FULL),
            ],
        ),
        SectionDefinition(
            title="État",
            fields=[
                FieldDefinition(
                    name="is_active",
                    required=False,
                    width=FieldWidth.FULL,
                    checked_label="Active",
                    unchecked_label="Inactive",
                ),
            ],
        ),
    ],
    collections=[
        FormCollectionDefinition(
            name="companies",
            title="Sociétés en charge",
            description=(
                "Sélectionnez les sociétés qui doivent traiter la réserve. "
                "Cochez l'option pour une société extérieure au projet."
            ),
            columns=(
                FormCollectionColumnDefinition(
                    name="company",
                    label="Société",
                    field_name="company",
                ),
                FormCollectionColumnDefinition(
                    name="is_external",
                    label="Extérieure au projet",
                    field_name="is_external",
                ),
            ),
            allow_add=True,
            allow_delete=True,
            add_label="Ajouter une société",
            delete_label="Supprimer la société",
        ),
    ],
)
