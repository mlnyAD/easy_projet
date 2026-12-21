

from __future__ import annotations

from apps.core.models import ClientEnvironmentMembership


class PresentationModeService:
    """
    Détermine l'interface à présenter à l'utilisateur.

    L'éventuel choix de session prévaut sur l'application
    privilégiée de l'utilisateur (Mon compte).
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
        """
        « Application privilégiée » de l'utilisateur (Mon compte) ;
        automatique tant qu'il n'en a pas choisi.
        """

        user = request.user

        if not user.is_authenticated:
            return (
                ClientEnvironmentMembership
                .PresentationMode.AUTO
            )

        return (
            user.preferred_application
            or ClientEnvironmentMembership
            .PresentationMode.AUTO
        )

    @classmethod
    def needs_choice(
        cls,
        *,
        request,
    ) -> bool:
        """
        Vrai lorsque l'utilisateur n'a encore jamais choisi son
        application et n'a pas fait de choix pour cette session.
        """

        user = request.user

        return bool(
            user.is_authenticated
            and not user.preferred_application
            and request.session.get(cls.SESSION_KEY)
            not in cls.get_available_modes()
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