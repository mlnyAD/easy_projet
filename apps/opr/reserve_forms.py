

from __future__ import annotations

from django import forms
from django.db.models import Q
from django.forms import BaseInlineFormSet, inlineformset_factory

from apps.catalogs.models import CatalogValue
from apps.companies.models import Company
from apps.documents.models import Document
from apps.projects.models import ProjectCompany, ProjectMembership
from apps.projects.services.authorization import (
    ProjectAuthorizationService,
)
from apps.users.models import User
from common.constants.opr import (
    OPR_RESERVE_COMMENT_LENGTH,
    OPR_RESERVE_DESCRIPTION_LENGTH,
    OPR_RESERVE_LOCATION_LENGTH,
    OPR_RESERVE_REFERENCE_LENGTH,
    OPR_RESERVE_TITLE_LENGTH,
)
from common.forms.fields import CatalogModelChoiceField

from .models import Opr, OprReserve, OprReserveComment, OprReserveCompany


OPR_RESERVE_DATE_FORMAT = "%Y-%m-%d"


class OprReserveForm(forms.ModelForm):
    """Formulaire de création et de modification d'une réserve."""

    status = CatalogModelChoiceField(
        queryset=CatalogValue.objects.none(),
        catalog_code=OprReserve.STATUS_CATALOG_CODE,
        required=True,
        label="Statut",
    )

    class Meta:
        model = OprReserve
        fields = (
            "opr",
            "reference",
            "title",
            "status",
            "responsible",
            "description",
            "location_1",
            "location_2",
            "planned_resolution_date",
            "plan_document",
            "is_active",
        )
        labels = {
            "is_active": "Réserve active",
        }
        widgets = {
            "reference": forms.TextInput(
                attrs={
                    "maxlength": OPR_RESERVE_REFERENCE_LENGTH,
                    "autocomplete": "off",
                    "placeholder": "Générée automatiquement si vide",
                    "data-uppercase": True,
                    "data-trim": True,
                }
            ),
            "title": forms.TextInput(
                attrs={
                    "maxlength": OPR_RESERVE_TITLE_LENGTH,
                    "autocomplete": "off",
                    "placeholder": "Intitulé court de la réserve",
                    "data-trim": True,
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "maxlength": OPR_RESERVE_DESCRIPTION_LENGTH,
                    "rows": 5,
                    "placeholder": "Décrivez précisément la remarque constatée.",
                    "data-trim": True,
                }
            ),
            "location_1": forms.TextInput(
                attrs={
                    "maxlength": OPR_RESERVE_LOCATION_LENGTH,
                    "autocomplete": "off",
                    "placeholder": "Bâtiment, niveau, zone…",
                    "data-trim": True,
                }
            ),
            "location_2": forms.TextInput(
                attrs={
                    "maxlength": OPR_RESERVE_LOCATION_LENGTH,
                    "autocomplete": "off",
                    "placeholder": "Local, façade, repère…",
                    "data-trim": True,
                }
            ),
            "planned_resolution_date": forms.DateInput(
                format=OPR_RESERVE_DATE_FORMAT,
                attrs={"type": "date"},
            ),
        }

    def __init__(self, *args, user=None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["reference"].required = False
        self._configure_status_field()

        if user is None:
            self.fields["opr"].queryset = Opr.objects.none()
        else:
            workable_projects = (
                ProjectAuthorizationService.get_workable_projects(user)
            )
            opr_filter = Q(project__in=workable_projects)

            if self.instance.pk:
                opr_filter |= Q(pk=self.instance.opr_id)

            self.fields["opr"].queryset = (
                Opr.objects.filter(opr_filter)
                .select_related("project", "responsible")
                .order_by("project__reference", "-held_at", "reference")
            )

        selected_opr = self._get_selected_opr()
        if selected_opr is None:
            self.fields["responsible"].queryset = User.objects.none()
            self.fields["plan_document"].queryset = Document.objects.none()
            return

        member_ids = ProjectMembership.objects.filter(
            project=selected_opr.project,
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
                project=selected_opr.project,
                trashed_at__isnull=True,
            ).order_by("title")
        )

    def _get_selected_opr(self):
        opr_id = None
        if self.is_bound:
            opr_id = self.data.get(self.add_prefix("opr"))
        elif self.instance.opr_id:
            opr_id = self.instance.opr_id
        else:
            opr_id = self.initial.get("opr")

        if not opr_id:
            return None
        if isinstance(opr_id, Opr):
            opr_id = opr_id.pk

        return self.fields["opr"].queryset.filter(pk=opr_id).first()

    def _configure_status_field(self) -> None:
        field = self.fields["status"]
        field.queryset = (
            CatalogValue.objects.filter(
                catalog_type__code=OprReserve.STATUS_CATALOG_CODE,
                catalog_type__is_active=True,
                is_active=True,
            )
            .select_related("catalog_type")
            .order_by("level", "sort_order", "label")
        )

        if not self.is_bound and self.instance._state.adding:
            default_status = field.queryset.filter(is_default=True).first()
            if default_status is not None:
                self.initial["status"] = default_status.pk


class OprReserveCompanyForm(forms.ModelForm):
    class Meta:
        model = OprReserveCompany
        fields = ("company", "is_external")
        labels = {"is_external": "Société extérieure au projet"}

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["company"].queryset = Company.objects.filter(
            is_active=True,
        ).order_by("name")


class BaseOprReserveCompanyFormSet(BaseInlineFormSet):
    def __init__(self, *args, project=None, **kwargs) -> None:
        self.project = project
        super().__init__(*args, **kwargs)

    def clean(self) -> None:
        super().clean()
        if any(self.errors):
            return

        company_ids = set()
        for form in self.forms:
            if not form.cleaned_data or form.cleaned_data.get("DELETE"):
                continue
            company = form.cleaned_data.get("company")
            if company is None:
                continue
            if company.pk in company_ids:
                raise forms.ValidationError(
                    "Une société ne peut être ajoutée qu'une seule fois."
                )
            company_ids.add(company.pk)

            if self.project is None or form.cleaned_data.get("is_external"):
                continue

            if (
                self.project.company_id != company.pk
                and not ProjectCompany.objects.filter(
                    project=self.project,
                    company=company,
                ).exists()
            ):
                form.add_error(
                    "company",
                    "La société doit participer au projet ou être "
                    "déclarée extérieure.",
                )


OprReserveCompanyFormSet = inlineformset_factory(
    OprReserve,
    OprReserveCompany,
    form=OprReserveCompanyForm,
    formset=BaseOprReserveCompanyFormSet,
    extra=0,
    can_delete=True,
)


class OprReserveCommentForm(forms.ModelForm):
    class Meta:
        model = OprReserveComment
        fields = ("body",)
        labels = {"body": "Commentaire"}
        widgets = {
            "body": forms.Textarea(
                attrs={
                    "maxlength": OPR_RESERVE_COMMENT_LENGTH,
                    "rows": 4,
                    "placeholder": "Ajoutez une information de suivi.",
                    "data-trim": True,
                }
            ),
        }

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if not body:
            raise forms.ValidationError("Le commentaire ne peut pas être vide.")
        return body
