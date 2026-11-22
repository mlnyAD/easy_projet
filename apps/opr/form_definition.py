from framework.form import (
    FieldDefinition,
    FormDefinition,
    SectionDefinition,
)
from framework.types.field_width import FieldWidth


OPR_FORM_DEFINITION = FormDefinition(
    name="opr",
    title="OPR",
    sections=[
        SectionDefinition(
            title="Identification",
            fields=[
                FieldDefinition(name="project", width=FieldWidth.MD),
                FieldDefinition(name="reference", width=FieldWidth.XS),
                FieldDefinition(name="held_at", width=FieldWidth.SM),
                FieldDefinition(name="location", width=FieldWidth.MD),
                FieldDefinition(name="responsible", width=FieldWidth.MD),
            ],
        ),
        SectionDefinition(
            title="Plan de référence",
            fields=[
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
)
