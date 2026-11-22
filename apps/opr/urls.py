

from django.urls import path

from .views import (
    OprCreateView,
    OprListByProjectView,
    OprListView,
    OprUpdateView,
)
from .reserve_views import (
    OprReserveCommentCreateView,
    OprReserveCreateView,
    OprReserveListView,
    OprReserveUpdateView,
)


app_name = "opr"


urlpatterns = [
    path("", OprListView.as_view(), name="list"),
    path("new/", OprCreateView.as_view(), name="create"),
    path(
        "projects/<uuid:project_pk>/",
        OprListByProjectView.as_view(),
        name="list-by-project",
    ),
    path(
        "<uuid:opr_pk>/reserves/",
        OprReserveListView.as_view(),
        name="reserve-list",
    ),
    path(
        "<uuid:opr_pk>/reserves/new/",
        OprReserveCreateView.as_view(),
        name="reserve-create",
    ),
    path(
        "reserves/<uuid:pk>/edit/",
        OprReserveUpdateView.as_view(),
        name="reserve-update",
    ),
    path(
        "reserves/<uuid:pk>/comments/new/",
        OprReserveCommentCreateView.as_view(),
        name="reserve-comment-create",
    ),
    path("<uuid:pk>/edit/", OprUpdateView.as_view(), name="update"),
]
