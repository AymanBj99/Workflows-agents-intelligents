import uuid
from orchestrator.message_bus import MessageBus
from orchestrator.models import Workflow, Execution, Task

class Orchestrator:

    def __init__(self):
        self.bus = MessageBus()

    def start_execution(self, execution: Execution):
        workflow = execution.workflow

        # --- 1. METTRE L'EXECUTION EN RUNNING ---
        execution.status = "running"
        execution.save()

        # --- 2. trouver nodes sans parents (start nodes) ---
        all_nodes = workflow.graph["nodes"]  # [{"id": "A", "agent_id": 1}, ...]
        edges = workflow.graph["edges"]      # [{"source": "A", "target": "B"}, ...]

        nodes_with_parents = set(edge["target"] for edge in edges)
        start_nodes = [node for node in all_nodes if node["id"] not in nodes_with_parents]

        # --- 3. créer tasks pour chaque start node ---
        for node in start_nodes:
            task_uuid = str(uuid.uuid4())

            Task.objects.create(
                execution=execution,
                node_id=node["id"],
                status="pending",
                task_id=task_uuid,
                inputs={}
            )

            # --- 4. envoyer vers Redis ---
            self.bus.push_task({
                "task_id": task_uuid,
                "workflow_id": workflow.id,
                "execution_id": execution.id,
                "node_id": node["id"],
                "inputs": {}
            })

        return {"message": "Execution started", "execution_id": execution.id}
