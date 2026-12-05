

from django.urls import path

from .photo_views import ReservePhotoListView, ReservePhotoAddView, ReservePhotoImportView, ReservePhotoRemoveView, ReservePhotoAnnotateView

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
from .dashboard_views import PortfolioReserveListView


app_name = "opr"


urlpatterns = [
    path("reserves/<uuid:pk>/photos/<uuid:photo_pk>/annotate/", ReservePhotoAnnotateView.as_view(), name="reserve-photo-annotate"),
    path("reserves/<uuid:pk>/photos/", ReservePhotoListView.as_view(), name="reserve-photos"),
    path("reserves/<uuid:pk>/photos/add/", ReservePhotoAddView.as_view(), name="reserve-photo-add"),
    path("reserves/<uuid:pk>/photos/import/", ReservePhotoImportView.as_view(), name="reserve-photo-import"),
    path("reserves/<uuid:pk>/photos/<uuid:photo_pk>/remove/", ReservePhotoRemoveView.as_view(), name="reserve-photo-remove"),
    path("", OprListView.as_view(), name="list"),
    path("new/", OprCreateView.as_view(), name="create"),
    path(
        "projects/<uuid:project_pk>/",
        OprListByProjectView.as_view(),
        name="list-by-project",
    ),
    path(
        "dashboard/reserves/",
        PortfolioReserveListView.as_view(),
        name="dashboard-reserves",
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
