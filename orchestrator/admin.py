from django.contrib import admin
from .models import (
    Agent, Workflow, Execution, Task,
    Client, SocialAccount, AgentConfig, ClientWorkflow
)


# =====================================================================
# INLINE ADMINS
# =====================================================================
class SocialAccountInline(admin.TabularInline):
    model = SocialAccount
    extra = 0
    fields = ['platform', 'name', 'page_id', 'is_active']
    readonly_fields = []
    show_change_link = True


class AgentConfigInline(admin.TabularInline):
    model = AgentConfig
    extra = 0
    fields = ['agent_key', 'is_enabled', 'config']


class ClientWorkflowInline(admin.TabularInline):
    model = ClientWorkflow
    extra = 0
    fields = ['workflow', 'social_account', 'is_active', 'schedule']
    autocomplete_fields = ['workflow', 'social_account']


class TaskInline(admin.TabularInline):
    model = Task
    extra = 0
    fields = ['node_id', 'agent_key', 'state', 'created_at']
    readonly_fields = ['node_id', 'agent_key', 'state', 'created_at']
    show_change_link = True


# =====================================================================
# MODEL ADMINS
# =====================================================================
@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'owner__username', 'slug']
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ['created_at', 'updated_at']
    inlines = [SocialAccountInline, ClientWorkflowInline]
    
    fieldsets = (
        (None, {
            'fields': ('name', 'slug', 'owner', 'description')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Dates', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(SocialAccount)
class SocialAccountAdmin(admin.ModelAdmin):
    list_display = ['name', 'platform', 'client', 'is_active', 'created_at']
    list_filter = ['platform', 'is_active', 'client']
    search_fields = ['name', 'page_id', 'client__name']
    autocomplete_fields = ['client']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [AgentConfigInline]
    
    fieldsets = (
        ('Informations', {
            'fields': ('client', 'platform', 'name', 'page_id')
        }),
        ('Credentials API', {
            'fields': ('access_token', 'app_id', 'app_secret'),
            'classes': ('collapse',)
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
    )


@admin.register(AgentConfig)
class AgentConfigAdmin(admin.ModelAdmin):
    list_display = ['agent_key', 'social_account', 'is_enabled', 'created_at']
    list_filter = ['agent_key', 'is_enabled']
    search_fields = ['agent_key', 'social_account__name']
    autocomplete_fields = ['social_account']


@admin.register(ClientWorkflow)
class ClientWorkflowAdmin(admin.ModelAdmin):
    list_display = ['client', 'workflow', 'social_account', 'is_active', 'schedule']
    list_filter = ['is_active', 'client', 'workflow']
    search_fields = ['client__name', 'workflow__name']
    autocomplete_fields = ['client', 'workflow', 'social_account']


@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ['name', 'agent_key', 'type']
    list_filter = ['type']
    search_fields = ['name', 'agent_key']


@admin.register(Workflow)
class WorkflowAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['created_at']


@admin.register(Execution)
class ExecutionAdmin(admin.ModelAdmin):
    list_display = ['id', 'workflow', 'state', 'started_at', 'finished_at']
    list_filter = ['state', 'workflow']
    search_fields = ['workflow__name']
    readonly_fields = ['started_at', 'finished_at']
    inlines = [TaskInline]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ['task_uuid', 'node_id', 'agent_key', 'state', 'execution', 'created_at']
    list_filter = ['state', 'agent_key']
    search_fields = ['task_uuid', 'node_id', 'agent_key']
    readonly_fields = ['task_uuid', 'created_at', 'started_at', 'finished_at']
