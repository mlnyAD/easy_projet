from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
from django.views.generic import ListView

from apps.opr.dashboard_service import ReserveDashboardService


class PortfolioReserveListView(LoginRequiredMixin, ListView):
    template_name = "opr/dashboard_reserves.html"
    context_object_name = "reserves"
    paginate_by = 20

    def get_queryset(self):
        role, reserves = ReserveDashboardService.reserves(user=self.request.user)
        if role is None:
            raise Http404
        return reserves.order_by("opr__project__reference", "opr__project_id", "reference", "pk")
