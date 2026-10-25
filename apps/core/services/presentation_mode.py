

from __future__ import annotations

from apps.core.models import ClientEnvironmentMembership


class PresentationModeService:
    """
    Détermine l'interface à présenter à l'utilisateur.

    L'éventuel choix de session prévaut sur la préférence stockée
    dans le rattachement à l'environnement client.
    """

    SESSION_KEY = "presentation_mode_override"

    @classmethod
    def get_effective_mode(
        cls,
        *,
        request,
    ) -> str:
        session_mode = request.session.get(
            cls.SESSION_KEY,
        )

        if session_mode in cls.get_available_modes():
            return session_mode

        return cls.get_preferred_mode(
            request=request,
        )

    @classmethod
    def get_preferred_mode(
        cls,
        *,
        request,
    ) -> str:
        user = request.user
        active_company = getattr(
            request,
            "active_company",
            None,
        )

        if (
            not user.is_authenticated
            or active_company is None
        ):
            return (
                ClientEnvironmentMembership
                .PresentationMode.AUTO
            )

        preferred_mode = (
            ClientEnvironmentMembership.objects
            .filter(
                user=user,
                is_active=True,
                client_environment__is_active=True,
                client_environment__company=active_company,
            )
            .values_list(
                "preferred_presentation_mode",
                flat=True,
            )
            .first()
        )

        return (
            preferred_mode
            or ClientEnvironmentMembership
            .PresentationMode.AUTO
        )

    @staticmethod
    def get_available_modes() -> tuple[str, ...]:
        return tuple(
            mode
            for mode, _label in (
                ClientEnvironmentMembership
                .PresentationMode.choices
            )
        )