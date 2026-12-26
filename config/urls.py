

"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from apps.core.views import (
    HomeView,
    ApplicationChoiceView,
    PresentationModeSwitchView,
)


urlpatterns = [
    path(
        "",
        HomeView.as_view(),
        name="home",
    ),

    path(
        "admin/",
        admin.site.urls,
    ),

    path(
        "catalogs/",
        include("apps.catalogs.urls"),
    ),

    path(
        "companies/",
        include("apps.companies.urls"),
    ),

    path(
        "users/",
        include("apps.users.urls"),
    ),

    path(
        "licenses/",
        include("apps.licenses.urls"),
    ),

    path(
        "versions/",
        include("apps.versions.urls"),
    ),

    path(
        "client-configuration/",
        include("apps.client_configuration.urls"),
    ),

    path(
        "projects/",
        include("apps.projects.urls"),
    ),

    path(
        "work/",
        include("apps.work.urls"),
    ),

    path(
        "tasks/",
        include("apps.tasks.urls"),
    ),

    path(
        "reporting/",
        include("apps.reporting.urls"),
    ),

    path(
        "planning/",
        include("apps.planning.urls"),
    ),

    path(
        "risks/",
        include("apps.risks.urls"),
    ),

    path(
        "opr/",
        include("apps.opr.urls"),
    ),

    path(
        "meetings/",
        include("apps.meetings.urls"),
    ),

    path(
        "integrations/",
        include("apps.integrations.urls"),
    ),

    path(
        "documents/",
        include("apps.documents.urls"),
    ),

    path(
        "todos/",
        include("apps.todos.urls"),
    ),

    path(
        "communications/",
        include("apps.communications.urls"),
    ),
    path(
        "notifications/",
        include("apps.notifications.urls"),
    ),
    path(
        "presentation/choix/",
        ApplicationChoiceView.as_view(),
        name="application-choice",
    ),
    path(
        (
            "presentation/"
            "<str:mode>/"
        ),
        PresentationModeSwitchView.as_view(),
        name="presentation-mode-switch",
    ),

    path(
        "chantier/",
        include("apps.chantier.urls"),
    ),

    path(
        "accueil/personnalisation/",
        include("apps.dashboard.urls"),
    ),
]


if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
