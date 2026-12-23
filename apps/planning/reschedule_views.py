from __future__ import annotations

from datetime import date

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views import View

from apps.projects.services.access import ProjectAccessService
from apps.tasks.models import Task

from .services.rescheduling import (
    ReschedulingError,
    TaskReschedulingService,
)


def _parse_date(raw: str | None, label: str) -> date:
    try:
        return date.fromisoformat((raw or "").strip())
    except ValueError as exc:
        raise ReschedulingError(
            f"{label} invalide (format attendu : AAAA-MM-JJ)."
        ) from exc


def _is_true(raw: str | None) -> bool:
    return (raw or "").strip().lower() in {"1", "true", "oui", "yes"}


class TaskRescheduleView(LoginRequiredMixin, View):
    """
    Replanification d'une tâche depuis le Gantt (JSON).

    Sans ``commit``, retourne seulement le plan (aperçu).
    Avec ``commit=1``, enregistre ; ``extend=1`` confirme l'extension
    des dates du lot et du projet si elle est nécessaire.
    """

    http_method_names = ["post"]

    def post(self, request, pk):
        accessible_projects = ProjectAccessService.get_accessible_projects(
            request.user
        )
        task = get_object_or_404(
            Task.objects.select_related(
                "status",
                "work_package",
                "work_package__project",
            ),
            pk=pk,
            work_package__project__in=accessible_projects,
        )

        try:
            plan = TaskReschedulingService.plan(
                user=request.user,
                task=task,
                new_start=_parse_date(
                    request.POST.get("start_date"), "Date de début"
                ),
                new_end=_parse_date(
                    request.POST.get("end_date"), "Date de fin"
                ),
            )

            applied = False

            if _is_true(request.POST.get("commit")):
                TaskReschedulingService.apply(
                    plan,
                    extend=_is_true(request.POST.get("extend")),
                )
                applied = True

        except ReschedulingError as exc:
            return JsonResponse({"error": str(exc)}, status=exc.status)

        return JsonResponse({**plan.as_dict(), "applied": applied})
