

from __future__ import annotations

from apps.projects.services.access import (
    ProjectAccessService,
)
from apps.tasks.models import Task, TaskAssignment


class ChantierProjectContextService:
    """
    Gère le chantier courant de la session Chantier.

    Un projet sélectionné est toujours vérifié dans le périmètre
    réellement accessible à l'utilisateur connecté.
    """

    SESSION_KEY = "chantier_current_project_id"

    @classmethod
    def get_accessible_projects(
        cls,
        *,
        user,
    ):
        return ProjectAccessService.get_accessible_projects(
            user,
        )

    @classmethod
    def get_current_project(
        cls,
        *,
        user,
        session,
    ):
        projects = cls.get_accessible_projects(
            user=user,
        )

        selected_project_id = session.get(
            cls.SESSION_KEY,
        )

        if selected_project_id:
            project = projects.filter(
                pk=selected_project_id,
            ).first()

            if project is not None:
                return project

            session.pop(
                cls.SESSION_KEY,
                None,
            )

        if projects.count() == 1:
            return projects.first()

        return None

    @classmethod
    def select_project(
        cls,
        *,
        user,
        session,
        project,
    ) -> None:
        if not cls.get_accessible_projects(
            user=user,
        ).filter(
            pk=project.pk,
        ).exists():
            raise ValueError(
                "Ce chantier n'est pas accessible."
            )

        session[cls.SESSION_KEY] = str(
            project.pk,
        )

    @staticmethod
    def get_assigned_active_tasks(
        *,
        user,
        project,
    ):
        return (
            Task.objects
            .filter(
                work_package__project=project,
                work_package__is_active=True,
                is_active=True,
                assignments__user=user,
                assignments__is_active=True,
            )
            .select_related(
                "work_package",
                "status",
            )
            .order_by(
                "end_date",
                "name",
            )
            .distinct()
        )

    @staticmethod
    def get_assigned_project_ids(
        *,
        user,
    ):
        return (
            TaskAssignment.objects
            .filter(
                user=user,
                is_active=True,
                task__is_active=True,
                task__work_package__is_active=True,
            )
            .values_list(
                "task__work_package__project_id",
                flat=True,
            )
            .distinct()
        )