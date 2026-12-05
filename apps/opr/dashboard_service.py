from django.db.models import Count

from apps.catalogs.models import CatalogValue
from apps.opr.models import OprReserve
from apps.projects.services.portfolio_dashboard import PortfolioDashboardService


class ReserveDashboardService:
    """Réserves actives des projets du portefeuille opérationnel."""

    @classmethod
    def reserves(cls, *, user):
        role, projects = PortfolioDashboardService.projects(user=user)
        queryset = OprReserve.objects.filter(
            is_active=True,
            opr__project__in=projects,
        ).select_related("opr", "opr__project", "status")
        return role, queryset

    @classmethod
    def summary(cls, *, user):
        role, reserves = cls.reserves(user=user)
        if role is None:
            return None
        counts = {
            row["status_id"]: row["count"]
            for row in reserves.values("status_id").annotate(count=Count("pk"))
        }
        statuses = CatalogValue.objects.filter(
            catalog_type__code=OprReserve.STATUS_CATALOG_CODE,
        ).order_by("sort_order", "label", "pk")
        return {
            "total": sum(counts.values()),
            "statuses": [
                {"label": status.label, "count": counts.get(status.pk, 0)}
                for status in statuses if status.is_active or status.pk in counts
            ],
        }
