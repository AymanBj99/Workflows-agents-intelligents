import uuid
from orchestrator.message_bus import MessageBus
from orchestrator.models import Workflow, Execution, Task

class Orchestrator:

    def __init__(self):
        self.bus = MessageBus()

    # =======================================================================
    # PHASE 5 — LANCER UNE EXÉCUTION
    # =======================================================================
    def start_execution(self, execution: Execution):

        workflow = execution.workflow
        graph = workflow.graph

        # Marquer l'exécution comme RUNNING
        execution.status = "RUNNING"
        execution.save()

        # Trouver les start nodes (nodes qui NE SONT PAS un target)
        nodes_with_parents = set(edge["target"] for edge in graph["edges"])
        start_nodes = [node for node in graph["nodes"] if node["id"] not in nodes_with_parents]

        print(f"[Orchestrator] Start nodes found: {start_nodes}")

        # Dispatch les premières tasks
        for node in start_nodes:
            self.create_and_dispatch_task(node["id"], execution)

        return {"message": "execution started", "execution_id": execution.id}

    # =======================================================================
    # CRÉER UNE TASK ET L'ENVOYER AU WORKER
    # =======================================================================
    def create_and_dispatch_task(self, node_id, execution):

        workflow = execution.workflow
        graph = workflow.graph

        # Trouver la définition du node
        node = next(n for n in graph["nodes"] if n["id"] == node_id)

        # Générer un ID pour la task
        task_uuid = str(uuid.uuid4())

        # Créer une entrée Task dans la DB
        task_obj = Task.objects.create(
            execution=execution,
            node_id=node_id,
            task_id=task_uuid,
            status="PENDING",
            inputs=execution.context  # tout le contexte accumulé
        )

        # Envoi au worker via Redis
        payload = {
            "task_id": task_uuid,
            "workflow_id": workflow.id,
            "execution_id": execution.id,
            "node_id": node_id,
            "inputs": execution.context
        }

        self.bus.push_task(payload)

        print(f"[Orchestrator] Task dispatched → Node {node_id}")

    # =======================================================================
    # PHASE 6 — ÉCOUTER LES RÉSULTATS DES WORKERS
    # =======================================================================
    def listen_for_results(self, execution: Execution):

        print("[Orchestrator] Listener started. Waiting for results...")

        while True:
            result = self.bus.pop_result()  # BLOQUANT
            if not result:
                continue

            print(f"[Orchestrator] Result received: {result}")
            self.handle_result(result, execution)

    # =======================================================================
    # TRAITER LE RÉSULTAT D’UN WORKER
    # =======================================================================
    def handle_result(self, result, execution: Execution):

        node_id = result["node_id"]
        print(f"[Orchestrator] Handling result for node {node_id}")

        # 1. Mettre à jour la task en DB
        task = Task.objects.get(task_id=result["task_id"])
        task.status = "COMPLETED"
        task.output = result.get("output", {})
        task.save()

        # 2. Mettre à jour le contexte global
        execution.context[node_id] = result.get("output", {})
        execution.save()

        # 3. Trouver les prochains nodes
        workflow = execution.workflow
        graph = workflow.graph

        next_nodes = [
            edge["target"]
            for edge in graph["edges"]
            if edge["source"] == node_id
        ]

        print(f"[Orchestrator] Next nodes: {next_nodes}")

        # 4. Si pas de prochain node → peut-être fin du workflow
        if not next_nodes:
            if self.is_workflow_completed(execution):
                execution.status = "COMPLETED"
                execution.save()
                print("[Orchestrator] WORKFLOW COMPLETED! 🎉")
            return

        # 5. Dispatch des prochains nodes si prêts
        for nxt in next_nodes:
            if self.can_run_node(nxt, execution):
                self.create_and_dispatch_task(nxt, execution)

    # =======================================================================
    # HELPERS
    # =======================================================================

    # Vérifie si un node peut être exécuté (tous ses parents complétés)
    def can_run_node(self, node_id, execution):
        graph = execution.workflow.graph

        parents = [
            edge["source"]
            for edge in graph["edges"]
            if edge["target"] == node_id
        ]

        completed_nodes = set(execution.context.keys())

        return all(parent in completed_nodes for parent in parents)

    # Vérifie si tous les nodes du workflow sont complétés
    def is_workflow_completed(self, execution):
        graph = execution.workflow.graph

        all_nodes = {n["id"] for n in graph["nodes"]}
        completed_nodes = set(execution.context.keys())

        return all_nodes == completed_nodes
