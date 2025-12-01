from sre_parse import State
from rest_framework import generics, status
from rest_framework.response import Response
from django.utils import timezone
from orchestrator.orchestrator import Orchestrator
from rest_framework.views import APIView

from .models import Workflow, Execution, Task, Agent
from .serializers import WorkflowSerializer, ExecutionSerializer, TaskSerializer


# ----------------------------------------------
# CRUD Workflows
# ----------------------------------------------

class WorkflowListCreateView(generics.ListCreateAPIView):
    queryset = Workflow.objects.all()
    serializer_class = WorkflowSerializer


class WorkflowDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Workflow.objects.all()
    serializer_class = WorkflowSerializer


# ----------------------------------------------
# Launch Execution
# ----------------------------------------------





class StartExecutionView(APIView):
    def post(self, request, workflow_id):
        try:
            workflow = Workflow.objects.get(id=workflow_id)
        except Workflow.DoesNotExist:
            return Response({"error": "Workflow not found"}, status=404)

        execution = Execution.objects.create(
            workflow=workflow,
            state="PENDING",
            context={}
        )

        # APPEL DE L’ORCHESTRATEUR
        orch = Orchestrator()
        orch.start_execution(execution)

        return Response({
            "message": "Execution started",
            "execution_id": execution.id
        }, status=201)


# ----------------------------------------------
# Execution Details
# ----------------------------------------------

class ExecutionDetailView(generics.RetrieveAPIView):
    queryset = Execution.objects.all()
    serializer_class = ExecutionSerializer


# ----------------------------------------------
# Tasks for an Execution
# ----------------------------------------------

class TaskListView(generics.ListAPIView):
    serializer_class = TaskSerializer

    def get_queryset(self):
        execution_id = self.kwargs["execution_id"]
        return Task.objects.filter(execution_id=execution_id)



        
