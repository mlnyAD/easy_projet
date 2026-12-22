from django.urls import path

from .views import CommercialVersionEditView, VersionsView

app_name = "versions"

urlpatterns = [
    path("", VersionsView.as_view(), name="list"),
    path("new/", CommercialVersionEditView.as_view(), name="create"),
    path(
        "<uuid:pk>/edit/",
        CommercialVersionEditView.as_view(),
        name="update",
    ),
]
