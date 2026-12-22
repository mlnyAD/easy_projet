

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import models, transaction
from django.db.models import (
    DecimalField,
    Q,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import number_format
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import (
    DetailView,
    ListView,
    TemplateView,
)
from apps.catalogs.models import CatalogValue
from apps.reporting.lists import ACTIVITY_REPORT_REVIEW_LIST_DEFINITION
from framework.integrations.django.list_view import EPListViewMixin
from apps.reporting.forms import (
    ActivityReportEntryFormSet,
)
from apps.reporting.models import (
    ActivityReport,
    ActivityReportEntry,
    ActivityReportProjectReview,
    ActivityReportProjectReviewStatus,
)
from apps.reporting.services import (
    ActivityReportPreparationService,
)
from apps.reporting.permissions import (
    can_review_activity_reports,
    can_validate_activity_report_project,
)
from apps.projects.services.authorization import (
    ProjectAuthorizationService,
)
from apps.tasks.services import TaskWorkloadService


# ======================================================================
# Rapport d'activité utilisateur
# ======================================================================

class ActivityReportView(
    LoginRequiredMixin,
    TemplateView,
):
    """
    Saisie du rapport d'activité hebdomadaire
    de l'utilisateur connecté.
    """

    template_name = (
        "reporting/activity_report.html"
    )

    ENTRY_PREFIX = "entries"

    # ------------------------------------------------------------------
    # Période
    # ------------------------------------------------------------------

    def get_week_start(self) -> date:
        """
        Retourne le lundi de la semaine demandée.

        Sans paramètre, utilise la semaine courante.

        Si une date quelconque est passée dans ?week=,
        elle est automatiquement ramenée au lundi
        correspondant.
        """

        value = self.request.GET.get("week")

        if value:
            try:
                selected_date = date.fromisoformat(
                    value
                )
            except ValueError as exc:
                raise Http404(
                    "La période demandée est invalide."
                ) from exc

        else:
            selected_date = timezone.localdate()

        return (
            selected_date
            - timedelta(
                days=selected_date.weekday()
            )
        )

    # ------------------------------------------------------------------
    # Rapport
    # ------------------------------------------------------------------

    def get_report(self):
        """
        Crée ou synchronise le rapport hebdomadaire
        de l'utilisateur connecté.
        """

        if not hasattr(self, "_report"):

            self._report = (
                ActivityReportPreparationService
                .prepare(
                    user=self.request.user,
                    period_start_date=(
                        self.get_week_start()
                    ),
                )
            )

        return self._report

    # ------------------------------------------------------------------
    # Entrées
    # ------------------------------------------------------------------

    def get_entries_queryset(self):
        """
        Limite strictement les saisies aux entrées
        appartenant au rapport courant.
        """

        report = self.get_report()

        return (
            ActivityReportEntry.objects
            .filter(
                activity_report_line__activity_report=(
                    report
                ),
                activity_report_line__is_active=True,
            )
            .select_related(
                "activity_report_line",
                "activity_report_line__task",
                (
                    "activity_report_line__task__"
                    "work_package"
                ),
                (
                    "activity_report_line__task__"
                    "work_package__project"
                ),
                "activity_report_line__line_type",
            )
            .order_by(
                "activity_report_line__created_at",
                "activity_date",
            )
        )

    def get_entry_formset(
        self,
        *,
        data=None,
    ):
        """
        Construit le formset des saisies journalières.
        """

        return ActivityReportEntryFormSet(
            data=data,
            queryset=self.get_entries_queryset(),
            prefix=self.ENTRY_PREFIX,
        )

    # ------------------------------------------------------------------
    # Présentation
    # ------------------------------------------------------------------

    def build_report_rows(
        self,
        formset,
    ):
        """
        Regroupe les 7 formulaires journaliers
        par ligne de rapport.
        """

        rows_by_line = {}

        for form in formset.forms:

            entry = form.instance
            line = entry.activity_report_line

            if line.pk not in rows_by_line:

                if line.task_id:

                    task = line.task

                    project = (
                        task
                        .work_package
                        .project
                    )

                    label = (
                        f"{task.code} - "
                        f"{task.name}"
                    )

                    project_label = (
                        f"{project.reference} - "
                        f"{project.name}"
                    )

                    line_kind = "task"

                else:

                    label = line.line_type.label
                    project_label = ""
                    line_kind = "activity"

                rows_by_line[line.pk] = {
                    "line": line,
                    "kind": line_kind,
                    "label": label,
                    "project_label": (
                        project_label
                    ),
                    "forms": [],
                }

            rows_by_line[
                line.pk
            ]["forms"].append(form)

        return list(
            rows_by_line.values()
        )

    # ------------------------------------------------------------------
    # Contexte
    # ------------------------------------------------------------------

    def get_context_data(
        self,
        **kwargs,
    ):
        context = super().get_context_data(
            **kwargs
        )

        report = self.get_report()

        formset = kwargs.get(
            "entry_formset"
        )

        if formset is None:
            formset = self.get_entry_formset()

        week_start = (
            report.period_start_date
        )

        week_end = (
            report.period_end_date
        )

        context.update(
            {
                "report": report,
                "entry_formset": formset,
                "report_rows": (
                    self.build_report_rows(
                        formset
                    )
                ),
                "week_start": week_start,
                "week_end": week_end,
                "previous_week": (
                    week_start
                    - timedelta(days=7)
                ),
                "next_week": (
                    week_start
                    + timedelta(days=7)
                ),
                "days": [
                    week_start
                    + timedelta(days=offset)
                    for offset in range(7)
                ],
                "is_submitted": (
                    report.status.code
                    == "SUBMITTED"
                ),
            }
        )

        return context

    # ------------------------------------------------------------------
    # POST
    # ------------------------------------------------------------------

    def post(
        self,
        request,
        *args,
        **kwargs,
    ):
        report = self.get_report()

        # Un rapport transmis n'est plus modifiable
        # par son rédacteur.
        if report.status.code == "SUBMITTED":

            messages.warning(
                request,
                (
                    "Ce rapport a déjà été transmis "
                    "et ne peut plus être modifié."
                ),
            )

            return redirect(
                self.get_report_url(
                    report.period_start_date
                )
            )

        formset = self.get_entry_formset(
            data=request.POST
        )

        global_comment = (
            request.POST
            .get(
                "global_comment",
                "",
            )
            .strip()
        )

        # --------------------------------------------------------------
        # Commentaire
        # --------------------------------------------------------------

        if len(global_comment) > 250:

            messages.error(
                request,
                (
                    "Le commentaire ne peut pas "
                    "dépasser 250 caractères."
                ),
            )

            return self.render_to_response(
                self.get_context_data(
                    entry_formset=formset,
                )
            )

        # --------------------------------------------------------------
        # Formset
        # --------------------------------------------------------------

        if not formset.is_valid():

            messages.error(
                request,
                (
                    "Certaines heures saisies "
                    "sont incorrectes."
                ),
            )

            return self.render_to_response(
                self.get_context_data(
                    entry_formset=formset,
                )
            )

        # --------------------------------------------------------------
        # Action
        # --------------------------------------------------------------

        action = request.POST.get(
            "action",
            "save",
        )

        if action not in {
            "save",
            "submit",
        }:
            raise Http404(
                "Action inconnue."
            )

        # --------------------------------------------------------------
        # Persistance
        # --------------------------------------------------------------

        with transaction.atomic():

            report = (
                ActivityReport.objects
                .select_for_update()
                .select_related("status")
                .get(pk=report.pk)
            )

            self._report = report

            if report.status.code == "SUBMITTED":

                messages.warning(
                    request,
                    (
                        "Ce rapport a déjà été transmis "
                        "et ne peut plus être modifié."
                    ),
                )

                return redirect(
                    self.get_report_url(
                        report.period_start_date
                    )
                )

            formset.save()

            report.global_comment = (
                global_comment
            )

            if action == "submit":

                submitted_status = (
                    self.get_submitted_status()
                )

                report.status = (
                    submitted_status
                )

                report.submitted_at = (
                    timezone.now()
                )

                report.save(
                    update_fields=[
                        "global_comment",
                        "status",
                        "submitted_at",
                        "updated_at",
                    ]
                )

                # --------------------------------------------------
                # Une review par projet présent dans le rapport
                # --------------------------------------------------

                project_ids = (
                    report.lines
                    .filter(
                        is_active=True,
                        task__isnull=False,
                    )
                    .values_list(
                        (
                            "task__work_package__"
                            "project_id"
                        ),
                        flat=True,
                    )
                    .distinct()
                )

                for project_id in project_ids:

                    (
                        ActivityReportProjectReview
                        .objects
                        .get_or_create(
                            activity_report=report,
                            project_id=project_id,
                        )
                    )

            else:

                report.save(
                    update_fields=[
                        "global_comment",
                        "updated_at",
                    ]
                )

        # --------------------------------------------------------------
        # Message
        # --------------------------------------------------------------

        if action == "submit":

            messages.success(
                request,
                (
                    "Le rapport d'activité "
                    "a été transmis."
                ),
            )

        else:

            messages.success(
                request,
                (
                    "Le rapport d'activité "
                    "a été enregistré."
                ),
            )

        if action == "submit":
            return redirect(
                self.get_submit_success_url()
            )

        return redirect(
            self.get_report_url(
                report.period_start_date
            )
        )

    def get_submit_success_url(self) -> str:
        """
        Destination après transmission du rapport.

        La vue Bureau conserve son comportement historique.
        Les interfaces spécialisées peuvent le redéfinir.
        """

        return "home"
    
    # ------------------------------------------------------------------
    # Statut
    # ------------------------------------------------------------------

    @staticmethod
    def get_submitted_status():
        """
        Retourne le statut SUBMITTED
        du catalogue ACTIVITY_REPORT.
        """

        status = (
            CatalogValue.objects
            .filter(
                catalog_type__code=(
                    "ACTIVITY_REPORT"
                ),
                catalog_type__is_active=True,
                code="SUBMITTED",
                is_active=True,
            )
            .select_related(
                "catalog_type"
            )
            .first()
        )

        if status is None:

            raise RuntimeError(
                (
                    "Le statut SUBMITTED du "
                    "catalogue ACTIVITY_REPORT "
                    "n'est pas configuré."
                )
            )

        return status

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    @staticmethod
    def get_report_url(
        week_start: date,
    ) -> str:

        base_url = reverse(
            "reporting:week"
        )

        return (
            f"{base_url}"
            f"?week={week_start.isoformat()}"
        )


# ======================================================================
# Liste des rapports à valider
# ======================================================================

class ActivityReportReviewScopeMixin:
    """
    Périmètre des rapports à valider : projets administrables par
    l'utilisateur, filtres projet / état et cumuls d'heures.

    Le tri est appliqué ensuite par la liste EDF.
    """

    # ------------------------------------------------------------------
    # Queryset
    # ------------------------------------------------------------------

    def get_queryset(self):

        user = self.request.user

        queryset = (
            ActivityReportProjectReview.objects
            .select_related(
                "activity_report",
                "activity_report__user",
                "project",
                "project__company",
                "reviewed_by",
            )
            .annotate(
                regular_hours_total=Coalesce(
                    Sum(
                        (
                            "activity_report__"
                            "lines__entries__"
                            "regular_hours"
                        ),
                        filter=Q(
                            activity_report__lines__is_active=True,
                            activity_report__lines__task__work_package__project=(
                                models.F("project")
                            ),
                        ),
                    ),
                    Value(0),
                    output_field=DecimalField(
                        max_digits=8,
                        decimal_places=2,
                    ),
                ),
                overtime_hours_total=Coalesce(
                    Sum(
                        (
                            "activity_report__"
                            "lines__entries__"
                            "overtime_hours"
                        ),
                        filter=Q(
                            activity_report__lines__is_active=True,
                            activity_report__lines__task__work_package__project=(
                                models.F("project")
                            ),
                        ),
                    ),
                    Value(0),
                    output_field=DecimalField(
                        max_digits=8,
                        decimal_places=2,
                    ),
                ),
            )
            .annotate(
                total_hours=(
                    models.F("regular_hours_total")
                    + models.F("overtime_hours_total")
                ),
            )
        )

        # --------------------------------------------------------------
        # Périmètre
        # --------------------------------------------------------------

        administrable_projects = (
            ProjectAuthorizationService
            .get_administrable_projects(user)
        )

        queryset = queryset.filter(
            project__in=administrable_projects,
        )

        project_id = (
            self.request.GET.get("project")
            or ""
        ).strip()

        if project_id:
            queryset = queryset.filter(
                project_id=project_id,
            )
        # --------------------------------------------------------------
        # Filtre état
        # --------------------------------------------------------------

        status = (
            self.request.GET.get(
                "status"
            )
        )

        if status in {
            ActivityReportProjectReviewStatus.PENDING,
            ActivityReportProjectReviewStatus.VALIDATED,
            ActivityReportProjectReviewStatus.IGNORED,
        }:

            queryset = queryset.filter(
                status=status
            )

        return queryset


class ActivityReportReviewListView(
    LoginRequiredMixin,
    EPListViewMixin,
    ActivityReportReviewScopeMixin,
    ListView,
):
    """
    Activités projet transmises et disponibles
    pour validation.

    Un chef de projet voit les projets dont il
    est responsable.

    Un administrateur client voit les projets
    de sa société.

    Un administrateur système voit l'ensemble.
    """

    model = ActivityReportProjectReview

    template_name = (
        "reporting/"
        "activity_report_review_list.html"
    )

    context_object_name = "reviews"

    list_definition = ACTIVITY_REPORT_REVIEW_LIST_DEFINITION
    row_actions_template = (
        "reporting/activity_report_review_actions.html"
    )
    list_filters_template = (
        "reporting/activity_report_review_filters.html"
    )

    # ------------------------------------------------------------------
    # Accès
    # ------------------------------------------------------------------

    def dispatch(
        self,
        request,
        *args,
        **kwargs,
    ):
        if not can_review_activity_reports(
            request.user
        ):
            raise Http404(
                "Vous n'êtes pas autorisé "
                "à consulter les rapports à valider."
            )

        return super().dispatch(
            request,
            *args,
            **kwargs,
        )

    # ------------------------------------------------------------------
    # Tri et présentation des lignes
    # ------------------------------------------------------------------

    def get_sort_field_map(self) -> dict[str, str]:
        return {
            "week_display": (
                "activity_report__period_start_date"
            ),
            "project_display": "project__reference",
            "collaborator_display": (
                "activity_report__user__last_name"
            ),
            "regular_hours_display": "regular_hours_total",
            "overtime_hours_display": "overtime_hours_total",
            "total_hours_display": "total_hours",
            "status_display": "status",
        }

    def get_sort_descending(self) -> bool:
        """
        Les rapports les plus récents d'abord, tant que
        l'utilisateur n'a pas choisi de tri.
        """

        if self.request.GET.get("sort"):
            return super().get_sort_descending()

        return self.request.GET.get("direction", "desc") == "desc"

    def paginate_queryset(self, queryset, page_size):
        paginator, page, object_list, is_paginated = (
            super().paginate_queryset(queryset, page_size)
        )

        rows = list(object_list)

        for review in rows:
            report = review.activity_report

            review.week_display = (
                f"{report.period_start_date:%d/%m/%Y} - "
                f"{report.period_end_date:%d/%m/%Y}"
            )
            review.project_display = (
                f"{review.project.reference} - "
                f"{review.project.name}"
            )
            review.collaborator_display = str(report.user)
            review.regular_hours_display = number_format(
                review.regular_hours_total, 2,
            )
            review.overtime_hours_display = number_format(
                review.overtime_hours_total, 2,
            )
            review.total_hours_display = number_format(
                review.total_hours, 2,
            )
            review.status_display = review.get_status_display()

        page.object_list = rows

        return paginator, page, rows, is_paginated

    def get_caller_url(self) -> str | None:
        """
        Retourne l'URL appelante lorsqu'elle est interne
        à l'application.
        """

        candidate = (
            self.request.GET.get("next")
            or ""
        ).strip()

        if (
            candidate
            and url_has_allowed_host_and_scheme(
                candidate,
                allowed_hosts={
                    self.request.get_host(),
                },
                require_https=self.request.is_secure(),
            )
        ):
            return candidate

        return None


    def get_return_url(self) -> str:
        """
        Retourne l'appelant ou, à défaut, la liste des projets.
        """

        return (
            self.get_caller_url()
            or reverse("projects:list")
        )


    def get_return_label(self) -> str:
        """
        Adapte le libellé à l'origine de l'appel.
        """

        if self.get_caller_url():
            return "Retour au projet"

        return "Retour aux projets"

    # ------------------------------------------------------------------
    # Contexte
    # ------------------------------------------------------------------

    def get_context_data(
        self,
        **kwargs,
    ):
        context = super().get_context_data(
            **kwargs
        )

        context["selected_status"] = self.request.GET.get(
            "status",
            "",
        )
        context["status_choices"] = (
            ActivityReportProjectReviewStatus.choices
        )
        context["selected_project_id"] = (
            self.request.GET.get("project") or ""
        ).strip()
        context["caller_url"] = self.get_caller_url()
        context["return_url"] = self.get_return_url()
        context["return_label"] = self.get_return_label()
        context["page_title"] = "Rapports d'activité"
        context["page_subtitle"] = (
            "Activités projet transmises par les collaborateurs"
        )
        context["page_back_url"] = self.get_return_url()
        context["page_back_label"] = self.get_return_label()

        return context
    
   
# ======================================================================
# Détail / validation d'un rapport
# ======================================================================

class ActivityReportReviewDetailView(
    LoginRequiredMixin,
    DetailView,
):
    """
    Consultation d'un rapport transmis
    côté CP / administrateur.

    La review porte sur un projet donné,
    mais le rapport complet de l'utilisateur
    est affiché à titre informatif.
    """

    model = ActivityReportProjectReview

    template_name = (
        "reporting/"
        "activity_report_review_detail.html"
    )

    context_object_name = "review"

    # ------------------------------------------------------------------
    # Accès
    # ------------------------------------------------------------------

    def dispatch(
        self,
        request,
        *args,
        **kwargs,
    ):
        if not can_review_activity_reports(
            request.user
        ):
            raise Http404(
                "Vous n'êtes pas autorisé "
                "à consulter les rapports à valider."
            )

        return super().dispatch(
            request,
            *args,
            **kwargs,
        )

    # ------------------------------------------------------------------
    # Queryset / sécurité
    # ------------------------------------------------------------------

    def get_queryset(self):

        user = self.request.user

        administrable_projects = (
            ProjectAuthorizationService
            .get_administrable_projects(user)
        )

        return (
            ActivityReportProjectReview.objects
            .select_related(
                "activity_report",
                "activity_report__user",
                "project",
                "project__company",
                "reviewed_by",
            )
            .filter(
                project__in=administrable_projects,
            )
        )
        
    # ------------------------------------------------------------------
    # Entrées du rapport
    # ------------------------------------------------------------------

    def get_report_entries(self):

        report = (
            self.object.activity_report
        )

        project = (
            self.object.project
        )

        return (
            ActivityReportEntry.objects
            .filter(
                activity_report_line__activity_report=(
                    report
                ),
                activity_report_line__is_active=True,
                activity_report_line__task__isnull=False,
                activity_report_line__task__work_package__project=(
                    project
                ),
            )
            .select_related(
                "activity_report_line",
                (
                    "activity_report_line__"
                    "task"
                ),
                (
                    "activity_report_line__"
                    "task__work_package"
                ),
                (
                    "activity_report_line__"
                    "task__work_package__project"
                ),
            )
            .order_by(
                "activity_report_line__created_at",
                "activity_date",
            )
        )
        
    # ------------------------------------------------------------------
    # Présentation
    # ------------------------------------------------------------------

    def build_report_rows(self):
        """
        Regroupe les entrées par ligne et calcule
        les totaux de chaque ligne.
        """

        rows_by_line = {}

        for entry in self.get_report_entries():

            line = (
                entry.activity_report_line
            )

            if line.pk not in rows_by_line:

                if line.task_id:

                    task = line.task

                    project = (
                        task
                        .work_package
                        .project
                    )

                    rows_by_line[
                        line.pk
                    ] = {
                        "line": line,
                        "kind": "task",
                        "label": (
                            f"{task.code} - "
                            f"{task.name}"
                        ),
                        "project": project,
                        "project_label": (
                            f"{project.reference} - "
                            f"{project.name}"
                        ),
                        "is_review_project": (
                            project.pk
                            == self.object.project_id
                        ),
                        "entries": [],
                    }

                else:

                    rows_by_line[
                        line.pk
                    ] = {
                        "line": line,
                        "kind": "activity",
                        "label": (
                            line.line_type.label
                        ),
                        "project": None,
                        "project_label": "",
                        "is_review_project": False,
                        "entries": [],
                    }

            rows_by_line[
                line.pk
            ]["entries"].append(entry)

        # --------------------------------------------------------------
        # Totaux par ligne
        # --------------------------------------------------------------

        for row in rows_by_line.values():

            regular_total = sum(
                (
                    entry.regular_hours
                    for entry
                    in row["entries"]
                ),
                Decimal("0.00"),
            )

            overtime_total = sum(
                (
                    entry.overtime_hours
                    for entry
                    in row["entries"]
                ),
                Decimal("0.00"),
            )

            row[
                "regular_total"
            ] = regular_total

            row[
                "overtime_total"
            ] = overtime_total

            row[
                "total"
            ] = (
                regular_total
                + overtime_total
            )

        return list(
            rows_by_line.values()
        )

    # ------------------------------------------------------------------
    # Contexte
    # ------------------------------------------------------------------

    def get_context_data(
        self,
        **kwargs,
    ):
        context = super().get_context_data(
            **kwargs
        )

        report = (
            self.object.activity_report
        )

        rows = (
            self.build_report_rows()
        )

        week_start = (
            report.period_start_date
        )

        week_end = (
            report.period_end_date
        )

        days = [
            week_start
            + timedelta(days=offset)
            for offset in range(7)
        ]

        # --------------------------------------------------------------
        # Totaux semaine
        # --------------------------------------------------------------

        regular_total = sum(
            (
                row["regular_total"]
                for row in rows
            ),
            Decimal("0.00"),
        )

        overtime_total = sum(
            (
                row["overtime_total"]
                for row in rows
            ),
            Decimal("0.00"),
        )

        week_total = (
            regular_total
            + overtime_total
        )

        # --------------------------------------------------------------
        # Totaux par jour
        # --------------------------------------------------------------

        day_totals = []

        for day in days:

            day_total = Decimal(
                "0.00"
            )

            for row in rows:

                for entry in row[
                    "entries"
                ]:

                    if (
                        entry.activity_date
                        != day
                    ):
                        continue

                    day_total += (
                        entry.regular_hours
                        + entry.overtime_hours
                    )

            day_totals.append(
                day_total
            )

        # --------------------------------------------------------------
        # Validation
        # --------------------------------------------------------------

        is_validated = (
            self.object.status
            == ActivityReportProjectReviewStatus.VALIDATED
        )

        is_ignored = (
            self.object.status
            == ActivityReportProjectReviewStatus.IGNORED
        )

        user = self.request.user
        project = self.object.project

        can_validate = (
            not is_validated
            and not is_ignored
            and can_validate_activity_report_project(
                user,
                project,
            )
        )
        
        # --------------------------------------------------------------
        # Contexte
        # --------------------------------------------------------------

        context.update(
            {
                "page_title": "Rapport d'activité",
                "page_subtitle": (
                    f"{report.user} — semaine du "
                    f"{week_start:%d/%m/%Y} au {week_end:%d/%m/%Y}"
                ),
                "page_back_url": reverse("reporting:review-list"),
                "page_back_label": "Retour",
                "report": report,
                "report_rows": rows,
                "days": days,
                "day_totals": day_totals,
                "week_start": week_start,
                "week_end": week_end,
                "regular_total": (
                    regular_total
                ),
                "overtime_total": (
                    overtime_total
                ),
                "week_total": (
                    week_total
                ),
                "is_validated": (
                    is_validated
                ),
                "is_ignored": is_ignored,
                "can_validate": (
                    can_validate
                ),
            }
        )

        return context

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def post(
        self,
        request,
        *args,
        **kwargs,
    ):
        self.object = self.get_object()

        action = request.POST.get(
            "action"
        )

        if action not in {
            "validate",
            "ignore",
        }:
            raise Http404(
                "Action inconnue."
            )

        # --------------------------------------------------------------
        # Déjà validé
        # --------------------------------------------------------------

        if (
            self.object.status
            != ActivityReportProjectReviewStatus.PENDING
        ):

            messages.warning(
                request,
                (
                    "Ce rapport a déjà été traité "
                    "pour ce projet."
                ),
            )

            return redirect(
                "reporting:review-detail",
                pk=self.object.pk,
            )

        # --------------------------------------------------------------
        # Contrôle des droits
        # --------------------------------------------------------------

        user = request.user
        project = self.object.project

        if not can_validate_activity_report_project(
            user,
            project,
        ):
            raise Http404(
                "Vous n'êtes pas autorisé à traiter ce projet."
            )

        # --------------------------------------------------------------
        # Validation
        # --------------------------------------------------------------

        with transaction.atomic():

            self.object = (
                ActivityReportProjectReview.objects
                .select_for_update()
                .select_related("project")
                .get(pk=self.object.pk)
            )

            if (
                self.object.status
                != ActivityReportProjectReviewStatus.PENDING
            ):
                messages.warning(
                    request,
                    "Ce rapport a déjà été traité pour ce projet.",
                )

                return redirect(
                    "reporting:review-detail",
                    pk=self.object.pk,
                )

            if action == "validate":
                self.object.status = (
                    ActivityReportProjectReviewStatus
                    .VALIDATED
                )
                message = (
                    "Le rapport d'activité a été validé "
                    "pour ce projet."
                )
            else:
                self.object.status = (
                    ActivityReportProjectReviewStatus
                    .IGNORED
                )
                message = (
                    "Le rapport d'activité a été ignoré "
                    "pour ce projet."
                )

            self.object.reviewed_by = (
                user
            )

            self.object.reviewed_at = (
                timezone.now()
            )

            self.object.full_clean()

            self.object.save(
                update_fields=[
                    "status",
                    "reviewed_by",
                    "reviewed_at",
                    "updated_at",
                ]
            )

            if action == "validate":
                TaskWorkloadService.synchronize_project(
                    project=project,
                )

        messages.success(request, message)

        return redirect(
            "reporting:review-detail",
            pk=self.object.pk,
        )
