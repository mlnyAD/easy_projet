

from django.urls import path

from apps.integrations.services.ai_views import AIAssistantView
from .views import (
    ClientIntegrationCreateView,
    ClientIntegrationListView,
    ClientIntegrationUpdateView,
    ExternalIntegrationCreateView,
    ExternalIntegrationListView,
    ExternalIntegrationUpdateView,
)


app_name = "integrations"


urlpatterns = [
    path(
        "",
        ExternalIntegrationListView.as_view(),
        name="list",
    ),
    path(
        "new/",
        ExternalIntegrationCreateView.as_view(),
        name="create",
    ),
    path(
        "<uuid:pk>/edit/",
        ExternalIntegrationUpdateView.as_view(),
        name="update",
    ),
    path(
        "clients/<uuid:client_environment_pk>/",
        ClientIntegrationListView.as_view(),
        name="client-list",
    ),
    path(
        "clients/<uuid:client_environment_pk>/new/",
        ClientIntegrationCreateView.as_view(),
        name="client-create",
    ),
    path(
        "clients/<uuid:client_environment_pk>/<uuid:pk>/edit/",
        ClientIntegrationUpdateView.as_view(),
        name="client-update",
    ),
    path(
        "ai/assistant/",
        AIAssistantView.as_view(),
        name="ai-assistant",
    ),
]