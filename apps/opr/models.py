



from __future__ import annotations

import re
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import models, transaction

from apps.catalogs.models import CatalogValue
from apps.companies.models import Company
from apps.documents.models import Document, DocumentVersion
from apps.projects.models import Project, ProjectCompany, ProjectMembership
from apps.users.models import User
from common.constants.opr import (
    OPR_LOCATION_LENGTH,
    OPR_REFERENCE_LENGTH,
    OPR_REFERENCE_PREFIX,
    OPR_REFERENCE_SEQUENCE_DIGITS,
    OPR_RESERVE_COMMENT_LENGTH,
    OPR_RESERVE_DESCRIPTION_LENGTH,
    OPR_RESERVE_LOCATION_LENGTH,
    OPR_RESERVE_REFERENCE_LENGTH,
    OPR_RESERVE_REFERENCE_PREFIX,
    OPR_RESERVE_REFERENCE_SEQUENCE_DIGITS,
    OPR_RESERVE_TITLE_LENGTH,
)
from common.models import TimeStampedModel
from common.services.code_generator import normalize_code_part


class Opr(TimeStampedModel):
    """Campagne d'opérations préalables à la réception d'un projet."""

    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False,
        verbose_name="Identifiant",
    )

    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="oprs",
        verbose_name="Projet",
    )

    reference = models.CharField(
        max_length=OPR_REFERENCE_LENGTH,
        blank=True,
        verbose_name="Référence",
    )

    held_at = models.DateTimeField(
        verbose_name="Date et heure de l'OPR",
    )

    location = models.CharField(
        max_length=OPR_LOCATION_LENGTH,
        blank=True,
        verbose_name="Lieu",
    )

    responsible = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="responsible_oprs",
        verbose_name="Responsable de l'OPR",
    )

    plan_document = models.ForeignKey(
        Document,
        on_delete=models.SET_NULL,
        related_name="oprs_as_reference_plan",
        null=True,
        blank=True,
        verbose_name="Plan de référence",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="OPR active",
    )

    def clean(self) -> None:
        super().clean()

        errors = {}

        if (
            self.responsible_id
            and not ProjectMembership.objects.filter(
                project_id=self.project_id,
                user_id=self.responsible_id,
                is_active=True,
                user__is_active=True,
            ).exists()
        ):
            errors["responsible"] = (
                "Le responsable doit être un utilisateur actif "
                "rattaché au projet."
            )

        if (
            self.plan_document_id
            and (
                self.plan_document.project_id != self.project_id
                or self.plan_document.trashed_at is not None
            )
        ):
            errors["plan_document"] = (
                "Le plan de référence doit être un document actif "
                "du projet."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs) -> None:
        self.location = self.location.strip()

        if self.reference:
            self.reference = normalize_code_part(self.reference)
            super().save(*args, **kwargs)
            return

        if self.project_id is None:
            raise ValueError(
                "Le projet doit être renseigné avant la génération "
                "de la référence de l'OPR."
            )

        with transaction.atomic():
            Project.objects.select_for_update().get(pk=self.project_id)
            self.reference = self._generate_reference()
            super().save(*args, **kwargs)

    def _generate_reference(self) -> str:
        return _generate_scoped_reference(
            model=Opr,
            scope_field_name="project_id",
            scope_value=self.project_id,
            prefix=OPR_REFERENCE_PREFIX,
            max_length=OPR_REFERENCE_LENGTH,
            digits=OPR_REFERENCE_SEQUENCE_DIGITS,
        )

    class Meta:
        db_table = "opr"
        ordering = ["project", "-held_at", "reference"]
        verbose_name = "OPR"
        verbose_name_plural = "OPR"
        constraints = [
            models.UniqueConstraint(
                fields=["project", "reference"],
                name="uq_opr_reference_by_project",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} — {self.project}"


class OprReserve(TimeStampedModel):
    """Réserve relevée dans le cadre d'une OPR."""

    STATUS_CATALOG_CODE = "OPR_RESERVE_STATUS"
    VALIDATED_STATUS_CODE = "VALIDATED"

    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False,
        verbose_name="Identifiant",
    )

    opr = models.ForeignKey(
        Opr,
        on_delete=models.CASCADE,
        related_name="reserves",
        verbose_name="OPR",
    )

    reference = models.CharField(
        max_length=OPR_RESERVE_REFERENCE_LENGTH,
        blank=True,
        verbose_name="Référence",
    )

    title = models.CharField(
        max_length=OPR_RESERVE_TITLE_LENGTH,
        verbose_name="Titre",
    )

    author = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="authored_opr_reserves",
        verbose_name="Rédacteur",
    )

    status = models.ForeignKey(
        CatalogValue,
        on_delete=models.PROTECT,
        related_name="opr_reserve_statuses",
        verbose_name="Statut",
    )

    responsible = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="responsible_opr_reserves",
        null=True,
        blank=True,
        verbose_name="Responsable",
    )

    description = models.TextField(
        max_length=OPR_RESERVE_DESCRIPTION_LENGTH,
        blank=True,
        verbose_name="Description",
    )

    location_1 = models.CharField(
        max_length=OPR_RESERVE_LOCATION_LENGTH,
        blank=True,
        verbose_name="Localisation 1",
    )

    location_2 = models.CharField(
        max_length=OPR_RESERVE_LOCATION_LENGTH,
        blank=True,
        verbose_name="Localisation 2",
    )

    planned_resolution_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="Date prévisionnelle de résolution",
    )

    plan_document = models.ForeignKey(
        Document,
        on_delete=models.SET_NULL,
        related_name="opr_reserves_as_reference_plan",
        null=True,
        blank=True,
        verbose_name="Plan de référence",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="Réserve active",
    )

    @property
    def project(self) -> Project:
        return self.opr.project

    def clean(self) -> None:
        super().clean()

        errors = {}
        project_id = self.opr.project_id if self.opr_id else None

        if (
            self.status_id
            and self.status.catalog_type.code != self.STATUS_CATALOG_CODE
        ):
            errors["status"] = (
                "Le statut doit appartenir au catalogue "
                "OPR_RESERVE_STATUS."
            )

        # Le rédacteur est l'utilisateur connecté. Il peut être un
        # administrateur système, un administrateur client, un chef de projet
        # ou un membre STANDARD : son droit opérationnel est donc la règle de
        # validation, et non la seule appartenance ProjectMembership.
        if self.author_id:
            from apps.projects.services.authorization import (
                ProjectAuthorizationService,
            )

            if not ProjectAuthorizationService.can_work_on_project(
                user=self.author,
                project=self.opr.project,
            ):
                errors["author"] = (
                    "Le rédacteur doit être actif et autorisé à travailler "
                    "sur le projet."
                )

        # Le responsable est choisi parmi les intervenants actifs du projet.
        if self.responsible_id and not ProjectMembership.objects.filter(
            project_id=project_id,
            user_id=self.responsible_id,
            is_active=True,
            user__is_active=True,
        ).exists():
            errors["responsible"] = (
                "Le responsable doit être actif et rattaché au projet."
            )

        if (
            self.plan_document_id
            and (
                self.plan_document.project_id != project_id
                or self.plan_document.trashed_at is not None
            )
        ):
            errors["plan_document"] = (
                "Le plan de référence doit être un document actif "
                "du projet de l'OPR."
            )

        if self.pk and self.status_id:
            previous_status_code = (
                OprReserve.objects.filter(pk=self.pk)
                .values_list("status__code", flat=True)
                .first()
            )
            if (
                previous_status_code == self.VALIDATED_STATUS_CODE
                and self.status.code != self.VALIDATED_STATUS_CODE
            ):
                errors["status"] = (
                    "Une réserve validée ne peut pas être rouverte. "
                    "Créez une nouvelle réserve si nécessaire."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs) -> None:
        self.title = self.title.strip()
        self.description = self.description.strip()
        self.location_1 = self.location_1.strip()
        self.location_2 = self.location_2.strip()

        if self.reference:
            self.reference = normalize_code_part(self.reference)
            super().save(*args, **kwargs)
            return

        if self.opr_id is None:
            raise ValueError(
                "L'OPR doit être renseignée avant la génération "
                "de la référence de la réserve."
            )

        with transaction.atomic():
            Opr.objects.select_for_update().get(pk=self.opr_id)
            self.reference = self._generate_reference()
            super().save(*args, **kwargs)

    def _generate_reference(self) -> str:
        return _generate_scoped_reference(
            model=OprReserve,
            scope_field_name="opr_id",
            scope_value=self.opr_id,
            prefix=OPR_RESERVE_REFERENCE_PREFIX,
            max_length=OPR_RESERVE_REFERENCE_LENGTH,
            digits=OPR_RESERVE_REFERENCE_SEQUENCE_DIGITS,
        )

    class Meta:
        db_table = "opr_reserve"
        ordering = ["opr", "reference"]
        verbose_name = "Réserve OPR"
        verbose_name_plural = "Réserves OPR"
        constraints = [
            models.UniqueConstraint(
                fields=["opr", "reference"],
                name="uq_opr_reserve_reference_by_opr",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} — {self.title}"


class OprReservePhoto(TimeStampedModel):
    """Version photographique associée à une réserve sans copier la GED."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    reserve = models.ForeignKey(OprReserve, on_delete=models.CASCADE, related_name="photos")
    version = models.ForeignKey(DocumentVersion, on_delete=models.PROTECT, related_name="opr_reserve_photos")
    added_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="added_opr_reserve_photos")
    annotations = models.JSONField(default=dict, blank=True)
    annotation_revision = models.PositiveIntegerField(default=0)
    annotated_document = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="opr_annotated_photos",
    )

    def clean(self):
        super().clean()
        if self.reserve_id and self.version_id:
            document = self.version.document
            if document.project_id != self.reserve.opr.project_id or document.trashed_at is not None:
                raise ValidationError({"version": "La photo doit appartenir au projet et ne pas être à la corbeille."})
            if self.version.technical_type != DocumentVersion.TechnicalType.IMAGE:
                raise ValidationError({"version": "Le document doit être une image."})

    class Meta:
        db_table = "opr_reserve_photo"
        ordering = ["created_at", "pk"]
        constraints = [models.UniqueConstraint(fields=["reserve", "version"], name="uq_opr_reserve_photo_version")]


class OprReserveCompany(TimeStampedModel):
    """Société affectée au traitement d'une réserve."""

    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False,
        verbose_name="Identifiant",
    )

    reserve = models.ForeignKey(
        OprReserve,
        on_delete=models.CASCADE,
        related_name="companies_in_charge",
        verbose_name="Réserve",
    )

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="opr_reserve_assignments",
        verbose_name="Société en charge",
    )

    is_external = models.BooleanField(
        default=False,
        verbose_name="Société extérieure au projet",
    )

    def clean(self) -> None:
        super().clean()

        if not self.reserve_id or not self.company_id or self.is_external:
            return

        project = self.reserve.opr.project
        is_project_company = (
            project.company_id == self.company_id
            or ProjectCompany.objects.filter(
                project=project,
                company_id=self.company_id,
            ).exists()
        )

        if not is_project_company:
            raise ValidationError(
                {
                    "company": (
                        "La société doit participer au projet ou être "
                        "explicitement déclarée extérieure."
                    ),
                }
            )

    class Meta:
        db_table = "opr_reserve_company"
        ordering = ["reserve", "company__name"]
        verbose_name = "Société en charge d'une réserve OPR"
        verbose_name_plural = "Sociétés en charge des réserves OPR"
        constraints = [
            models.UniqueConstraint(
                fields=["reserve", "company"],
                name="uq_opr_reserve_company",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reserve} — {self.company}"


class OprReserveComment(TimeStampedModel):
    """Commentaire horodaté de suivi d'une réserve."""

    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False,
        verbose_name="Identifiant",
    )

    reserve = models.ForeignKey(
        OprReserve,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="Réserve",
    )

    author = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="opr_reserve_comments",
        verbose_name="Rédacteur",
    )

    body = models.TextField(
        max_length=OPR_RESERVE_COMMENT_LENGTH,
        verbose_name="Commentaire",
    )

    def clean(self) -> None:
        super().clean()

        if not self.reserve_id or not self.author_id:
            return

        from apps.projects.services.authorization import (
            ProjectAuthorizationService,
        )

        if not ProjectAuthorizationService.can_work_on_project(
            user=self.author,
            project=self.reserve.opr.project,
        ):
            raise ValidationError(
                {
                    "author": (
                        "Le rédacteur doit être actif et autorisé à "
                        "travailler sur le projet."
                    ),
                }
            )

    def save(self, *args, **kwargs) -> None:
        self.body = self.body.strip()
        super().save(*args, **kwargs)

    class Meta:
        db_table = "opr_reserve_comment"
        ordering = ["reserve", "created_at", "pk"]
        verbose_name = "Commentaire de réserve OPR"
        verbose_name_plural = "Commentaires de réserves OPR"

    def __str__(self) -> str:
        return f"Commentaire de {self.author} sur {self.reserve}"


def _generate_scoped_reference(
    *,
    model,
    scope_field_name: str,
    scope_value,
    prefix: str,
    max_length: int,
    digits: int,
) -> str:
    """Génère une référence séquentielle dans le périmètre indiqué."""

    normalized_prefix = normalize_code_part(prefix)
    expression = re.compile(rf"^{re.escape(normalized_prefix)}_(\d+)$")

    existing_references = (
        model.objects.filter(
            **{
                scope_field_name: scope_value,
                "reference__startswith": f"{normalized_prefix}_",
            }
        )
        .values_list("reference", flat=True)
    )

    highest_number = 0
    for reference in existing_references:
        match = expression.match(reference)
        if match is not None:
            highest_number = max(highest_number, int(match.group(1)))

    reference = f"{normalized_prefix}_{highest_number + 1:0{digits}d}"

    if len(reference) > max_length:
        raise ValueError(
            "La référence générée dépasse la longueur maximale "
            f"de {max_length} caractères."
        )

    return reference
