

from common.constants import DEFAULT_PAGE_SIZE
from common.dictionaries.opr_reserve import OPR_RESERVE_DICTIONARY
from framework.dictionary import DictionaryValidator, EntityDefinition
from framework.list import ColumnDefinition, ListDefinition, ListValidator


DictionaryValidator().validate(OPR_RESERVE_DICTIONARY)

OPR_RESERVE_ENTITY_DEFINITION = EntityDefinition(OPR_RESERVE_DICTIONARY)


OPR_RESERVE_LIST_DEFINITION = ListDefinition(
    identifier="opr_reserves",
    entity=OPR_RESERVE_ENTITY_DEFINITION,
    columns=(
        ColumnDefinition(
            field=OPR_RESERVE_ENTITY_DEFINITION.get_field("reference"),
            label="Référence",
            width="sm",
            truncate=True,
            order=10,
        ),
        ColumnDefinition(
            field=OPR_RESERVE_ENTITY_DEFINITION.get_field("title"),
            label="Réserve",
            width="lg",
            truncate=True,
            order=20,
        ),
        ColumnDefinition(
            field=OPR_RESERVE_ENTITY_DEFINITION.get_field("status"),
            label="Statut",
            width="sm",
            order=30,
        ),
        ColumnDefinition(
            field=OPR_RESERVE_ENTITY_DEFINITION.get_field("responsible"),
            label="Responsable",
            width="md",
            truncate=True,
            order=40,
        ),
        ColumnDefinition(
            field=OPR_RESERVE_ENTITY_DEFINITION.get_field(
                "planned_resolution_date"
            ),
            label="Échéance",
            width="sm",
            order=50,
        ),
        ColumnDefinition(
            field=OPR_RESERVE_ENTITY_DEFINITION.get_field("is_active"),
            label="Active",
            width="xs",
            align="center",
            order=60,
        ),
    ),
    default_sort="reference",
    page_size=DEFAULT_PAGE_SIZE,
)

ListValidator().validate(OPR_RESERVE_LIST_DEFINITION)
