"""
Replanification d'une tâche depuis le Gantt.

Le service calcule d'abord un plan (aucune écriture) puis, après accord
de l'utilisateur, l'applique en une transaction.

Règles :
- une tâche terminée n'est jamais modifiée ;
- les dates sont des jours calendaires (week-ends non traités) ;
- les heures prévues ne changent pas ;
- les successeurs sont décalés (jamais avancés) pour respecter leurs
  dépendances FS, SS, FF et SF ; un successeur terminé n'est pas touché ;
- si les dates sortent de celles du lot (ou du lot vers le projet), le
  plan propose d'étendre le lot et le projet ; l'extension exige une
  confirmation explicite.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import date, timedelta

from django.db import transaction

from apps.projects.models import Project
from apps.projects.services.authorization import (
    ProjectAuthorizationService,
)
from apps.tasks.models import Task, TaskDependency
from apps.work.models import WorkPackage

DONE_STATUS_CODE = "DONE"
MAX_PROPAGATION_STEPS = 100_000


class ReschedulingError(Exception):
    """Replanification refusée ; le message est destiné à l'utilisateur."""

    def __init__(self, message: str, *, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class DateChange:
    kind: str  # "task" | "work_package" | "project"
    object_id: str
    label: str
    old_start: date | None
    old_end: date | None
    new_start: date | None
    new_end: date | None
    reason: str = ""

    def as_dict(self) -> dict:
        return {
            "kind": self.kind,
            "id": self.object_id,
            "label": self.label,
            "old_start": _iso(self.old_start),
            "old_end": _iso(self.old_end),
            "new_start": _iso(self.new_start),
            "new_end": _iso(self.new_end),
            "reason": self.reason,
        }


@dataclass
class ReschedulePlan:
    task_changes: list[DateChange] = field(default_factory=list)
    extensions: list[DateChange] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    # Objets à enregistrer (non exposés).
    _tasks: dict = field(default_factory=dict, repr=False)
    _work_packages: dict = field(default_factory=dict, repr=False)
    _project: Project | None = field(default=None, repr=False)
    _project_dates: tuple = field(default=(None, None), repr=False)

    @property
    def requires_extension(self) -> bool:
        return bool(self.extensions)

    def as_dict(self) -> dict:
        return {
            "task_changes": [c.as_dict() for c in self.task_changes],
            "extensions": [c.as_dict() for c in self.extensions],
            "warnings": list(self.warnings),
            "requires_extension": self.requires_extension,
        }


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _task_dates(task: Task) -> tuple[date | None, date | None]:
    return (
        task.start_date or task.initial_start_date,
        task.end_date or task.initial_end_date,
    )


def _is_done(task: Task) -> bool:
    return task.status.code == DONE_STATUS_CODE


class TaskReschedulingService:
    # ------------------------------------------------------------------
    # Plan
    # ------------------------------------------------------------------

    @classmethod
    def plan(
        cls,
        *,
        user,
        task: Task,
        new_start: date,
        new_end: date,
    ) -> ReschedulePlan:
        project = task.work_package.project

        if not ProjectAuthorizationService.can_administer_project(
            user=user, project=project
        ):
            raise ReschedulingError(
                "Vous n'avez pas le droit de replanifier ce projet.",
                status=403,
            )

        if not project.is_active:
            raise ReschedulingError(
                "Le projet est inactif : il est en consultation seule."
            )

        if _is_done(task):
            raise ReschedulingError(
                "Une tâche terminée ne peut pas être replanifiée."
            )

        if new_end < new_start:
            raise ReschedulingError(
                "La date de fin ne peut pas être antérieure à la date "
                "de début."
            )

        plan = ReschedulePlan()
        dates: dict = {task.pk: (new_start, new_end)}
        tasks: dict = {task.pk: task}

        cls._propagate_to_successors(plan, task, dates, tasks)

        for task_id, (start, end) in dates.items():
            item = tasks[task_id]
            old_start, old_end = _task_dates(item)

            if (old_start, old_end) == (start, end):
                continue

            plan.task_changes.append(
                DateChange(
                    kind="task",
                    object_id=str(item.pk),
                    label=f"{item.code} — {item.name}".strip(" —"),
                    old_start=old_start,
                    old_end=old_end,
                    new_start=start,
                    new_end=end,
                    reason=(
                        "Tâche déplacée"
                        if item.pk == task.pk
                        else "Décalée par une dépendance"
                    ),
                )
            )
            plan._tasks[item.pk] = (item, start, end)

        cls._plan_extensions(plan, project, dates, tasks)

        return plan

    @classmethod
    def _propagate_to_successors(cls, plan, task, dates, tasks) -> None:
        queue: deque = deque([task.pk])
        steps = 0

        while queue:
            steps += 1
            if steps > MAX_PROPAGATION_STEPS:
                raise ReschedulingError(
                    "Les dépendances forment une boucle : "
                    "replanification impossible."
                )

            predecessor_id = queue.popleft()
            pred_start, pred_end = dates[predecessor_id]

            dependencies = (
                TaskDependency.objects.filter(
                    predecessor_id=predecessor_id,
                    is_active=True,
                )
                .select_related(
                    "successor",
                    "successor__status",
                    "successor__work_package",
                )
            )

            for dependency in dependencies:
                successor = dependency.successor
                tasks.setdefault(successor.pk, successor)

                succ_start, succ_end = dates.get(
                    successor.pk, _task_dates(successor)
                )

                if succ_start is None or succ_end is None:
                    continue

                lag = timedelta(days=dependency.lag_days)
                kind = dependency.dependency_type

                if kind == TaskDependency.DependencyType.FINISH_TO_START:
                    shift = (pred_end + lag) - succ_start
                elif kind == TaskDependency.DependencyType.START_TO_START:
                    shift = (pred_start + lag) - succ_start
                elif kind == TaskDependency.DependencyType.FINISH_TO_FINISH:
                    shift = (pred_end + lag) - succ_end
                else:  # START_TO_FINISH
                    shift = (pred_start + lag) - succ_end

                if shift <= timedelta(0):
                    continue

                if _is_done(successor):
                    message = (
                        f"« {successor.name} » est terminée : elle n'est "
                        "pas décalée malgré sa dépendance."
                    )
                    if message not in plan.warnings:
                        plan.warnings.append(message)
                    continue

                dates[successor.pk] = (
                    succ_start + shift,
                    succ_end + shift,
                )
                queue.append(successor.pk)

    @classmethod
    def _plan_extensions(cls, plan, project, dates, tasks) -> None:
        # Lots concernés par au moins une tâche modifiée.
        by_work_package: dict = {}
        for task_id in dates:
            item = tasks[task_id]
            by_work_package.setdefault(item.work_package_id, []).append(
                task_id
            )

        project_start = project.start_date or project.initial_start_date
        project_end = project.end_date or project.initial_end_date
        wanted_project_start = project_start
        wanted_project_end = project_end

        for work_package_id, task_ids in by_work_package.items():
            work_package = tasks[task_ids[0]].work_package

            wp_start = (
                work_package.start_date or work_package.initial_start_date
            )
            wp_end = work_package.end_date or work_package.initial_end_date

            starts = [dates[i][0] for i in task_ids]
            ends = [dates[i][1] for i in task_ids]

            new_wp_start = wp_start
            new_wp_end = wp_end

            if wp_start is not None and min(starts) < wp_start:
                new_wp_start = min(starts)
            if wp_end is not None and max(ends) > wp_end:
                new_wp_end = max(ends)

            if (new_wp_start, new_wp_end) != (wp_start, wp_end):
                plan.extensions.append(
                    DateChange(
                        kind="work_package",
                        object_id=str(work_package.pk),
                        label=f"Lot {work_package.code} — {work_package.name}",
                        old_start=wp_start,
                        old_end=wp_end,
                        new_start=new_wp_start,
                        new_end=new_wp_end,
                        reason="Les tâches dépassent les dates du lot",
                    )
                )
                plan._work_packages[work_package.pk] = (
                    work_package,
                    new_wp_start,
                    new_wp_end,
                )

            # Le projet doit contenir les nouvelles dates du lot.
            if (
                wanted_project_start is not None
                and new_wp_start is not None
                and new_wp_start < wanted_project_start
            ):
                wanted_project_start = new_wp_start
            if (
                wanted_project_end is not None
                and new_wp_end is not None
                and new_wp_end > wanted_project_end
            ):
                wanted_project_end = new_wp_end

        if (wanted_project_start, wanted_project_end) != (
            project_start,
            project_end,
        ):
            plan.extensions.append(
                DateChange(
                    kind="project",
                    object_id=str(project.pk),
                    label=f"Projet {project.reference} — {project.name}",
                    old_start=project_start,
                    old_end=project_end,
                    new_start=wanted_project_start,
                    new_end=wanted_project_end,
                    reason="Les lots dépassent les dates du projet",
                )
            )
            plan._project = project
            plan._project_dates = (wanted_project_start, wanted_project_end)

    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def apply(cls, plan: ReschedulePlan, *, extend: bool) -> None:
        if plan.requires_extension and not extend:
            raise ReschedulingError(
                "Les dates dépassent celles du lot ou du projet : "
                "l'extension doit être confirmée.",
                status=409,
            )

        for task, start, end in plan._tasks.values():
            task.start_date = start
            task.end_date = end
            task.save(update_fields=["start_date", "end_date", "updated_at"])

        for work_package, start, end in plan._work_packages.values():
            work_package.start_date = start
            work_package.end_date = end
            work_package.save(
                update_fields=["start_date", "end_date", "updated_at"]
            )

        if plan._project is not None:
            start, end = plan._project_dates
            plan._project.start_date = start
            plan._project.end_date = end
            plan._project.save(
                update_fields=["start_date", "end_date", "updated_at"]
            )
