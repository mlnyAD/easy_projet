

from __future__ import annotations

from django.db.models import Q, QuerySet

from apps.core.models import ClientEnvironment
from apps.integrations.models import ExternalIntegration
from apps.users.models import User


class IntegrationAccessService:
    """
    Centralise les règles d'accès aux intégrations externes.

    Règles :
    - administrateur système :
      accès à toutes les intégrations ;
      accès à tous les environnements clients actifs ;
      création et modification autorisées ;

    - administrateur client :
      accès aux intégrations des environnements clients
      qu'il administre ;
      seuls ces environnements sont assignables ;
      création et modification autorisées dans ce périmètre ;

    - autres utilisateurs :
      aucun accès aux intégrations.
    """

    @classmethod
    def get_accessible_integrations(
        cls,
        user: User,
    ) -> QuerySet[ExternalIntegration]:
        """
        Retourne les intégrations visibles par l'utilisateur.
        """

        if not user.is_active:
            return ExternalIntegration.objects.none()

        if user.is_system_admin:
            return cls._base_queryset()

        environment_ids = (
            cls._get_administered_environment_ids(user)
        )

        return (
            cls._base_queryset()
            .filter(
                client_environment_id__in=environment_ids,
            )
            .distinct()
        )

    @classmethod
    def get_assignable_environments(
        cls,
        user: User,
    ) -> QuerySet[ClientEnvironment]:
        """
        Retourne les environnements clients qu'un utilisateur
        peut sélectionner lors de la création ou de la
        modification d'une intégration.
        """

        if not user.is_active:
            return ClientEnvironment.objects.none()

        queryset = (
            ClientEnvironment.objects
            .filter(is_active=True)
            .select_related("company")
            .order_by("company__name")
        )

        if user.is_system_admin:
            return queryset

        environment_ids = (
            cls._get_administered_environment_ids(user)
        )

        return queryset.filter(
            pk__in=environment_ids,
        )

    @classmethod
    def can_view_integration(
        cls,
        user: User,
        integration: ExternalIntegration,
    ) -> bool:
        """
        Indique si l'utilisateur peut consulter
        une intégration.
        """

        return (
            cls.get_accessible_integrations(user)
            .filter(pk=integration.pk)
            .exists()
        )

    @classmethod
    def can_create_integration(
        cls,
        user: User,
    ) -> bool:
        """
        Indique si l'utilisateur peut créer
        une intégration.
        """

        if not user.is_active:
            return False

        if user.is_system_admin:
            return True

        return (
            cls._get_administered_environment_ids(user)
            .exists()
        )

    @classmethod
    def can_view_integrations(
        cls,
        user: User,
    ) -> bool:
        """
        Accès à la liste des intégrations : administrateur système
        ou administrateur d'au moins un environnement client.
        """

        if not user.is_active:
            return False

        return (
            user.is_system_admin
            or cls._get_administered_environment_ids(user).exists()
        )

    @classmethod
    def get_visible_integrations(
        cls,
        user: User,
    ) -> QuerySet[ExternalIntegration]:
        """
        Intégrations affichées dans la liste : toutes pour
        l'administrateur système ; sinon les intégrations globales
        (en lecture seule) et celles des environnements administrés.
        """

        if not cls.can_view_integrations(user):
            return ExternalIntegration.objects.none()

        if user.is_system_admin:
            return cls._base_queryset()

        return (
            cls._base_queryset()
            .filter(
                Q(client_environment__isnull=True)
                | Q(
                    client_environment_id__in=(
                        cls._get_administered_environment_ids(user)
                    )
                )
            )
        )

    @classmethod
    def can_manage_global_integrations(
        cls,
        user: User,
    ) -> bool:
        """
        Les intégrations globales sont gérées par AXCIO-DATA :
        seuls les administrateurs système y ont accès.
        """

        return bool(user.is_active and user.is_system_admin)

    @classmethod
    def get_global_integrations(
        cls,
        user: User,
    ) -> QuerySet[ExternalIntegration]:
        """
        Intégrations globales (sans environnement client).
        """

        if not cls.can_manage_global_integrations(user):
            return ExternalIntegration.objects.none()

        return cls._base_queryset().filter(
            client_environment__isnull=True,
        )

    @classmethod
    def can_manage_client_integrations(
        cls,
        user: User,
        client_environment: ClientEnvironment,
    ) -> bool:
        """
        Indique si l'utilisateur peut gérer les intégrations
        personnalisées d'un environnement client.
        """

        return (
            cls.get_assignable_environments(user)
            .filter(pk=client_environment.pk)
            .exists()
        )

    @classmethod
    def get_client_integrations(
        cls,
        user: User,
        client_environment: ClientEnvironment,
    ) -> QuerySet[ExternalIntegration]:
        """
        Intégrations personnalisées d'un environnement client.
        """

        if not cls.can_manage_client_integrations(
            user,
            client_environment,
        ):
            return ExternalIntegration.objects.none()

        return cls._base_queryset().filter(
            client_environment=client_environment,
        )

    @classmethod
    def can_update_integration(
        cls,
        user: User,
        integration: ExternalIntegration,
    ) -> bool:
        """
        Indique si l'utilisateur peut modifier
        une intégration.
        """

        if not user.is_active:
            return False

        if integration.is_global:
            return cls.can_manage_global_integrations(user)

        if user.is_system_admin:
            return True

        return cls.can_view_integration(
            user,
            integration,
        )

    @classmethod
    def _base_queryset(
        cls,
    ) -> QuerySet[ExternalIntegration]:
        """
        QuerySet commun des intégrations externes.
        """

        return (
            ExternalIntegration.objects
            .select_related(
                "client_environment",
                "client_environment__company",
                "service_type",
                "provider",
                "connection_status",
            )
            .order_by(
                "client_environment__company__name",
                "service_type__sort_order",
                "priority",
                "name",
            )
        )

    @classmethod
    def _get_administered_environment_ids(
        cls,
        user: User,
    ) -> QuerySet:
        """
        Retourne les environnements clients actifs
        administrés par l'utilisateur.
        """

        return (
            user.client_environment_memberships
            .filter(
                is_active=True,
                is_client_admin=True,
                client_environment__is_active=True,
            )
            .values_list(
                "client_environment_id",
                flat=True,
            )
        )