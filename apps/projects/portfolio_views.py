from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
from django.urls import reverse
from django.views.generic import ListView

from apps.projects.services.portfolio_dashboard import PortfolioDashboardService


class PortfolioProjectsView(LoginRequiredMixin, ListView):
    template_name = "projects/portfolio_projects.html"
    context_object_name = "projects"
    paginate_by = 20

    def get_queryset(self):
        role, projects = PortfolioDashboardService.projects(user=self.request.user)
        if role is None:
            raise Http404
        return projects.order_by("reference", "name", "pk")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = "Projets en cours et en validation"
        context["page_back_url"] = reverse("home")
        context["page_back_label"] = "Retour au tableau de bord"
        return context
