from sre_parse import State
from rest_framework import generics, status
from rest_framework.response import Response
from django.utils import timezone
from orchestrator.orchestrator import Orchestrator
from rest_framework.views import APIView
from orchestrator.state_manager import StateManager
from rest_framework.parsers import JSONParser
from rest_framework_xml.parsers import XMLParser
from rest_framework_xml.renderers import XMLRenderer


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
    parser_classes = [JSONParser, XMLParser]
    def post(self, request, workflow_id):
        print("🔥 Received body:", request.data)

        # -------------------------------
        # 1️⃣ Récupérer le workflow
        # -------------------------------
        try:
            workflow = Workflow.objects.get(id=workflow_id)
        except Workflow.DoesNotExist:
            return Response({"error": "Workflow not found"}, status=404)

        # -------------------------------
        # 2️⃣ Récupérer input_data du body
        # -------------------------------
        input_data = request.data.get("input_data", {})

        # -------------------------------
        # 3️⃣ Créer execution + stocker input dans context
        # -------------------------------
        execution = Execution.objects.create(
            workflow=workflow,
            state="PENDING",
            context={"__input__": input_data}
        )

        # -------------------------------
        # 4️⃣ Injecter input dans Redis
        # -------------------------------
        state = StateManager(execution.id)
        state.set("__input__", input_data)

        # -------------------------------
        # 5️⃣ Lancer le workflow
        # -------------------------------
        orch = Orchestrator()
        orch.start_execution(execution)

        return Response({
            "message": "Execution started",
            "execution_id": execution.id,
            "input_data_received": input_data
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


class PredictView(APIView):

    def post(self, request):
        input_data = request.data.get("input_data")
        if not input_data:
            return Response({"error": "input_data is required"}, status=400)

        try:
            workflow = Workflow.objects.get(name="predict_test_workflow")
        except Workflow.DoesNotExist:
            return Response({"error": "Prediction workflow not found"}, status=404)

        execution = Execution.objects.create(
            workflow=workflow,
            state="PENDING",
            context={"__input__": input_data}
        )

        orch = Orchestrator()
        orch.start_execution(execution)

        return Response({
            "message": "Execution started",
            "execution_id": execution.id
        }, status=201)




        
