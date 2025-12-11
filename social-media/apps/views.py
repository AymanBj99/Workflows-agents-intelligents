# apps/views.py

import requests
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseNotAllowed
from .models import SocialPage, EmailSettings, PageMembership
from .forms import SocialPageForm, EmailSettingsForm
from django.contrib.auth.models import User
from .models import PageMembership, ActivityLog
from django.core.exceptions import PermissionDenied

# --- Helper Function for Token Conversion ---

def get_long_lived_token(app_id, app_secret, short_lived_token):
    """
    Exchanges a short-lived access token for a long-lived one using the Graph API.
    Returns the long-lived token on success, or None on failure.
    """
    if not all([app_id, app_secret, short_lived_token]):
        return None

    url = "https://graph.facebook.com/v19.0/oauth/access_token"
    params = {
        'grant_type': 'fb_exchange_token',
        'client_id': app_id,
        'client_secret': app_secret,
        'fb_exchange_token': short_lived_token,
    }
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        if 'access_token' in data:
            print("Successfully exchanged for a long-lived token.")
            return data['access_token']
        else:
            print(f"API Error while exchanging token: {data.get('error', 'Unknown error')}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"HTTP Request failed while exchanging token: {e}")
        return None

# --- Main Views ---

# In apps/views.py

@login_required
def home(request):
    """
    Renders the main page and handles adding a new SocialPage for the logged-in user.
    """
    # --- CORRECTED PERMISSION LOGIC ---
    # Now correctly checks if the user is a superuser OR has an admin role.
    is_admin_on_any_page = request.user.is_superuser or PageMembership.objects.filter(user=request.user, role='admin').exists()

    if request.method == 'POST':
        # --- PERMISSION CHECK: Also corrected here for form submission ---
        if not is_admin_on_any_page:
            raise PermissionDenied("You do not have permission to add a new page.")

        form = SocialPageForm(request.POST)
        if form.is_valid():
            page_instance = form.save(commit=False)
            page_instance.user = request.user
            
            long_lived_token = get_long_lived_token(
                page_instance.app_id,
                page_instance.app_secret,
                page_instance.access_token
            )
            
            if long_lived_token:
                page_instance.access_token = long_lived_token
                messages.success(request, 'Successfully converted to a long-lived access token.')
            else:
                messages.warning(request, 'Could not convert the token to a long-lived one. It was saved as is. Check credentials.')

            page_instance.save()
            PageMembership.objects.create(page=page_instance, user=request.user, role='admin', is_viewer=False)
            messages.success(request, 'New page configured successfully!')
            return redirect('home')
        else:
            messages.error(request, 'There was an error adding the page. Please check the form.')
    else:
        form = SocialPageForm()

    email_settings_instance, _ = EmailSettings.objects.get_or_create(user=request.user)
    email_form = EmailSettingsForm(instance=email_settings_instance)

    pages = SocialPage.objects.filter(memberships__user=request.user).order_by('platform', 'name')
    
    # Enrich pages with role information for the template
    pages_with_roles = []
    for page in pages:
        try:
            membership = PageMembership.objects.get(page=page, user=request.user)
            pages_with_roles.append({'page': page, 'role': membership.role})
        except PageMembership.DoesNotExist:
            pages_with_roles.append({'page': page, 'role': 'viewer'}) 

    configured_platforms = {p['page'].platform for p in pages_with_roles}
    
    context = {
        'form': form,
        'pages_with_roles': pages_with_roles, 
        'configured_platforms': configured_platforms,
        'email_form': email_form,
        'is_admin_on_any_page': is_admin_on_any_page,
    }
    return render(request, 'apps/home.html', context)

@login_required
def edit_page(request, pk):
    """
    Handles the submission of the edit form, ensuring only an admin of that page can modify it.
    """
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    page = get_object_or_404(SocialPage, pk=pk)
    
    # --- PERMISSION CHECK: User must be an 'admin' of this specific page ---
    try:
        membership = PageMembership.objects.get(page=page, user=request.user)
        if membership.role != 'admin':
            raise PermissionDenied("You do not have permission to edit this page.")
    except PageMembership.DoesNotExist:
        raise PermissionDenied("You are not a member of this page.")

    form = SocialPageForm(request.POST, instance=page)

    if form.is_valid():
        original_token = page.access_token
        page_instance = form.save(commit=False)
        
        if page_instance.access_token != original_token:
            long_lived_token = get_long_lived_token(
                page_instance.app_id,
                page_instance.app_secret,
                page_instance.access_token
            )
            if long_lived_token:
                page_instance.access_token = long_lived_token
                messages.success(request, 'Successfully converted to a new long-lived access token.')
            else:
                messages.warning(request, 'Could not convert the new token to a long-lived one. It was saved as is.')
        
        page_instance.save()
        messages.success(request, f"Successfully updated '{page.name}'.")
        return redirect('home')
    else:
        messages.error(request, f"Error updating '{page.name}'. Please correct the errors.")
        # Re-render home with errors (logic remains the same)
        is_admin_on_any_page = PageMembership.objects.filter(user=request.user, role='admin').exists()
        pages = SocialPage.objects.filter(memberships__user=request.user).order_by('platform', 'name')
        pages_with_roles = [{'page': p, 'role': p.get_user_role(request.user)} for p in pages]
        configured_platforms = {p['page'].platform for p in pages_with_roles}
        context = {
            'pages_with_roles': pages_with_roles,
            'configured_platforms': configured_platforms,
            'form': SocialPageForm(),
            'edit_form': form,
            'edit_page_pk': pk,
            'is_admin_on_any_page': is_admin_on_any_page,
        }
        return render(request, 'apps/home.html', context)

@login_required
def delete_page(request, pk):
    """
    Handles deleting a SocialPage instance, ensuring only an admin of that page can delete it.
    """
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])
    
    page = get_object_or_404(SocialPage, pk=pk)
    
    # --- PERMISSION CHECK: User must be an 'admin' of this specific page ---
    try:
        membership = PageMembership.objects.get(page=page, user=request.user)
        if membership.role != 'admin':
            raise PermissionDenied("You do not have permission to delete this page.")
    except PageMembership.DoesNotExist:
        raise PermissionDenied("You are not a member of this page.")
        
    page_name = page.name
    page.delete()
    messages.success(request, f"Successfully deleted the page '{page_name}'.")
    return redirect('home')

