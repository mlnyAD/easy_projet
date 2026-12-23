

from django.urls import path

from .ai_views import PlanningAIAnalysisView
from .reschedule_views import TaskRescheduleView
from .views import PlanningHomeView


app_name = "planning"


urlpatterns = [
    path(
        "",
        PlanningHomeView.as_view(),
        name="home",
    ),
    path(
        "tasks/<uuid:pk>/reschedule/",
        TaskRescheduleView.as_view(),
        name="task-reschedule",
    ),
    path(
        "ai-analysis/",
        PlanningAIAnalysisView.as_view(),
        name="ai-analysis",
    ),
]