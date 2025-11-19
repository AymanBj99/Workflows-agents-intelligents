from rest_framework import serializers
from .models import Workflow, Execution, Task, Agent


class WorkflowSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workflow
        fields = "__all__"


class ExecutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Execution
        fields = "__all__"


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = "__all__"
