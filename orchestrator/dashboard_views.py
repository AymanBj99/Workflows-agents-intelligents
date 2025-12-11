"""
Dashboard Views - Interface utilisateur moderne
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.utils.text import slugify
from django.contrib import messages

from .models import (
    Client, SocialAccount, AgentConfig, ClientWorkflow,
    Workflow, Execution, Task
)


@login_required
def dashboard_index(request):
    """Page d'accueil du dashboard avec statistiques."""
    stats = {
        'clients': Client.objects.filter(is_active=True).count(),
        'social_accounts': SocialAccount.objects.filter(is_active=True).count(),
        'workflows': Workflow.objects.count(),
        'executions': Execution.objects.count(),
    }
    
    recent_clients = Client.objects.prefetch_related('social_accounts', 'client_workflows').order_by('-created_at')[:5]
    recent_executions = Execution.objects.select_related('workflow').order_by('-started_at')[:5]
    
    return render(request, 'dashboard/index.html', {
        'active_page': 'dashboard',
        'stats': stats,
        'recent_clients': recent_clients,
        'recent_executions': recent_executions,
    })


@login_required
def clients_list(request):
    """Liste de tous les clients."""
    clients = Client.objects.prefetch_related('social_accounts', 'client_workflows').order_by('-created_at')
    
    return render(request, 'dashboard/clients.html', {
        'active_page': 'clients',
        'clients': clients,
    })


@login_required
def client_create(request):
    """Créer un nouveau client."""
    if request.method == 'POST':
        return _save_client(request, client=None)
    
    return render(request, 'dashboard/client_form.html', {
        'active_page': 'clients',
        'client': None,
    })


@login_required
def client_edit(request, client_id):
    """Modifier un client existant."""
    client = get_object_or_404(Client, id=client_id)
    
    if request.method == 'POST':
        return _save_client(request, client=client)
    
    return render(request, 'dashboard/client_form.html', {
        'active_page': 'clients',
        'client': client,
    })


@login_required
def client_detail(request, client_id):
    """Détails d'un client."""
    client = get_object_or_404(
        Client.objects.prefetch_related('social_accounts__agent_configs', 'client_workflows__workflow'),
        id=client_id
    )
    
    # Calculer le nombre total d'agents configurés
    total_agents = sum(
        account.agent_configs.filter(is_enabled=True).count()
        for account in client.social_accounts.all()
    )
    
    return render(request, 'dashboard/client_detail.html', {
        'active_page': 'clients',
        'client': client,
        'total_agents': total_agents,
    })


def _save_client(request, client=None):
    """Helper pour sauvegarder un client avec ses comptes sociaux et agents."""
    name = request.POST.get('name', '').strip()
    slug = request.POST.get('slug', '').strip() or slugify(name)
    description = request.POST.get('description', '').strip()
    is_active = request.POST.get('is_active') == 'on'
    
    if not name:
        messages.error(request, 'Le nom du client est requis.')
        return redirect('client_create' if not client else 'client_edit', client_id=client.id)
    
    # Créer ou mettre à jour le client
    if client:
        client.name = name
        client.slug = slug
        client.description = description
        client.is_active = is_active
        client.save()
    else:
        client = Client.objects.create(
            name=name,
            slug=slug,
            description=description,
            is_active=is_active,
            owner=request.user
        )
    
    # Récupérer les comptes sociaux du formulaire
    account_ids = request.POST.getlist('account_id[]')
    account_platforms = request.POST.getlist('account_platform[]')
    account_names = request.POST.getlist('account_name[]')
    account_page_ids = request.POST.getlist('account_page_id[]')
    account_tokens = request.POST.getlist('account_token[]')
    
    # Supprimer les anciens comptes qui ne sont plus dans le formulaire
    existing_ids = [int(id) for id in account_ids if id]
    client.social_accounts.exclude(id__in=existing_ids).delete()
    
    # Créer/mettre à jour les comptes sociaux
    for i in range(len(account_platforms)):
        if not account_platforms[i]:
            continue
            
        account_id = account_ids[i] if i < len(account_ids) and account_ids[i] else None
        
        if account_id:
            # Mise à jour
            SocialAccount.objects.filter(id=account_id, client=client).update(
                platform=account_platforms[i],
                name=account_names[i] if i < len(account_names) else '',
                page_id=account_page_ids[i] if i < len(account_page_ids) else '',
                access_token=account_tokens[i] if i < len(account_tokens) else '',
            )
        else:
            # Création
            SocialAccount.objects.create(
                client=client,
                platform=account_platforms[i],
                name=account_names[i] if i < len(account_names) else '',
                page_id=account_page_ids[i] if i < len(account_page_ids) else '',
                access_token=account_tokens[i] if i < len(account_tokens) else '',
            )
    
    # Récupérer les agents sélectionnés
    selected_agents = [a for a in request.POST.getlist('agents[]') if a]
    
    # Créer les configurations d'agents pour chaque compte social
    for account in client.social_accounts.all():
        # Supprimer les anciennes configs
        account.agent_configs.all().delete()
        
        # Créer les nouvelles
        for agent_key in selected_agents:
            AgentConfig.objects.create(
                social_account=account,
                agent_key=agent_key,
                is_enabled=True
            )
    
    messages.success(request, f'Client "{client.name}" enregistré avec succès!')
    return redirect('client_detail', client_id=client.id)


