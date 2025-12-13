
from celery import shared_task
from .models import ClientWorkflow
from .services import execute_client_workflow

@shared_task
def run_workflow_task(client_workflow_id, source='celery_task'):
    """
    Tâche asynchrone pour exécuter un workflow.
    """
    try:
        client_workflow = ClientWorkflow.objects.get(id=client_workflow_id)
        execution = execute_client_workflow(client_workflow, source=source)
        return f"Execution {execution.id} completed: {execution.state}"
    except ClientWorkflow.DoesNotExist:
        return f"ClientWorkflow {client_workflow_id} not found"
    except Exception as e:
        return f"Error running workflow {client_workflow_id}: {str(e)}"
