from common.constants import DEFAULT_PAGE_SIZE
from common.dictionaries.version import COMMERCIAL_VERSION_DICTIONARY
from framework.dictionary import DictionaryValidator, EntityDefinition
from framework.list import ColumnDefinition, ListDefinition, ListValidator

DictionaryValidator().validate(COMMERCIAL_VERSION_DICTIONARY)

COMMERCIAL_VERSION_ENTITY = EntityDefinition(COMMERCIAL_VERSION_DICTIONARY)

COMMERCIAL_VERSION_LIST_DEFINITION = ListDefinition(
    identifier="commercial_versions",
    entity=COMMERCIAL_VERSION_ENTITY,
    columns=(
        ColumnDefinition(
            field=COMMERCIAL_VERSION_ENTITY.get_field("version"),
            order=10,
        ),
        ColumnDefinition(
            field=COMMERCIAL_VERSION_ENTITY.get_field("released_on"),
            order=20,
        ),
        ColumnDefinition(
            field=COMMERCIAL_VERSION_ENTITY.get_field("changes"),
            order=30,
        ),
    ),
    default_sort="released_on",
    page_size=DEFAULT_PAGE_SIZE,
)

ListValidator().validate(COMMERCIAL_VERSION_LIST_DEFINITION)
