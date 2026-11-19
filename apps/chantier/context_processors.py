

from __future__ import annotations

from apps.chantier.services.messages import (
    ChantierMessageService,
)


def chantier_message_context(request):
    """
    Fournit le nombre global de messages non lus dans Chantier.

    Le calcul est limité aux pages Chantier afin de ne pas modifier
    le comportement de l'application Bureau.
    """

    user = getattr(
        request,
        "user",
        None,
    )

    if (
        user is None
        or not user.is_authenticated
        or not request.path.startswith("/chantier/")
    ):
        return {}

    return {
        "unread_message_count": (
            ChantierMessageService.get_unread_count(
                user=user,
            )
        ),
    }