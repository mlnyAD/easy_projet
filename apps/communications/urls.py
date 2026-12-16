

from django.urls import path
from .reply_views import CommunicationReplyView
from .unread_views import unread_status
from .trash_views import CommunicationTrashListView, CommunicationTrashActionView, CommunicationTrashEmptyView

from .views import (
    CommunicationAttachmentDownloadView,
    CommunicationInboxView,
    CommunicationMarkReadView,
    CommunicationMessageCreateView,
    CommunicationRecipientsView,
)


app_name = "communications"


urlpatterns = [
    path("trash/", CommunicationTrashListView.as_view(), name="trash"),
    path("trash/empty/", CommunicationTrashEmptyView.as_view(), name="trash-empty"),
    path("messages/<uuid:message_pk>/trash/<str:action>/", CommunicationTrashActionView.as_view(), name="trash-action"),
    path("unread-status/", unread_status, name="unread-status"),
    path("messages/<uuid:message_pk>/reply/", CommunicationReplyView.as_view(), name="reply"),
    path("recipients/", CommunicationRecipientsView.as_view(), name="recipients"),
    path(
        "",
        CommunicationInboxView.as_view(),
        name="inbox",
    ),
    path(
        "messages/",
        CommunicationMessageCreateView.as_view(),
        name="message-create",
    ),
    path(
        "read/",
        CommunicationMarkReadView.as_view(),
        name="mark-read",
    ),
    path(
        "attachments/<uuid:pk>/download/",
        CommunicationAttachmentDownloadView.as_view(),
        name="attachment-download",
    ),
]
