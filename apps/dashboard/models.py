from __future__ import annotations

from uuid import uuid4

from django.conf import settings
from django.db import models

from common.models.base import TimeStampedModel


class UserDashboardPreference(TimeStampedModel):
    """
    Éléments de la bibliothèque choisis par un utilisateur pour son
    écran d'accueil, dans l'ordre d'affichage.

    L'absence de ligne signifie « accueil par défaut ». Seuls les codes
    sont conservés : les données affichées sont toujours recalculées
    pour l'utilisateur connecté (voir ``registry``).
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False,
        verbose_name="Identifiant",
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="dashboard_preference",
        verbose_name="Utilisateur",
    )

    widget_codes = models.JSONField(
        default=list,
        verbose_name="Éléments choisis",
    )

    class Meta:
        db_table = "user_dashboard_preference"
        verbose_name = "Préférence d'accueil"
        verbose_name_plural = "Préférences d'accueil"

    def __str__(self) -> str:
        return f"Accueil de {self.user}"
