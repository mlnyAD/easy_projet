from common.constants import DEFAULT_PAGE_SIZE
from common.dictionaries.opr import OPR_DICTIONARY
from framework.dictionary import DictionaryValidator, EntityDefinition
from framework.list import ColumnDefinition, ListDefinition, ListValidator


DictionaryValidator().validate(OPR_DICTIONARY)

OPR_ENTITY_DEFINITION = EntityDefinition(OPR_DICTIONARY)


OPR_LIST_DEFINITION = ListDefinition(
    identifier="oprs",
    entity=OPR_ENTITY_DEFINITION,
    columns=(
        ColumnDefinition(
            field=OPR_ENTITY_DEFINITION.get_field("project"),
            label="Projet",
            width="md",
            truncate=True,
            order=10,
        ),
        ColumnDefinition(
            field=OPR_ENTITY_DEFINITION.get_field("reference"),
            label="Référence",
            width="sm",
            truncate=True,
            order=20,
        ),
        ColumnDefinition(
            field=OPR_ENTITY_DEFINITION.get_field("held_at"),
            label="Date et heure",
            width="md",
            order=30,
        ),
        ColumnDefinition(
            field=OPR_ENTITY_DEFINITION.get_field("location"),
            label="Lieu",
            width="md",
            truncate=True,
            order=40,
        ),
        ColumnDefinition(
            field=OPR_ENTITY_DEFINITION.get_field("responsible"),
            label="Responsable",
            width="md",
            truncate=True,
            order=50,
        ),
        ColumnDefinition(
            field=OPR_ENTITY_DEFINITION.get_field("is_active"),
            label="Active",
            width="xs",
            align="center",
            order=60,
        ),
    ),
    default_sort="held_at",
    page_size=DEFAULT_PAGE_SIZE,
)

ListValidator().validate(OPR_LIST_DEFINITION)
