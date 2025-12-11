from functools import wraps
from django.shortcuts import get_object_or_404, redirect
from django.core.exceptions import PermissionDenied
from apps.models import SocialPage, PageMembership


def get_user_membership(user, page):
    try:
        return PageMembership.objects.get(user=user, page=page)
    except PageMembership.DoesNotExist:
        return None


def page_member_required(view_func):
    @wraps(view_func)
    def _wrapped(request, page_pk=None, *args, **kwargs):
        page = get_object_or_404(SocialPage, pk=page_pk)
        membership = get_user_membership(request.user, page)
        if not membership:
            raise PermissionDenied("You are not a member of this page.")
        request.page = page
        request.page_membership = membership
        return view_func(request, page_pk=page_pk, *args, **kwargs)
    return _wrapped


def role_required(min_role):
    # min_role is one of: 'viewer' < 'creator' < 'admin'
    order = {'viewer': 0, 'creator': 1, 'admin': 2}
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, page_pk=None, *args, **kwargs):
            page = get_object_or_404(SocialPage, pk=page_pk)
            membership = get_user_membership(request.user, page)
            if not membership:
                raise PermissionDenied(f"Requires role {min_role} on the page.")

            # Quick check: if the membership is explicitly marked as viewer and min_role > viewer, deny
            if getattr(membership, 'is_viewer', False) and order.get(min_role, 0) > order.get('viewer', 0):
                raise PermissionDenied(f"Requires role {min_role} on the page.")

            if order.get(membership.role, 0) < order.get(min_role, 0):
                raise PermissionDenied(f"Requires role {min_role} on the page.")
            request.page = page
            request.page_membership = membership
            return view_func(request, page_pk=page_pk, *args, **kwargs)
        return _wrapped
    return decorator


def user_has_nonviewer_membership(user):
    """Return True if the user has at least one PageMembership with role != 'viewer'."""
    try:
        # Superusers and staff bypass membership checks
        if getattr(user, 'is_superuser', False) or getattr(user, 'is_staff', False):
            return True
        return PageMembership.objects.filter(user=user).exclude(role='viewer').exists()
    except Exception:
        return False


def non_viewer_on_any_page_required(view_func):
    """
    Decorator for views that require a user to have a role other than 'viewer'
    on at least one of their pages, without needing a specific page_pk.
    """
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not user_has_nonviewer_membership(request.user):
            raise PermissionDenied("You must have 'creator' or 'admin' rights on at least one page to perform this action.")
        return view_func(request, *args, **kwargs)
    return _wrapped