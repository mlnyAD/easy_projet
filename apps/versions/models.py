from __future__ import annotations

from uuid import uuid4

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class CommercialVersion(TimeStampedModel):
    """
    Version commerciale d'Easy Projet (numéro communiqué aux clients).

    Elle est saisie par un administrateur système. Elle est distincte de
    la version logicielle (construction du code), qui est calculée.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False,
        verbose_name="Identifiant",
    )

    version = models.CharField(
        max_length=30,
        unique=True,
        verbose_name="Version",
    )

    released_on = models.DateField(
        verbose_name="Date",
    )

    changes = models.TextField(
        verbose_name="Fonctionnalités modifiées",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Saisie par",
    )

    class Meta:
        ordering = ("-released_on", "-created_at")
        verbose_name = "version commerciale"
        verbose_name_plural = "versions commerciales"

    def __str__(self) -> str:
        return self.version