@login_required
def configure_email(request):
    """
    Handles the submission of the user-specific email settings form, only for admins.
    """
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    # --- PERMISSION CHECK: Only users who are admins of at least one page can change settings ---
    if not PageMembership.objects.filter(user=request.user, role='admin').exists():
        raise PermissionDenied("You do not have permission to configure email settings.")

    settings_instance, _ = EmailSettings.objects.get_or_create(user=request.user)
    form = EmailSettingsForm(request.POST, instance=settings_instance)

    if form.is_valid():
        form.save()
        messages.success(request, 'Email settings have been updated successfully!')
    else:
        messages.error(request, 'Failed to update email settings. Please check the form.')
    
    return redirect('home')


@login_required
def manage_members(request, page_pk):
    # This view already has the correct permission check
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    membership = PageMembership.objects.get(page=page, user=request.user)
    if membership.role != 'admin':
        raise PermissionDenied("Only page admins can manage members.")

    members = PageMembership.objects.filter(page=page).select_related('user')
    context = {
        'page': page,
        'members': members,
    }
    return render(request, 'apps/manage_members.html', context)


@login_required
def update_member(request, page_pk):
    # This view already has the correct permission check
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    membership = PageMembership.objects.get(page=page, user=request.user)
    if membership.role != 'admin':
        raise PermissionDenied("Only page admins can manage members.")

    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    action = request.POST.get('action')
    target_username = request.POST.get('username')
    role = request.POST.get('role')
    is_viewer_flag = request.POST.get('is_viewer')

    try:
        target_user = User.objects.get(username=target_username)
    except User.DoesNotExist:
        messages.error(request, f"User '{target_username}' not found.")
        return redirect('manage_members', page_pk=page_pk)

    if action == 'add':
        role_to_set = role or 'viewer'
        pm, created = PageMembership.objects.get_or_create(
            page=page,
            user=target_user,
            defaults={'role': role_to_set, 'is_viewer': (role_to_set == 'viewer')}
        )
        if not created:
            pm.role = role or pm.role
            if is_viewer_flag is not None:
                pm.is_viewer = True if is_viewer_flag in ['1', 'on', 'true', 'True'] else False
            pm.save()
        page.log_action(request.user, f"Added member {target_user.username} as {pm.role}")
        messages.success(request, f"{target_user.username} added/updated as {pm.role}.")
    elif action == 'remove':
        try:
            pm = PageMembership.objects.get(page=page, user=target_user)
            pm.delete()
            page.log_action(request.user, f"Removed member {target_user.username}")
            messages.success(request, f"{target_user.username} removed from page.")
        except PageMembership.DoesNotExist:
            messages.error(request, "Membership not found.")
    else:
        messages.error(request, "Unknown action.")

    return redirect('manage_members', page_pk=page_pk)


@login_required
def create_member_user(request, page_pk):
    # This view already has the correct permission check
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    membership = PageMembership.objects.get(page=page, user=request.user)
    if membership.role != 'admin':
        raise PermissionDenied("Only page admins can invite new users.")

    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    username = request.POST.get('new_username')
    email = request.POST.get('new_email')
    role = request.POST.get('new_role') or 'viewer'
    password = request.POST.get('new_password') or User.objects.make_random_password()

    if not username or not email:
        messages.error(request, 'Username and email are required.')
        return redirect('manage_members', page_pk=page_pk)

    if User.objects.filter(username=username).exists():
        messages.error(request, 'Username already exists.')
        return redirect('manage_members', page_pk=page_pk)

    user = User.objects.create_user(username=username, email=email, password=password)
    PageMembership.objects.create(page=page, user=user, role=role, is_viewer=(role == 'viewer'))
    page.log_action(request.user, f"Created user {username} and added as {role}")
    messages.success(request, f"User {username} created and added to the page as {role}.")
    return redirect('manage_members', page_pk=page_pk)