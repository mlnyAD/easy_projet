"""
Assemblage standard d'une vue de liste Easy Projet.

Ce mixin regroupe le code commun à toutes les vues de liste EDF :
tri, préférences de colonnes, pagination puis construction du
ViewModel consommé par ``edf/list/list.html``.

Une vue de liste n'a plus qu'à fournir :
- ``prepare_page_rows`` si les lignes de la page doivent être enrichies ;
- ``model`` et ``list_definition`` ;
- son queryset (``get_queryset``) ;
- les gabarits d'actions de ligne et de filtres éventuels.
"""

from __future__ import annotations

from framework.integrations.django.list_pagination import (
    EPListPaginationMixin,
)
from framework.integrations.django.list_preferences import (
    EPListPreferencesMixin,
)
from framework.integrations.django.viewmodel import (
    DjangoListViewModelBuilder,
)
from framework.integrations.django.list_sorting import (
    EPListSortingMixin,
)
from framework.runtime import EPList, ListPage


class EPListViewMixin(
    EPListSortingMixin,
    EPListPreferencesMixin,
    EPListPaginationMixin,
):
    """
    À combiner avec ``django.views.generic.ListView``.
    """

    row_actions_template: str | None = None
    list_filters_template: str | None = None

    def get_row_actions_template(self) -> str | None:
        return self.row_actions_template

    def get_list_filters_template(self) -> str | None:
        return self.list_filters_template

    def prepare_page_rows(self, rows: tuple) -> tuple:
        """
        Point d'extension : enrichit les lignes de la page courante
        (attributs calculés, droits par ligne...) avant la construction
        du ViewModel.
        """
        return rows

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        django_page = context["page_obj"]

        page_rows = self.prepare_page_rows(
            tuple(django_page.object_list)
        )

        runtime = EPList(
            definition=self.list_definition,
            rows=page_rows,
        )

        framework_page = ListPage(
            rows=page_rows,
            page=django_page.number,
            page_size=django_page.paginator.per_page,
            total_items=django_page.paginator.count,
            total_pages=django_page.paginator.num_pages,
            has_previous=django_page.has_previous(),
            has_next=django_page.has_next(),
        )

        visible_column_identifiers = (
            self.get_visible_column_identifiers()
        )
        sort_by = self.get_sort_by()
        sort_descending = self.get_sort_descending()

        list_view = DjangoListViewModelBuilder().build(
            runtime=runtime,
            page=framework_page,
            sort_by=sort_by,
            descending=sort_descending,
            visible_column_identifiers=(
                visible_column_identifiers
            ),
        )

        context["list_view"] = list_view
        context["list"] = list_view
        context["list_definition"] = self.get_list_definition()
        context["visible_column_identifiers"] = (
            visible_column_identifiers
        )
        context["can_save_list_preferences"] = (
            self.request.user.is_authenticated
        )
        context["sort_by"] = sort_by
        context["sort_descending"] = sort_descending
        context["row_actions_template"] = (
            self.get_row_actions_template()
        )
        context["list_filters_template"] = (
            self.get_list_filters_template()
        )
        context["return_url"] = self.request.get_full_path()

        return context
