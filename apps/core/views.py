

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import (
    url_has_allowed_host_and_scheme,
)
from django.views import View
from django.views.generic import TemplateView

from apps.core.models import ClientEnvironmentMembership
from apps.core.services.presentation_mode import (
    PresentationModeService,
)
from apps.projects.services.portfolio_dashboard import PortfolioDashboardService
from apps.opr.dashboard_service import ReserveDashboardService
from apps.risks.dashboard_service import RiskDashboardService


class HomeView(
    LoginRequiredMixin,
    TemplateView,
):
    template_name = "core/home.html"

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        if PresentationModeService.needs_choice(request=request):
            return redirect("application-choice")

        presentation_mode = (
            PresentationModeService.get_effective_mode(
                request=request,
            )
        )

        if presentation_mode == (
            ClientEnvironmentMembership
            .PresentationMode.CHANTIER
        ):
            return redirect(
                "chantier:home",
            )

        if (
            presentation_mode
            == ClientEnvironmentMembership.PresentationMode.AUTO
            and request.GET.get("presentation_resolved") != "1"
        ):
            self.template_name = (
                "core/presentation_auto_redirect.html"
            )

        return super().get(
            request,
            *args,
            **kwargs,
        )

    def get_context_data(
        self,
        **kwargs,
    ):
        context = super().get_context_data(
            **kwargs,
        )

        context["presentation_mode"] = (
            PresentationModeService.get_effective_mode(
                request=self.request,
            )
        )

        context["portfolio_summary"] = PortfolioDashboardService.summary(user=self.request.user)
        context["reserve_summary"] = ReserveDashboardService.summary(user=self.request.user)
        context["risk_summary"] = RiskDashboardService.summary(user=self.request.user)
        return context


class PresentationModeSwitchView(
    LoginRequiredMixin,
    View,
):
    """
    Mémorise pour la session courante un choix explicite de mode.

    Ce choix ne modifie pas l'application privilégiée, réglée par
    chaque utilisateur dans Mon compte.
    """

    def post(
        self,
        request,
        *,
        mode,
    ):
        if mode not in (
            PresentationModeService.get_available_modes()
        ):
            raise Http404

        request.session[
            PresentationModeService.SESSION_KEY
        ] = mode

        return redirect(
            self.get_return_url(
                request=request,
                mode=mode,
            )
        )

    @staticmethod
    def get_return_url(
        *,
        request,
        mode: str,
    ) -> str:
        candidate = request.POST.get(
            "next",
            "",
        )

        if (
            candidate
            and url_has_allowed_host_and_scheme(
                candidate,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            )
        ):
            return candidate

        if mode == (
            ClientEnvironmentMembership
            .PresentationMode.CHANTIER
        ):
            return reverse(
                "chantier:home",
            )

        return reverse("home")


class ApplicationChoiceView(
    LoginRequiredMixin,
    View,
):
    """
    Première connexion : l'utilisateur choisit l'application à ouvrir.

    Le choix est enregistré comme « Application privilégiée » de son
    compte (modifiable ensuite dans Mon compte) et proposé d'office
    aux connexions suivantes.
    """

    template_name = "core/application_choice.html"

    CHOICES = ("BUREAU", "CHANTIER", "AUTO")

    def get(self, request):
        return render(request, self.template_name)

    def post(self, request):
        choice = request.POST.get("application", "")

        if choice not in self.CHOICES:
            raise Http404

        user = request.user
        user.preferred_application = choice
        user.save(
            update_fields=["preferred_application", "updated_at"]
        )

        request.session.pop(PresentationModeService.SESSION_KEY, None)

        if choice == "CHANTIER":
            return redirect("chantier:home")

        return redirect("home")
