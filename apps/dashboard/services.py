from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.dashboard.models import UserDashboardPreference
from apps.dashboard.registry import (
    DEFAULT_CODES,
    WIDGETS,
    WIDGETS_BY_CODE,
    DashboardWidget,
)


@dataclass(frozen=True)
class DashboardEntry:
    widget: DashboardWidget
    data: Any
    selected: bool


class DashboardService:
    """Compose l'accueil d'un utilisateur à partir de la bibliothèque."""

    @staticmethod
    def get_selected_codes(user) -> list[str]:
        preference = UserDashboardPreference.objects.filter(
            user=user,
        ).first()

        if preference is None:
            return list(DEFAULT_CODES)

        codes = preference.widget_codes

        if not isinstance(codes, list):
            return list(DEFAULT_CODES)

        return [code for code in codes if code in WIDGETS_BY_CODE]

    @classmethod
    def build(cls, *, user) -> tuple[list[DashboardEntry], list[DashboardEntry]]:
        """
        Retourne (éléments affichés, bibliothèque proposée).

        La bibliothèque ne contient que les éléments pour lesquels
        l'utilisateur a des données ; la liste affichée respecte l'ordre
        choisi. Les éléments sélectionnés passent en tête de la
        bibliothèque, dans leur ordre.
        """

        computed = {
            widget.code: widget.build(user)
            for widget in WIDGETS
        }

        selected_codes = [
            code
            for code in cls.get_selected_codes(user)
            if computed.get(code) is not None
        ]

        displayed = [
            DashboardEntry(
                WIDGETS_BY_CODE[code], computed[code], True
            )
            for code in selected_codes
        ]

        library = list(displayed)

        for widget in WIDGETS:
            if (
                widget.code not in selected_codes
                and computed[widget.code] is not None
            ):
                library.append(
                    DashboardEntry(widget, computed[widget.code], False)
                )

        return displayed, library

    @classmethod
    def save_selection(cls, *, user, codes: list[str]) -> list[str]:
        """
        Enregistre le choix. Les codes inconnus ou hors périmètre de
        l'utilisateur sont ignorés ; les doublons aussi.
        """

        _displayed, library = cls.build(user=user)
        allowed = {entry.widget.code for entry in library}

        clean: list[str] = []

        for code in codes:
            if code in allowed and code not in clean:
                clean.append(code)

        UserDashboardPreference.objects.update_or_create(
            user=user,
            defaults={"widget_codes": clean},
        )

        return clean

    @staticmethod
    def reset(*, user) -> None:
        UserDashboardPreference.objects.filter(user=user).delete()
