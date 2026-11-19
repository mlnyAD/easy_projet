

from __future__ import annotations

from datetime import (
    date,
    timedelta,
)

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from apps.chantier.forms import ChantierTaskMessageForm
from apps.chantier.services.messages import (
    ChantierMessageService,
)
from apps.chantier.services.project_context import (
    ChantierProjectContextService,
)
from apps.communications.services import CommunicationService
from apps.projects.models import ProjectMembership
from apps.tasks.models import Task


class ChantierProjectContextMixin:
    """
    Fournit le projet actuellement choisi dans Chantier.
    """

    def get_accessible_projects(self):
        return (
            ChantierProjectContextService
            .get_accessible_projects(
                user=self.request.user,
            )
        )

    def get_current_project(self):
        return (
            ChantierProjectContextService
            .get_current_project(
                user=self.request.user,
                session=self.request.session,
            )
        )


class ChantierHomeView(
    LoginRequiredMixin,
    ChantierProjectContextMixin,
    TemplateView,
):
    """
    Accueil personnel de l'interface Chantier.

    L'accueil ne dépend pas du chantier sélectionné : il présente les
    tâches de l'utilisateur sur l'ensemble de ses projets accessibles.
    Le projet courant reste utile aux écrans de navigation détaillée.
    """

    template_name = "chantier/home.html"

    def get_week_start(self) -> date:
        """
        Retourne le lundi de la semaine demandée.

        Sans paramètre ``week``, la semaine courante est utilisée.
        Une date quelconque est ramenée au lundi correspondant.
        """

        value = self.request.GET.get(
            "week",
        )

        if value:
            try:
                selected_date = date.fromisoformat(
                    value,
                )
            except ValueError as error:
                raise Http404(
                    "La semaine demandée est invalide."
                ) from error
        else:
            selected_date = timezone.localdate()

        return (
            selected_date
            - timedelta(
                days=selected_date.weekday(),
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(
            **kwargs,
        )

        today = timezone.localdate()

        week_start = self.get_week_start()

        week_end = (
            week_start
            + timedelta(days=6)
        )

        previous_week = (
            week_start
            - timedelta(days=7)
        )

        next_week = (
            week_start
            + timedelta(days=7)
        )

        current_project = self.get_current_project()

        today_tasks = (
            ChantierProjectContextService
            .get_assigned_tasks_for_day(
                user=self.request.user,
                selected_date=today,
            )
        )

        week_tasks = (
            ChantierProjectContextService
            .get_assigned_tasks_for_period(
                user=self.request.user,
                period_start=week_start,
                period_end=week_end,
            )
        )

        accessible_projects = (
            self.get_accessible_projects()
        )

        context.update(
            {
                "current_project": current_project,
                "today": today,
                "week_start": week_start,
                "week_end": week_end,
                "previous_week": previous_week,
                "next_week": next_week,
                "today_tasks": today_tasks,
                "week_tasks": week_tasks,
                "projects": accessible_projects,
                "project_count": (
                    accessible_projects.count()
                ),
                "assigned_task_count": (
                    ChantierProjectContextService
                    .get_assigned_active_tasks(
                        user=self.request.user,
                    )
                    .count()
                ),
                "unread_message_count": (
                    ChantierMessageService.get_unread_count(
                        user=self.request.user,
                        project=current_project,
                    )
                    if current_project is not None
                    else 0
                ),
            }
        )

        return context
    

class ChantierProjectSelectView(
    LoginRequiredMixin,
    ChantierProjectContextMixin,
    View,
):
    """
    Enregistre le chantier choisi puis ouvre sa fiche.
    """

    def post(
        self,
        request,
        *,
        project_pk,
    ):
        project = self.get_accessible_projects().filter(
            pk=project_pk,
        ).first()

        if project is None:
            raise Http404

        ChantierProjectContextService.select_project(
            user=request.user,
            session=request.session,
            project=project,
        )

        return redirect(
            "chantier:project-detail",
            project_pk=project.pk,
        )
        

class ChantierProjectDetailView(
    LoginRequiredMixin,
    ChantierProjectContextMixin,
    TemplateView,
):
    """
    Présente les informations essentielles du chantier sélectionné.
    """

    template_name = "chantier/project_detail.html"

    def dispatch(
        self,
        request,
        *args,
        **kwargs,
    ):
        self.current_project = self.get_current_project()

        if (
            self.current_project is None
            or self.current_project.pk
            != kwargs["project_pk"]
        ):
            raise Http404

        return super().dispatch(
            request,
            *args,
            **kwargs,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(
            **kwargs,
        )

        participants = (
            ProjectMembership.objects
            .filter(
                project=self.current_project,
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
        )

        context.update(
            {
                "current_project": self.current_project,
                "project": self.current_project,
                "participants": participants,
                "tasks": (
                    ChantierProjectContextService
                    .get_assigned_active_tasks(
                        user=self.request.user,
                        project=self.current_project,
                    )
                ),
                "unread_message_count": (
                    ChantierMessageService.get_unread_count(
                        user=self.request.user,
                        project=self.current_project,
                    )
                ),
            }
        )

        return context
        
    
class ChantierTaskListView(
    LoginRequiredMixin,
    ChantierProjectContextMixin,
    TemplateView,
):
    """
    Liste mobile des tâches affectées à l'utilisateur
    pour le chantier sélectionné.
    """

    template_name = "chantier/task_list.html"

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        if self.get_current_project() is None:
            return redirect(
                "chantier:home",
            )

        return super().get(
            request,
            *args,
            **kwargs,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(
            **kwargs,
        )

        current_project = self.get_current_project()

        context["current_project"] = current_project

        context["tasks"] = (
            ChantierProjectContextService
            .get_assigned_active_tasks(
                user=self.request.user,
                project=current_project,
            )
        )

        context["show_task_message_action"] = True

        return context


class ChantierTaskMessageView(
    LoginRequiredMixin,
    ChantierProjectContextMixin,
    View,
):
    """
    Permet à un compagnon d'écrire au chef de projet titulaire
    depuis une tâche qui lui est affectée.
    """

    template_name = "chantier/task_message.html"

    def dispatch(
        self,
        request,
        *args,
        **kwargs,
    ):
        self.current_project = self.get_current_project()

        if self.current_project is None:
            return redirect(
                "chantier:home",
            )

        return super().dispatch(
            request,
            *args,
            **kwargs,
        )

    def get(
        self,
        request,
        *,
        task_pk,
    ):
        task = self.get_task(
            task_pk=task_pk,
        )

        return self.render_form(
            request=request,
            task=task,
            form=ChantierTaskMessageForm(),
        )

    def post(
        self,
        request,
        *,
        task_pk,
    ):
        task = self.get_task(
            task_pk=task_pk,
        )

        form = ChantierTaskMessageForm(
            request.POST,
        )

        if not form.is_valid():
            return self.render_form(
                request=request,
                task=task,
                form=form,
            )

        project_manager = self.get_project_manager()

        if project_manager is None:
            form.add_error(
                None,
                (
                    "Aucun chef de projet titulaire actif n'est "
                    "configuré pour ce chantier."
                ),
            )

            return self.render_form(
                request=request,
                task=task,
                form=form,
            )

        subject = (
            f"{self.current_project.reference} — "
            f"{task.name}"
        )

        try:
            CommunicationService.send_project_member_message(
                project=self.current_project,
                author=request.user,
                recipient=project_manager.user,
                subject=subject,
                body=form.cleaned_data["body"],
            )
        except ValidationError as error:
            form.add_error(
                None,
                error.messages[0],
            )

            return self.render_form(
                request=request,
                task=task,
                form=form,
            )

        messages.success(
            request,
            "Votre message a été envoyé au chef de projet.",
        )

        return redirect(
            "chantier:task-list",
        )

    def get_task(
        self,
        *,
        task_pk,
    ) -> Task:
        return get_object_or_404(
            Task.objects.select_related(
                "work_package",
                "work_package__project",
                "status",
            )
            .filter(
                pk=task_pk,
                is_active=True,
                work_package__is_active=True,
                work_package__project=self.current_project,
                assignments__user=self.request.user,
                assignments__is_active=True,
            )
            .distinct()
        )

    def get_project_manager(self):
        return (
            ProjectMembership.objects
            .select_related(
                "user",
            )
            .filter(
                project=self.current_project,
                is_active=True,
                user__is_active=True,
                is_project_manager_responsible=True,
                role__catalog_type__code=(
                    "USER_PROJECT_ROLE"
                ),
                role__code="PROJECT_MANAGER",
            )
            .first()
        )

    def render_form(
        self,
        *,
        request,
        task: Task,
        form: ChantierTaskMessageForm,
    ):
        return render(
            request,
            self.template_name,
            {
                "current_project": self.current_project,
                "task": task,
                "form": form,
                "project_manager": (
                    self.get_project_manager()
                ),
            },
        )


class ChantierMessageListView(
    LoginRequiredMixin,
    ChantierProjectContextMixin,
    TemplateView,
):
    """
    Liste des conversations du chantier sélectionné.
    """

    template_name = "chantier/message_list.html"

    def get(
        self,
        request,
        *args,
        **kwargs,
    ):
        if self.get_current_project() is None:
            return redirect(
                "chantier:home",
            )

        return super().get(
            request,
            *args,
            **kwargs,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(
            **kwargs,
        )

        current_project = self.get_current_project()

        context["current_project"] = current_project

        context["conversations"] = (
            ChantierMessageService.get_conversations(
                user=self.request.user,
                project=current_project,
            )
        )

        context["unread_message_count"] = (
            ChantierMessageService.get_unread_count(
                user=self.request.user,
                project=current_project,
            )
        )

        return context


class ChantierMessageDetailView(
    LoginRequiredMixin,
    ChantierProjectContextMixin,
    View,
):
    """
    Lecture et réponse dans une conversation du chantier courant.
    """

    template_name = "chantier/message_detail.html"

    def dispatch(
        self,
        request,
        *args,
        **kwargs,
    ):
        self.current_project = self.get_current_project()

        if self.current_project is None:
            return redirect(
                "chantier:home",
            )

        return super().dispatch(
            request,
            *args,
            **kwargs,
        )

    def get(
        self,
        request,
        *,
        conversation_pk,
    ):
        conversation = self.get_conversation(
            conversation_pk=conversation_pk,
        )

        ChantierMessageService.mark_conversation_as_read(
            conversation=conversation,
            user=request.user,
        )

        return self.render_detail(
            request=request,
            conversation=conversation,
            form=ChantierTaskMessageForm(),
        )

    def post(
        self,
        request,
        *,
        conversation_pk,
    ):
        conversation = self.get_conversation(
            conversation_pk=conversation_pk,
        )

        form = ChantierTaskMessageForm(
            request.POST,
        )

        if not form.is_valid():
            return self.render_detail(
                request=request,
                conversation=conversation,
                form=form,
            )

        recipient = (
            ChantierMessageService.get_reply_recipient(
                conversation=conversation,
                user=request.user,
            )
        )

        if recipient is None:
            form.add_error(
                None,
                "Aucun interlocuteur disponible pour répondre.",
            )

            return self.render_detail(
                request=request,
                conversation=conversation,
                form=form,
            )

        try:
            CommunicationService.send_project_member_message(
                project=self.current_project,
                author=request.user,
                recipient=recipient,
                subject=conversation.title,
                body=form.cleaned_data["body"],
                conversation=conversation,
            )
        except ValidationError as error:
            form.add_error(
                None,
                error.messages[0],
            )

            return self.render_detail(
                request=request,
                conversation=conversation,
                form=form,
            )

        messages.success(
            request,
            "Votre réponse a été envoyée.",
        )

        return redirect(
            "chantier:message-detail",
            conversation_pk=conversation.pk,
        )

    def get_conversation(
        self,
        *,
        conversation_pk,
    ):
        conversation = (
            ChantierMessageService.get_conversation(
                user=self.request.user,
                project=self.current_project,
                conversation_pk=conversation_pk,
            )
        )

        if conversation is None:
            raise Http404

        return conversation

    def render_detail(
        self,
        *,
        request,
        conversation,
        form,
    ):
        return render(
            request,
            self.template_name,
            {
                "current_project": self.current_project,
                "conversation": conversation,
                "conversation_messages": (
                    ChantierMessageService
                    .get_conversation_messages(
                        conversation=conversation,
                    )
                ),
                "reply_recipient": (
                    ChantierMessageService
                    .get_reply_recipient(
                        conversation=conversation,
                        user=request.user,
                    )
                ),
                "form": form,
                "unread_message_count": (
                    ChantierMessageService
                    .get_unread_count(
                        user=request.user,
                        project=self.current_project,
                    )
                ),
            },
        )