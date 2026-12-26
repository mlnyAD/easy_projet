from django.urls import path

from .views import DashboardSaveView

app_name = "dashboard"

urlpatterns = [
    path("", DashboardSaveView.as_view(), name="save"),
]
