import uuid
from django.db import transaction
from django.utils import timezone

from orchestrator.state_manager import StateManager
from orchestrator.message_bus import MessageBus
from orchestrator.models import Execution, Task


class Orchestrator:

    def __init__(self):
        self.bus = MessageBus()

    # -------------------------------------------------------------------
    # START EXECUTION
    # -------------------------------------------------------------------
    def start_execution(self, execution: Execution):

        workflow = execution.workflow
        graph = workflow.graph

        execution.state = Execution.RUNNING
        execution.started_at = timezone.now()
        execution.save()

        # Find nodes with no parents
        nodes_with_parents = {edge["target"] for edge in graph["edges"]}
        start_nodes = [n for n in graph["nodes"] if n["id"] not in nodes_with_parents]

        print(f"[Orchestrator] Start nodes:", [n["id"] for n in start_nodes])

        for node in start_nodes:
            self.create_and_dispatch_task(node["id"], execution)

        return {"message": "execution started", "execution_id": execution.id}

    # -------------------------------------------------------------------
    # CREATE + DISPATCH TASK
    # -------------------------------------------------------------------
    def create_and_dispatch_task(self, node_id, execution: Execution):

        task_uuid = str(uuid.uuid4())
        workflow = execution.workflow
        graph = workflow.graph
        state = StateManager(execution.id)

        # 1️⃣ Récupérer la définition du node
        node = next(n for n in workflow.graph["nodes"] if n["id"] == node_id)

        agent_key = node.get("agent_key")
        agent_config = node.get("config", {})

        # 2️⃣ Déterminer les parents de ce node
        parents = [e["source"] for e in graph["edges"] if e["target"] == node_id]

        # 3️⃣ Construire les inputs
        if not parents:
            # 👉 PREMIER NŒUD DU WORKFLOW
            # On utilise les données brutes mises dans execution.context["__input__"]
            inputs = execution.context.get("__input__", {})
            print(f"[Orchestrator] Using raw __input__ for node {node_id}: {inputs}")
        else:
            # 👉 Nœuds suivants : on récupère les outputs des parents
            inputs = state.get_dependencies(node_id, workflow)

        # 4️⃣ Création en DB
        with transaction.atomic():
            Task.objects.create(
                task_uuid=task_uuid,
                execution=execution,
                node_id=node_id,
                agent_key=agent_key,
                config=agent_config,
                state=Task.PENDING,
                input=inputs
            )

        # 5️⃣ Payload envoyé au worker
        payload = {
            "task_uuid": task_uuid,
            "execution_id": execution.id,
            "node_id": node_id,
            "agent_key": agent_key,
            "config": agent_config,
            "inputs": inputs
        }

        self.bus.push_task(payload)
        print(f"[Orchestrator] Task dispatched → {node_id} (agent={agent_key})")

    # -------------------------------------------------------------------
    # HANDLE RESULT
    # -------------------------------------------------------------------
    def handle_result(self, result, execution: Execution):

        node_id = result["node_id"]
        task_uuid = result["task_uuid"]
        status = result["status"].upper()

        print(f"[Orchestrator] Handling result for {node_id} (task={task_uuid})")

        workflow = execution.workflow
        graph = workflow.graph

        # --- update task ---
        with transaction.atomic():
            try:
                task = Task.objects.select_for_update().get(task_uuid=task_uuid)
            except Task.DoesNotExist:
                print("⚠ Unknown task UUID:", task_uuid)
                return

            if status == "COMPLETED":
                task.state = Task.COMPLETED
                task.output = result.get("output")
                task.finished_at = timezone.now()
                task.save()

            elif status == "FAILED":
                task.state = Task.FAILED
                task.error = result.get("error")
                task.finished_at = timezone.now()
                task.save()

                execution.state = Execution.FAILED
                execution.finished_at = timezone.now()
                execution.save()
                print("❌ Workflow FAILED")
                return

        # --- update global state ---
        state = StateManager(execution.id)
        output = result.get("output", {})
        state.set(node_id, output)

        execution.context[node_id] = output
        execution.save()

        # --- Next nodes ---
        next_nodes = [
            edge["target"]
            for edge in graph["edges"]
            if edge["source"] == node_id
        ]

        print(f"[Orchestrator] Next nodes:", next_nodes)

        if not next_nodes:
            if self.is_workflow_completed(execution):
                execution.state = Execution.COMPLETED
                execution.finished_at = timezone.now()
                execution.save()
                print("🎉 WORKFLOW COMPLETED!")
            return

        # dispatch next tasks
        for nxt in next_nodes:
            if self.can_run_node(nxt, execution):
                self.create_and_dispatch_task(nxt, execution)

    # -------------------------------------------------------------------
    # HELPERS
    # -------------------------------------------------------------------
    def can_run_node(self, node_id, execution: Execution):

        graph = execution.workflow.graph
        parents = [e["source"] for e in graph["edges"] if e["target"] == node_id]

        state = StateManager(execution.id)
        return all(state.get(p) is not None for p in parents)

    def is_workflow_completed(self, execution: Execution):

        graph = execution.workflow.graph
        all_nodes = {n["id"] for n in graph["nodes"]}

        state = StateManager(execution.id)
        done = set(state.get_all().keys())

        return all_nodes == done
