"""
Libération automatique des verrous d'édition documentaire.

- à la déconnexion : les verrous de l'utilisateur sont libérés ;
- à la connexion : les verrous expirés (abandonnés) sont purgés.

Les verrous abandonnés sans déconnexion (navigateur fermé, session
perdue, application redémarrée) expirent d'eux-mêmes après la
temporisation DOCUMENT_EDIT_LOCK_TIMEOUT_SECONDS, puis sont purgés à la
prochaine prise de verrou ou connexion.
"""

import logging

from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
)
from django.dispatch import receiver

from apps.documents.services.edit_lock_service import (
    DocumentEditLockService,
)

logger = logging.getLogger(__name__)


@receiver(user_logged_out)
def release_locks_on_logout(sender, request, user, **kwargs):
    if user is None or not getattr(user, "pk", None):
        return

    try:
        DocumentEditLockService.release_all_for_user(user=user)
    except Exception:  # la déconnexion ne doit jamais échouer
        logger.exception("Libération des verrous à la déconnexion")


@receiver(user_logged_in)
def purge_expired_locks_on_login(sender, request, user, **kwargs):
    try:
        DocumentEditLockService.purge_expired_automatically()
    except Exception:
        logger.exception("Purge des verrous expirés à la connexion")
