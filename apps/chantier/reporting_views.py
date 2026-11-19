

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Sum
from django.http import Http404
from django.urls import reverse
from django.utils import timezone

from apps.reporting.models import ActivityReportEntry
from apps.reporting.views import ActivityReportView


class ChantierActivityReportView(
    ActivityReportView,
):
    """
    Saisie mobile, jour par jour, du rapport d'activité.

    Le rapport, ses lignes, ses entrées et sa transmission sont gérés
    par les services et la vue Reporting existants.
    """

    template_name = "chantier/activity_report.html"

    def get_selected_day(self) -> date:
        """
        Retourne le jour affiché.

        Sans paramètre, le jour courant est retenu lorsqu'il appartient
        à la semaine consultée ; sinon le lundi de cette semaine.
        """

        week_start = self.get_week_start()
        week_end = week_start + timedelta(days=6)

        raw_day = self.request.GET.get(
            "day",
            "",
        ).strip()

        if raw_day:
            try:
                selected_day = date.fromisoformat(
                    raw_day
                )
            except ValueError as exc:
                raise Http404(
                    "Le jour demandé est invalide."
                ) from exc

            if not (
                week_start
                <= selected_day
                <= week_end
            ):
                raise Http404(
                    "Le jour demandé n'appartient pas "
                    "à la semaine consultée."
                )

            return selected_day

        today = timezone.localdate()

        if week_start <= today <= week_end:
            return today

        return week_start

    def get_entries_queryset(self):
        """
        Ne présente que les saisies du jour affiché.

        Les sept entrées quotidiennes restent créées et sécurisées par
        ActivityReportPreparationService.
        """

        return (
            super()
            .get_entries_queryset()
            .filter(
                activity_date=self.get_selected_day()
            )
        )

    def get_day_url(
        self,
        selected_day: date,
    ) -> str:
        """
        Construit l'URL correspondant à un jour, avec sa semaine.
        """

        week_start = (
            selected_day
            - timedelta(
                days=selected_day.weekday()
            )
        )

        return (
            f"{reverse('chantier:activity-report')}"
            f"?week={week_start.isoformat()}"
            f"&day={selected_day.isoformat()}"
        )

    def get_report_url(
        self,
        week_start: date,
    ) -> str:
        """
        Conserve le jour affiché après l'enregistrement.
        """

        selected_day = self.get_selected_day()

        if not (
            week_start
            <= selected_day
            <= week_start + timedelta(days=6)
        ):
            selected_day = week_start

        return self.get_day_url(selected_day)

    def get_submit_success_url(self) -> str:
        """
        Après transmission, retour à l'accueil Chantier.
        """

        return "chantier:home"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(
            **kwargs
        )

        report = context["report"]
        selected_day = self.get_selected_day()

        totals = (
            ActivityReportEntry.objects
            .filter(
                activity_report_line__activity_report=report,
                activity_report_line__is_active=True,
            )
            .aggregate(
                regular_hours=Sum("regular_hours"),
                overtime_hours=Sum("overtime_hours"),
            )
        )

        regular_hours = (
            totals["regular_hours"]
            or Decimal("0.00")
        )

        overtime_hours = (
            totals["overtime_hours"]
            or Decimal("0.00")
        )

        context.update(
            {
                "selected_day": selected_day,
                "previous_day_url": self.get_day_url(
                    selected_day - timedelta(days=1)
                ),
                "next_day_url": self.get_day_url(
                    selected_day + timedelta(days=1)
                ),
                "week_total_hours": (
                    regular_hours
                    + overtime_hours
                ),
            }
        )

        return context