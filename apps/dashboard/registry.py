"""
Bibliothèque des éléments de l'écran d'accueil.

Chaque élément est déclaré une seule fois ici. Il porte son propre
calcul ``build(user)`` : celui-ci ne doit jamais renvoyer que des données
du périmètre de l'utilisateur (projets accessibles, projets administrés...).
Le choix d'un utilisateur ne mémorise que des codes ; il ne peut donc pas
élargir son périmètre.

Un élément n'est proposé et affiché que si ``build`` renvoie des données
(``None`` = l'utilisateur n'a pas le droit ou n'a rien dans ce domaine).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from apps.opr.dashboard_service import ReserveDashboardService
from apps.projects.services.portfolio_dashboard import (
    PortfolioDashboardService,
)
from apps.risks.dashboard_service import RiskDashboardService


KIND_INDICATOR = "indicator"
KIND_CHART = "chart"
KIND_TABLE = "table"

KIND_LABELS = {
    KIND_INDICATOR: "Indicateur",
    KIND_CHART: "Graphique",
    KIND_TABLE: "Tableau",
}

SIZE_SMALL = "sm"
SIZE_WIDE = "wide"


@dataclass(frozen=True)
class DashboardWidget:
    code: str
    title: str
    description: str
    kind: str
    template: str
    build: Callable
    size: str = SIZE_SMALL

    @property
    def kind_label(self) -> str:
        return KIND_LABELS[self.kind]


def _project_progress(user):
    role, projects = PortfolioDashboardService.projects(user=user)

    if role is None:
        return None

    rows = [
        {
            "pk": project.pk,
            "name": project.name,
            "reference": project.reference,
            "progress": project.progress_percent or 0,
        }
        for project in projects.order_by("name")[:12]
    ]

    return {"rows": rows}


WIDGETS: tuple[DashboardWidget, ...] = (
    DashboardWidget(
        code="portfolio_projects",
        title="Projets en cours et en validation",
        description="Nombre de projets actifs de votre périmètre.",
        kind=KIND_INDICATOR,
        template="projects/dashboard/widgets/portfolio_projects.html",
        build=lambda user: PortfolioDashboardService.summary(user=user),
    ),
    DashboardWidget(
        code="project_progress",
        title="Avancement des projets",
        description=(
            "Avancement de chacun de vos projets en cours "
            "(12 projets au plus)."
        ),
        kind=KIND_CHART,
        template="dashboard/widgets/project_progress.html",
        build=_project_progress,
        size=SIZE_WIDE,
    ),
    DashboardWidget(
        code="reserves",
        title="Réserves",
        description="Synthèse des réserves de vos projets.",
        kind=KIND_INDICATOR,
        template="opr/widgets/dashboard_reserves.html",
        build=lambda user: ReserveDashboardService.summary(user=user),
    ),
    DashboardWidget(
        code="risks",
        title="Risques actifs",
        description="Risques actifs par niveau et coûts estimés.",
        kind=KIND_INDICATOR,
        template="risks/widgets/dashboard_risks.html",
        build=lambda user: RiskDashboardService.summary(user=user),
    ),
)

WIDGETS_BY_CODE = {widget.code: widget for widget in WIDGETS}

# Accueil proposé tant que l'utilisateur n'a rien choisi.
DEFAULT_CODES = ("portfolio_projects", "reserves", "risks")
