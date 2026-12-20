"""
Définition du menu latéral de l'application Bureau.

Les entrées (libellé, icône, route, droit requis) sont décrites ici,
une seule fois. Le gabarit ``edf/nav/sidebar_nav.html`` se contente
de les afficher ; la présentation est définie dans
``static/src/edf/nav.css``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from django.urls import reverse


@dataclass(frozen=True)
class NavItem:
    """
    Entrée du menu.

    ``namespace`` : l'entrée est active pour toute page de cet espace
    de noms. ``only`` limite l'activation à ces noms d'URL ;
    ``exclude`` en retire certains. ``permission`` reçoit
    l'utilisateur et renvoie un booléen.
    """

    label: str
    icon: str
    url_name: str
    namespace: str | None = None
    only: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    permission: Callable | None = None

    def is_active(self, match) -> bool:
        if match is None:
            return False

        namespace = self.namespace
        if namespace is None:
            return match.url_name == self.url_name.split(":")[-1]

        if match.namespace != namespace:
            return False
        if self.only and match.url_name not in self.only:
            return False
        return match.url_name not in self.exclude


def _can_manage_client_configuration(user) -> bool:
    from apps.client_configuration.services.access import (
        ClientConfigurationAccessService,
    )

    return (
        ClientConfigurationAccessService
        .get_manageable_client_environments(user)
        .exists()
    )


def _can_view_integrations(user) -> bool:
    from apps.integrations.services.access import (
        IntegrationAccessService,
    )

    return IntegrationAccessService.can_view_integrations(user)


def _can_review_reports(user) -> bool:
    from apps.reporting.permissions import can_review_activity_reports

    return can_review_activity_reports(user)


SIDEBAR_SECTIONS: tuple[tuple[str, tuple[NavItem, ...]], ...] = (
    (
        "Environnement",
        (
            NavItem("Sociétés", "building-2", "companies:list",
                    namespace="companies"),
            NavItem("Contacts", "users", "users:list",
                    namespace="users"),
            NavItem("Licences", "key-round", "licenses:list",
                    namespace="licenses"),
            NavItem("Configuration client", "settings-2",
                    "client_configuration:home",
                    namespace="client_configuration",
                    permission=_can_manage_client_configuration),
            NavItem("Intégrations", "plug",
                    "integrations:list", namespace="integrations",
                    exclude=("client-list", "client-create",
                             "client-update"),
                    permission=_can_view_integrations),
        ),
    ),
    (
        "Mes projets",
        (
            NavItem("Projets", "folder-kanban", "projects:list",
                    namespace="projects"),
            NavItem("Localisation des projets", "map-pinned",
                    "projects:locations", namespace="projects",
                    only=("locations",)),
            NavItem("Favoris", "star", "documents:favorites",
                    namespace="documents", only=("favorites",)),
            NavItem("Lots de travaux", "hammer", "work:list",
                    namespace="work"),
            NavItem("Tâches", "list-checks", "tasks:list",
                    namespace="tasks"),
            NavItem("Planning", "gantt-chart-square", "planning:home",
                    namespace="planning"),
            NavItem("Risques", "triangle-alert", "risks:list",
                    namespace="risks"),
            NavItem("OPR", "clipboard-check", "opr:list",
                    namespace="opr"),
            NavItem("Mon rapport d'activité", "clipboard-list",
                    "reporting:week", namespace="reporting",
                    only=("week",)),
            NavItem("Validation des rapports", "clipboard-check",
                    "reporting:review-list", namespace="reporting",
                    exclude=("week",),
                    permission=_can_review_reports),
            NavItem("Réunions", "calendar-days", "meetings:list",
                    namespace="meetings"),
        ),
    ),
)


def build_sidebar(request) -> list[dict]:
    """Sections du menu visibles par l'utilisateur de la requête."""

    match = getattr(request, "resolver_match", None)
    user = request.user
    sections = []

    for title, items in SIDEBAR_SECTIONS:
        entries = [
            {
                "label": item.label,
                "icon": item.icon,
                "url": reverse(item.url_name),
                "active": item.is_active(match),
            }
            for item in items
            if item.permission is None or item.permission(user)
        ]
        if entries:
            sections.append({"title": title, "items": entries})

    return sections
