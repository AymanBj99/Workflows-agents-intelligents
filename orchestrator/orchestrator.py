import uuid
from orchestrator.message_bus import MessageBus
from orchestrator.models import Workflow, Execution, Task

class Orchestrator:

    def __init__(self):
        self.bus = MessageBus()

    # --------------------------------------------------
    # PHASE 5 : START EXECUTION
    # --------------------------------------------------
    def start_execution(self, execution: Execution):

        workflow = execution.workflow
        graph = workflow.graph

        # Mark execution running
        execution.status = "RUNNING"
        execution.save()

        # Find start nodes (nodes that are NOT a target in any edge)
        nodes_with_parents = set(edge["target"] for edge in graph["edges"])
        start_nodes = [node for node in graph["nodes"] if node["id"] not in nodes_with_parents]

        # Send each start node as a task
        for node in start_nodes:
            self.create_and_dispatch_task(node["id"], execution)

        return {"message": "execution started", "execution_id": execution.id}

    # --------------------------------------------------
    # Create Task in DB and send it to Redis
    # --------------------------------------------------
    def create_and_dispatch_task(self, node_id, execution):

        workflow = execution.workflow
        graph = workflow.graph

        # Find node definition
        node = next(n for n in graph["nodes"] if n["id"] == node_id)

        # Create task id
        task_uuid = str(uuid.uuid4())

        # Create DB Task
        task_obj = Task.objects.create(
            execution=execution,
            node_id=node_id,
            task_id=task_uuid,
            status="PENDING",
            inputs=execution.context  # send entire context to agent
        )

        # Send task to Redis
        self.bus.push_task({
            "task_id": task_uuid,
            "workflow_id": workflow.id,
            "execution_id": execution.id,
            "node_id": node_id,
            "inputs": execution.context
        })

        print(f"[Orchestrator] Task dispatched → Node {node_id}")

    # --------------------------------------------------
    # PHASE 6 : LISTEN FOR RESULTS (Worker Output)
    # --------------------------------------------------
    def listen_for_results(self, execution: Execution):

        print("[Orchestrator] Listening for results...")

        while True:
            result = self.bus.pop_result()    # BLOCKING WAIT
            if not result:
                continue

            self.handle_result(result, execution)

    # --------------------------------------------------
    # Process worker result
    # --------------------------------------------------
    def handle_result(self, result, execution: Execution):

        print(f"[Orchestrator] Result received from node {result['node_id']}")

        # 1. Update task
        task = Task.objects.get(task_id=result["task_id"])
        task.status = "COMPLETED"
        task.output = result.get("output", {})
        task.save()

        # 2. Update execution context
        execution.context[result["node_id"]] = result.get("output", {})
        execution.save()

        # 3. Find next nodes dependent on this node
        workflow = execution.workflow
        graph = workflow.graph

        next_nodes = [
            edge["target"]
            for edge in graph["edges"]
            if edge["source"] == result["node_id"]
        ]

        # 4. If no next nodes, maybe workflow completes
        if not next_nodes:
            if self.is_workflow_completed(execution):
                execution.status = "COMPLETED"
                execution.save()
                print("[Orchestrator] Workflow COMPLETED!")
            return

        # 5. Dispatch next tasks
        for node_id in next_nodes:
            if self.can_run_node(node_id, execution):
                self.create_and_dispatch_task(node_id, execution)

    # --------------------------------------------------
    # Utility functions
    # --------------------------------------------------
    def can_run_node(self, node_id, execution):
        graph = execution.workflow.graph

        parents = [
            edge["source"] for edge in graph["edges"] if edge["target"] == node_id
        ]

        # All parent tasks must be completed
        completed_nodes = set(execution.context.keys())
        return all(p in completed_nodes for p in parents)

    def is_workflow_completed(self, execution):
        graph = execution.workflow.graph
        all_node_ids = {n["id"] for n in graph["nodes"]}
        completed_nodes = set(execution.context.keys())
        return all_node_ids == completed_nodes
