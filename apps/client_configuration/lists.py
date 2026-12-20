from common.constants import DEFAULT_PAGE_SIZE
from common.dictionaries.client_configuration import (
    CLIENT_ENVIRONMENT_DICTIONARY,
    DOCUMENT_FOLDER_TEMPLATE_DICTIONARY,
    DOE_TEMPLATE_DICTIONARY,
)

from framework.dictionary import (
    DictionaryValidator,
    EntityDefinition,
)
from framework.list import (
    ColumnDefinition,
    ListDefinition,
    ListValidator,
)


def _build_template_list(
    *,
    identifier: str,
    dictionary: dict,
) -> ListDefinition:
    DictionaryValidator().validate(dictionary)

    entity = EntityDefinition(dictionary)

    definition = ListDefinition(
        identifier=identifier,
        entity=entity,
        columns=(
            ColumnDefinition(
                field=entity.get_field("name"),
                width="lg",
                truncate=True,
                order=10,
            ),
            ColumnDefinition(
                field=entity.get_field("description"),
                truncate=True,
                sortable=False,
                order=20,
            ),
            ColumnDefinition(
                field=entity.get_field("is_active"),
                width="xs",
                align="center",
                order=30,
            ),
        ),
        default_sort="name",
        page_size=DEFAULT_PAGE_SIZE,
    )

    ListValidator().validate(definition)

    return definition


DOE_TEMPLATE_LIST_DEFINITION = _build_template_list(
    identifier="doe_templates",
    dictionary=DOE_TEMPLATE_DICTIONARY,
)

DOCUMENT_FOLDER_TEMPLATE_LIST_DEFINITION = _build_template_list(
    identifier="document_folder_templates",
    dictionary=DOCUMENT_FOLDER_TEMPLATE_DICTIONARY,
)


def _build_client_environment_list() -> ListDefinition:
    DictionaryValidator().validate(CLIENT_ENVIRONMENT_DICTIONARY)

    entity = EntityDefinition(CLIENT_ENVIRONMENT_DICTIONARY)

    definition = ListDefinition(
        identifier="client_environments",
        entity=entity,
        columns=(
            ColumnDefinition(
                field=entity.get_field("company_display"),
                width="lg",
                truncate=True,
                order=10,
            ),
            ColumnDefinition(
                field=entity.get_field("siret_display"),
                order=20,
            ),
            ColumnDefinition(
                field=entity.get_field("city_display"),
                order=30,
            ),
            ColumnDefinition(
                field=entity.get_field("folder_template_count"),
                width="sm",
                align="right",
                order=40,
            ),
            ColumnDefinition(
                field=entity.get_field("doe_template_count"),
                width="sm",
                align="right",
                order=50,
            ),
        ),
        default_sort="company_display",
        page_size=DEFAULT_PAGE_SIZE,
    )

    ListValidator().validate(definition)

    return definition


CLIENT_ENVIRONMENT_LIST_DEFINITION = _build_client_environment_list()