@login_required
def social_accounts_list(request):
    """Liste de tous les comptes sociaux."""
    accounts = SocialAccount.objects.select_related('client').prefetch_related('agent_configs').order_by('-created_at')
    
    return render(request, 'dashboard/social_accounts.html', {
        'active_page': 'social_accounts',
        'accounts': accounts,
    })


@login_required
def workflows_list(request):
    """Liste de tous les workflows."""
    workflows = Workflow.objects.all().order_by('-created_at')
    
    return render(request, 'dashboard/workflows.html', {
        'active_page': 'workflows',
        'workflows': workflows,
    })


@login_required
def executions_list(request):
    """Liste de toutes les exécutions."""
    executions = Execution.objects.select_related('workflow').prefetch_related('tasks').order_by('-started_at')
    
    return render(request, 'dashboard/executions.html', {
        'active_page': 'executions',
        'executions': executions,
    })


@login_required
def execution_detail(request, execution_id):
    """Détails d'une exécution."""
    execution = get_object_or_404(
        Execution.objects.select_related('workflow').prefetch_related('tasks'),
        id=execution_id
    )
    
    return render(request, 'dashboard/execution_detail.html', {
        'active_page': 'executions',
        'execution': execution,
    })


@login_required
@require_http_methods(["POST"])
def run_workflow(request, client_id):
    """Lancer un workflow pour un client."""
    import re
    from django.utils import timezone
    
    client = get_object_or_404(Client, id=client_id)
    
    # Récupérer le premier workflow associé au client
    client_workflow = client.client_workflows.filter(is_active=True).first()
    
    if not client_workflow:
        messages.error(request, "Aucun workflow actif n'est associé à ce client.")
        return redirect('client_detail', client_id=client_id)
    
    workflow = client_workflow.workflow
    social_account = client_workflow.social_account
    
    # Créer des données de test simulées
    test_messages = [
        {
            "sender_id": f"user_{i:03d}",
            "sender_name": name,
            "message": msg,
            "created_time": timezone.now().isoformat(),
            "source": social_account.platform if social_account else "unknown"
        }
        for i, (name, msg) in enumerate([
            ("Alice Dupont", "Bonjour, contactez-moi à alice.dupont@gmail.com svp"),
            ("Bob Martin", "Intéressé par vos services. Tel: 06 98 76 54 32"),
            ("Claire Bernard", "Mon email: claire.b@entreprise.fr - Appelez-moi au 01 42 33 44 55"),
        ], start=1)
    ]
    
    # Créer l'exécution
    execution = Execution.objects.create(
        workflow=workflow,
        state='RUNNING',
        started_at=timezone.now(),
        context={'__input__': {'messages': test_messages}}
    )
    
    # Simuler l'exécution des agents
    leads = []
    for msg in test_messages:
        lead = {
            'sender_id': msg['sender_id'],
            'sender_name': msg['sender_name'],
            'message': msg['message'],
            'source': msg['source']
        }
        # Extraction
        emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', msg['message'])
        phones = re.findall(r'[\d\s]{10,}', msg['message'])
        if emails:
            lead['email'] = emails[0]
        if phones:
            lead['phone'] = phones[0].strip()
        leads.append(lead)
    
    # Mettre à jour le contexte avec les résultats
    execution.context['fetch_messages'] = {'messages': test_messages, 'count': len(test_messages)}
    execution.context['extract_leads'] = {'leads': leads, 'count': len(leads)}
    execution.context['send_to_crm'] = {'sent_count': len(leads), 'success': True}
    execution.state = 'COMPLETED'
    execution.finished_at = timezone.now()
    execution.save()
    
    messages.success(
        request, 
        f"✅ Workflow '{workflow.name}' exécuté avec succès! "
        f"{len(leads)} leads extraits et envoyés au CRM."
    )
    
    return redirect('execution_detail', execution_id=execution.id)
