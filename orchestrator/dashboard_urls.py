"""
Dashboard URLs - Routes pour l'interface utilisateur
"""

from django.urls import path
from . import dashboard_views

urlpatterns = [
    # Dashboard
    path('', dashboard_views.dashboard_index, name='dashboard'),
    
    # Clients
    path('clients/', dashboard_views.clients_list, name='clients'),
    path('clients/new/', dashboard_views.client_create, name='client_create'),
    path('clients/<int:client_id>/', dashboard_views.client_detail, name='client_detail'),
    path('clients/<int:client_id>/edit/', dashboard_views.client_edit, name='client_edit'),
    path('clients/<int:client_id>/run-workflow/', dashboard_views.run_workflow, name='run_workflow'),
    
    # Social Accounts
    path('social-accounts/', dashboard_views.social_accounts_list, name='social_accounts'),
    
    # Workflows
    path('workflows-list/', dashboard_views.workflows_list, name='workflows'),
    
    # Executions
    path('executions/', dashboard_views.executions_list, name='executions'),
    path('executions/<int:execution_id>/', dashboard_views.execution_detail, name='execution_detail'),
]
