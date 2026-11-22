


from __future__ import annotations

from django import forms
from django.db.models import Q

from apps.documents.models import Document
from apps.projects.models import Project, ProjectMembership
from apps.projects.services.authorization import (
    ProjectAuthorizationService,
)
from apps.users.models import User
from common.constants.opr import (
    OPR_LOCATION_LENGTH,
    OPR_REFERENCE_LENGTH,
)

from .models import Opr


class OprForm(forms.ModelForm):
    """Formulaire de création et de modification d'une OPR."""

    class Meta:
        model = Opr
        fields = (
            "project",
            "reference",
            "held_at",
            "location",
            "responsible",
            "plan_document",
            "is_active",
        )

        labels = {
            "is_active": "OPR active",
        }

        widgets = {
            "reference": forms.TextInput(
                attrs={
                    "maxlength": OPR_REFERENCE_LENGTH,
                    "autocomplete": "off",
                    "placeholder": "Générée automatiquement si vide",
                    "data-uppercase": True,
                    "data-trim": True,
                }
            ),
            "held_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "location": forms.TextInput(
                attrs={
                    "maxlength": OPR_LOCATION_LENGTH,
                    "autocomplete": "off",
                    "placeholder": "Lieu de l'opération",
                    "data-trim": True,
                }
            ),
        }

    def __init__(self, *args, user=None, **kwargs) -> None:
        super().__init__(*args, **kwargs)

        self.fields["reference"].required = False
        self.fields["held_at"].input_formats = (
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
        )

        if user is None:
            self.fields["project"].queryset = Project.objects.none()
        else:
            workable_projects = (
                ProjectAuthorizationService.get_workable_projects(user)
            )
            project_filter = Q(pk__in=workable_projects)

            if self.instance.pk:
                project_filter |= Q(pk=self.instance.project_id)

            self.fields["project"].queryset = (
                Project.objects.filter(project_filter)
                .select_related("owner_company")
                .order_by("reference", "name")
            )

        selected_project = self._get_selected_project()

        if selected_project is None:
            self.fields["responsible"].queryset = User.objects.none()
            self.fields["plan_document"].queryset = Document.objects.none()
            return

        member_ids = ProjectMembership.objects.filter(
            project=selected_project,
            is_active=True,
            user__is_active=True,
        ).values_list("user_id", flat=True)

        self.fields["responsible"].queryset = (
            User.objects.filter(pk__in=member_ids)
            .select_related("company")
            .order_by("last_name", "first_name")
        )
        self.fields["plan_document"].queryset = (
            Document.objects.filter(
                project=selected_project,
                trashed_at__isnull=True,
            )
            .order_by("title")
        )

    def _get_selected_project(self):
        project_id = None

        if self.is_bound:
            project_id = self.data.get(self.add_prefix("project"))
        elif self.instance.project_id:
            project_id = self.instance.project_id
        else:
            project_id = self.initial.get("project")

        if not project_id:
            return None

        if isinstance(project_id, Project):
            project_id = project_id.pk

        return self.fields["project"].queryset.filter(
            pk=project_id,
        ).first()
