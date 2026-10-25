

from django.urls import path

from .views import (
    ChantierHomeView,
    ChantierProjectListView,
    ChantierProjectSelectView,
    ChantierTaskListView,
    ChantierTaskMessageView,
    ChantierMessageDetailView,
    ChantierMessageListView,
)


app_name = "chantier"


urlpatterns = [
    path(
        "",
        ChantierHomeView.as_view(),
        name="home",
    ),
    path(
        "projects/",
        ChantierProjectListView.as_view(),
        name="project-list",
    ),
    path(
        "projects/<uuid:project_pk>/select/",
        ChantierProjectSelectView.as_view(),
        name="project-select",
    ),
    path(
        "tasks/",
        ChantierTaskListView.as_view(),
        name="task-list",
    ),
    path(
        "tasks/<uuid:task_pk>/message/",
        ChantierTaskMessageView.as_view(),
        name="task-message",
    ),
    path(
        "messages/",
        ChantierMessageListView.as_view(),
        name="message-list",
    ),
    path(
        "messages/<uuid:conversation_pk>/",
        ChantierMessageDetailView.as_view(),
        name="message-detail",
    ),
]