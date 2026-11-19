

from __future__ import annotations

from datetime import date

from django.db.models import Prefetch

from apps.projects.services.access import (
    ProjectAccessService,
)
from apps.tasks.models import Task, TaskAssignment


class ChantierProjectContextService:
    """
    Gère les projets et les tâches présentés dans Chantier.

    Le projet courant est un contexte de navigation enregistré en
    session. L'accueil, lui, reste personnel : il peut présenter des
    tâches et projets provenant de plusieurs chantiers accessibles.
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

    @classmethod
    def get_assigned_active_tasks(
        cls,
        *,
        user,
        project=None,
    ):
        """
        Retourne les tâches actives affectées à l'utilisateur.

        Si ``project`` est renseigné, le résultat est limité à ce
        chantier. Sinon, les tâches de tous les projets accessibles
        sont retournées : usage de l'accueil personnel Chantier.
        """

        accessible_projects = cls.get_accessible_projects(
            user=user,
        )

        queryset = (
            Task.objects
            .filter(
                work_package__project__in=accessible_projects,
                work_package__is_active=True,
                is_active=True,
                assignments__user=user,
                assignments__is_active=True,
            )
            .select_related(
                "work_package",
                "work_package__project",
                "status",
            )
            .prefetch_related(
                Prefetch(
                    "assignments",
                    queryset=(
                        TaskAssignment.objects
                        .filter(
                            is_active=True,
                            user__is_active=True,
                        )
                        .select_related(
                            "user",
                            "role",
                        )
                        .order_by(
                            "user__last_name",
                            "user__first_name",
                        )
                    ),
                    to_attr="active_assignments",
                )
            )
        )

        if project is not None:
            queryset = queryset.filter(
                work_package__project=project,
            )

        return (
            queryset
            .order_by(
                "start_date",
                "end_date",
                "name",
            )
            .distinct()
        )

    @classmethod
    def get_assigned_tasks_for_period(
        cls,
        *,
        user,
        period_start: date,
        period_end: date,
        project=None,
    ):
        """
        Retourne les tâches dont la période réelle recouvre la période
        demandée.

        Les tâches sans dates réelles ne figurent pas dans les sections
        « aujourd'hui » et « semaine ». Elles restent visibles dans la
        liste détaillée du chantier.
        """

        return cls.get_assigned_active_tasks(
            user=user,
            project=project,
        ).filter(
            start_date__lte=period_end,
            end_date__gte=period_start,
        )

    @classmethod
    def get_assigned_tasks_for_day(
        cls,
        *,
        user,
        selected_date: date,
        project=None,
    ):
        return cls.get_assigned_tasks_for_period(
            user=user,
            project=project,
            period_start=selected_date,
            period_end=selected_date,
        )

    @classmethod
    def get_assigned_project_ids(
        cls,
        *,
        user,
    ):
        """
        Identifiants des projets pour lesquels l'utilisateur possède au
        moins une affectation active.

        Cette méthode reste disponible pour les futurs écrans qui
        devront distinguer les projets accessibles des projets où
        l'utilisateur intervient directement.
        """

        return (
            cls.get_assigned_active_tasks(
                user=user,
            )
            .values_list(
                "work_package__project_id",
                flat=True,
            )
            .distinct()
        )