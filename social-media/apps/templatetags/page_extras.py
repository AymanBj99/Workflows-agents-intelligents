from django import template
from django.db.models import Q

register = template.Library()

@register.filter
def role_for_user(page, user):
    """Return the role string for a given user on a page, or None."""
    if not page or not user or not user.is_authenticated:
        return None
    try:
        return page.get_user_role(user)
    except Exception:
        # fallback: try the memberships related_name directly
        try:
            return page.memberships.get(user=user).role
        except Exception:
            return None

@register.filter
def is_viewer(page, user):
    # Try to use the fast boolean flag on PageMembership if available
    if not page or not user or not user.is_authenticated:
        return False
    # Treat Django superusers and staff as non-viewers (full access)
    try:
        if getattr(user, 'is_superuser', False) or getattr(user, 'is_staff', False):
            return False
    except Exception:
        pass
    try:
        # use the related_name 'memberships' defined on PageMembership.page
        pm = page.memberships.get(user=user)
        return bool(getattr(pm, 'is_viewer', False))
    except Exception:
        # fallback: resolve role and compare
        role = role_for_user(page, user)
        return role == 'viewer'

@register.filter(name='get_role')
def get_role(page, user):
    """
    A template filter that returns the role of a user for a given page.
    Usage: {{ page|get_role:user }}
    """
    if hasattr(page, 'get_user_role'):
        return page.get_user_role(user)
    return None


@register.filter(name='get_item')
def get_item(dictionary, key):
    """
    A template filter to get an item from a dictionary.
    Usage: {{ my_dictionary|get_item:my_key }}
    """
    return dictionary.get(key)

@register.filter(name='split')
def split(value, key):
    """
    Splits a string by the given key.
    Usage: {{ "hello,world"|split:"," }}
    """
    return value.split(key)