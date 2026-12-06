from django.db.models import Count, Q, Sum

from apps.catalogs.models import CatalogValue
from apps.projects.services.portfolio_dashboard import PortfolioDashboardService
from apps.risks.models import Risk


class RiskDashboardService:
    """Synthèse des risques pour les administrateurs et chefs de projet."""

    @classmethod
    def summary(cls, *, user):
        role, projects = PortfolioDashboardService.projects(user=user)
        if role not in ("client_admin", "project_manager"):
            return None

        risks = Risk.objects.filter(
            project__in=projects,
            is_active=True,
            risk_type__catalog_type__code="RISK_TYPE",
            risk_type__code="RISK",
        )
        totals = risks.aggregate(
            total=Count("pk"),
            total_estimated_cost=Sum("estimated_cost"),
            uncosted=Count("pk", filter=Q(estimated_cost__isnull=True)),
        )
        totals["estimated_cost"] = totals.pop("total_estimated_cost")
        counts = {
            row["criticality_id"]: row["count"]
            for row in risks.values("criticality_id").annotate(count=Count("pk"))
        }
        levels = CatalogValue.objects.filter(catalog_type__code="RISK_CRITICALITY").order_by("sort_order", "label", "pk")
        totals["levels"] = [
            {"label": level.label, "count": counts.get(level.pk, 0)}
            for level in levels if level.is_active or level.pk in counts
        ]
        return totals
