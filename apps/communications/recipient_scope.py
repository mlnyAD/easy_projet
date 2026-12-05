from __future__ import annotations

from django.core.exceptions import ValidationError

from apps.core.models import ClientEnvironment
from apps.projects.models import ProjectMembership
from apps.projects.services.access import ProjectAccessService
from apps.users.models import User


class CommunicationRecipientScope:
    """Périmètre des destinataires commun aux interfaces de messagerie.

    Ce service ne modifie pas les messages existants. L'appelant doit
    valider les destinataires à chaque envoi, indépendamment de l'IHM.
    """

    @staticmethod
    def projects(*, user):
        return ProjectAccessService.get_accessible_projects(user).filter(
            memberships__user=user, memberships__is_active=True,
        ).distinct().order_by("reference", "name")

    @staticmethod
    def environments(*, user):
        environments = ClientEnvironment.objects.filter(is_active=True)
        if not user.is_active:
            return environments.none()
        if not user.is_system_admin:
            environments = environments.filter(
                user_memberships__user=user,
                user_memberships__is_active=True,
            )
        return environments.select_related("company").distinct().order_by("company__name", "pk")

    @classmethod
    def resolve_environment(cls, *, user, environment_id=None):
        environments = cls.environments(user=user)
        if environment_id:
            try:
                environment = environments.filter(pk=environment_id).first()
            except (ValidationError, ValueError, TypeError):
                environment = None
            if environment is None:
                raise ValidationError("Cet environnement client n'est pas accessible.")
            return environment
        choices = list(environments[:2])
        if len(choices) > 1:
            raise ValidationError("Choisissez un environnement client.")
        return choices[0] if choices else None

    @classmethod
    def recipients(cls, *, user, project=None, environment_id=None):
        if not user.is_active:
            return User.objects.none()
        if project is not None:
            if not cls.projects(user=user).filter(pk=project.pk).exists():
                raise ValidationError("Ce projet n'est pas accessible.")
            ids = ProjectMembership.objects.filter(
                project=project, is_active=True, user__is_active=True,
            ).values_list("user_id", flat=True)
            users = User.objects.filter(pk__in=ids)
        else:
            environment = cls.resolve_environment(user=user, environment_id=environment_id)
            if environment is None:
                return User.objects.none()
            users = User.objects.filter(
                client_environment_memberships__client_environment=environment,
                client_environment_memberships__is_active=True,
            )
        return users.filter(is_active=True).exclude(pk=user.pk).distinct().order_by(
            "last_name", "first_name", "email", "pk",
        )

    @classmethod
    def validate_recipients(cls, *, user, recipients, project=None, environment_id=None):
        recipients = list(recipients)
        requested = {recipient.pk for recipient in recipients}
        allowed = set(cls.recipients(user=user, project=project, environment_id=environment_id)
                      .filter(pk__in=requested).values_list("pk", flat=True))
        if requested != allowed:
            raise ValidationError("Un ou plusieurs destinataires ne sont pas autorisés dans ce contexte.")
