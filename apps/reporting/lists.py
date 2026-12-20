from common.constants import DEFAULT_PAGE_SIZE
from common.dictionaries.activity_report_review import (
    ACTIVITY_REPORT_REVIEW_DICTIONARY,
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


DictionaryValidator().validate(ACTIVITY_REPORT_REVIEW_DICTIONARY)

_ENTITY = EntityDefinition(ACTIVITY_REPORT_REVIEW_DICTIONARY)


def _column(name: str, order: int, **options) -> ColumnDefinition:
    return ColumnDefinition(
        field=_ENTITY.get_field(name),
        order=order,
        **options,
    )


ACTIVITY_REPORT_REVIEW_LIST_DEFINITION = ListDefinition(
    identifier="activity_report_reviews",
    entity=_ENTITY,
    columns=(
        _column("week_display", 10, width="md"),
        _column("project_display", 20, width="lg", truncate=True),
        _column("collaborator_display", 30, width="md", truncate=True),
        _column("regular_hours_display", 40, width="xs", align="right"),
        _column("overtime_hours_display", 50, width="xs", align="right"),
        _column("total_hours_display", 60, width="xs", align="right"),
        _column("status_display", 70, width="sm"),
    ),
    default_sort="week_display",
    page_size=DEFAULT_PAGE_SIZE,
)


ListValidator().validate(ACTIVITY_REPORT_REVIEW_LIST_DEFINITION)
