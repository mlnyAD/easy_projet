

from framework.form import (
    FieldDefinition,
    FormDefinition,
    SectionDefinition,
)
from framework.types.field_width import FieldWidth

from .parameters import PROVIDER_PARAMETERS, form_field_name


PROVIDER_LABELS = {
    "ONLYOFFICE": "ONLYOFFICE",
    "CADVIEWER": "CADViewer",
    "DOCUMENSO": "Documenso",
}


def _provider_sections() -> list[SectionDefinition]:
    """
    Une section de paramètres par fournisseur ; le script de la page
    n'affiche que celle du fournisseur choisi.
    """

    return [
        SectionDefinition(
            title=(
                "Paramètres "
                f"{PROVIDER_LABELS.get(code, code)}"
            ),
            fields=[
                FieldDefinition(
                    name=form_field_name(code, spec.name),
                    width=FieldWidth.XS,
                    required=False,
                )
                for spec in specs
            ],
        )
        for code, specs in PROVIDER_PARAMETERS.items()
    ]


EXTERNAL_INTEGRATION_FORM_DEFINITION = FormDefinition(
    name="external_integration",
    title="Intégration externe",
    sections=[
        SectionDefinition(
            title="Rattachement",
            fields=[
                FieldDefinition(
                    name="scope",
                    width=FieldWidth.XS,
                ),
                FieldDefinition(
                    name="client_environment",
                    width=FieldWidth.XS,
                    required=False,
                ),
            ],
        ),
        SectionDefinition(
            title="Service",
            fields=[
                FieldDefinition(
                    name="service_type",
                    width=FieldWidth.XS,
                ),
                FieldDefinition(
                    name="provider",
                    width=FieldWidth.XS,
                ),
                FieldDefinition(
                    name="connection_status",
                    width=FieldWidth.XS,
                ),
            ],
        ),
        SectionDefinition(
            title="Identification",
            fields=[
                FieldDefinition(
                    name="code",
                    width=FieldWidth.XS,
                ),
                FieldDefinition(
                    name="name",
                    width=FieldWidth.XS,
                ),
            ],
        ),
        SectionDefinition(
            title="Orchestration",
            fields=[
                FieldDefinition(
                    name="priority",
                    width=FieldWidth.XS,
                ),
                FieldDefinition(
                    name="is_active",
                    required=False,
                ),
            ],
        ),
        *_provider_sections(),
    ],
)