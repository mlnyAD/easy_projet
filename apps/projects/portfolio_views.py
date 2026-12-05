from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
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
