

from django.urls import path

from .project_views import (
    ChantierProjectDocumentsView,
    ChantierProjectMeetingsView,
    ChantierProjectParticipantsView,
    ChantierProjectPhotoAlbumView,
    ChantierProjectPhotoView,
    ChantierProjectLocationView,
)
from .views import (
    ChantierHomeView,
    ChantierMessageDetailView,
    ChantierMessageListView,
    ChantierProjectDetailView,
    ChantierProjectSelectView,
    ChantierTaskListView,
    ChantierTaskMessageView,
)
from .reporting_views import ChantierActivityReportView
from .reply_views import ChantierMessageReplyView
from .account_views import ChantierAccountView
from .messaging_views import (
    ChantierMessageCreateView,
    ChantierMessageRecipientsView,
)

app_name = "chantier"


urlpatterns = [
    path("account/", ChantierAccountView.as_view(), name="account"),
    path(
        "",
        ChantierHomeView.as_view(),
        name="home",
    ),
    path(
        "activity-report/",
        ChantierActivityReportView.as_view(),
        name="activity-report",
    ),
    path(
        "projects/<uuid:project_pk>/select/",
        ChantierProjectSelectView.as_view(),
        name="project-select",
    ),
    path(
        "projects/<uuid:project_pk>/",
        ChantierProjectDetailView.as_view(),
        name="project-detail",
    ),
    path(
        "projects/<uuid:project_pk>/photo/",
        ChantierProjectPhotoView.as_view(),
        name="project-photo",
    ),
    path(
        "projects/<uuid:project_pk>/location/",
        ChantierProjectLocationView.as_view(),
        name="project-location",
    ),
    path(
        "projects/<uuid:project_pk>/participants/",
        ChantierProjectParticipantsView.as_view(),
        name="project-participants",
    ),
    path(
        "projects/<uuid:project_pk>/meetings/",
        ChantierProjectMeetingsView.as_view(),
        name="project-meetings",
    ),
    path(
        "projects/<uuid:project_pk>/photos/",
        ChantierProjectPhotoAlbumView.as_view(),
        name="project-photo-album",
    ),
    path(
        "projects/<uuid:project_pk>/documents/",
        ChantierProjectDocumentsView.as_view(),
        name="project-documents",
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
        "messages/new/",
        ChantierMessageCreateView.as_view(),
        name="message-create",
    ),
    path(
        "messages/recipients/",
        ChantierMessageRecipientsView.as_view(),
        name="message-recipients",
    ),
    path(
        "messages/reply/<uuid:message_pk>/",
        ChantierMessageReplyView.as_view(),
        name="message-reply",
    ),
    path(
        "messages/<uuid:conversation_pk>/",
        ChantierMessageDetailView.as_view(),
        name="message-detail",
    ),
]
