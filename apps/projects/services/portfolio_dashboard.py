from django.db.models import Count, Q

from apps.core.models import ClientEnvironmentMembership
from apps.projects.models import ProjectMembership
from apps.projects.services.access import ProjectAccessService


class PortfolioDashboardService:
    """Périmètre opérationnel : administrateur client, chef, puis membre."""

    STATUS_CODES = ("IN_PROGRESS", "IN_VALIDATION")

    @classmethod
    def projects(cls, *, user):
        accessible = ProjectAccessService.get_accessible_projects(user).filter(
            status__catalog_type__code="PROJECT_STATUS", status__code__in=cls.STATUS_CODES,
        )
        if not user.is_authenticated or not user.is_active:
            return None, accessible.none()
        admins = ClientEnvironmentMembership.objects.filter(user=user, is_active=True, is_client_admin=True)
        memberships = ProjectMembership.objects.filter(user=user, is_active=True, project__is_active=True)
        managers = memberships.filter(role__catalog_type__code="USER_PROJECT_ROLE", role__code="PROJECT_MANAGER")
        if admins.exists():
            return "client_admin", accessible.filter(client_environment_id__in=admins.values("client_environment_id"))
        if managers.exists():
            return "project_manager", accessible.filter(pk__in=managers.values("project_id"))
        if memberships.exists():
            return "member", accessible.filter(pk__in=memberships.values("project_id"))
        return None, accessible.none()

    @classmethod
    def summary(cls, *, user):
        role, projects = cls.projects(user=user)
        if role is None:
            return None
        counts = projects.aggregate(
            in_progress=Count("pk", filter=Q(status__code="IN_PROGRESS"), distinct=True),
            in_validation=Count("pk", filter=Q(status__code="IN_VALIDATION"), distinct=True),
        )
        return {"role": role, "total": counts["in_progress"] + counts["in_validation"], **counts}
