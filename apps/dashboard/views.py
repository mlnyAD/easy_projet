from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.shortcuts import redirect
from django.views import View

from apps.dashboard.services import DashboardService


class DashboardSaveView(LoginRequiredMixin, View):
    """Enregistre le choix d'éléments fait depuis l'accueil."""

    http_method_names = ["post"]

    def post(self, request):
        if request.POST.get("action") == "reset":
            DashboardService.reset(user=request.user)
            messages.success(request, "Accueil par défaut rétabli.")
        else:
            DashboardService.save_selection(
                user=request.user,
                codes=request.POST.getlist("widget"),
            )
            messages.success(request, "Votre accueil a été enregistré.")

        return redirect("home")
