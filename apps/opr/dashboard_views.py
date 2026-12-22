from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
from django.urls import reverse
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

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = "Réserves par projet"
        context["page_subtitle"] = (
            "Réserves actives des projets en cours ou en validation."
        )
        context["page_back_url"] = reverse("home")
        context["page_back_label"] = "Retour au tableau de bord"
        return context
