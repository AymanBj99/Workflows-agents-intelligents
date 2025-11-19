from django.urls import path
from . import views

urlpatterns = [
    path("workflows/", views.WorkflowListCreateView.as_view()),
    path("workflows/<int:pk>/", views.WorkflowDetailView.as_view()),
    
    path("executions/start/<int:workflow_id>/", views.StartExecutionView.as_view()),
    path("executions/<int:pk>/", views.ExecutionDetailView.as_view()),

    path("tasks/<int:execution_id>/", views.TaskListView.as_view()),
]
