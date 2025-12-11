from django import template
from apps.models import PageMembership

register = template.Library()

@register.simple_tag
def get_user_role(user, page):
    """
    Gets the role of a user for a specific page.
    Returns 'admin', 'creator', 'viewer', or None.
    """
    if not user.is_authenticated or not page:
        return None
    try:
        membership = PageMembership.objects.get(user=user, page=page)
        return membership.role
    except PageMembership.DoesNotExist:
        return None

@register.filter
def is_viewer(page, user):
    """
    A simple filter to check if the user is just a viewer for the page.
    Usage: {% if page|is_viewer:request.user %}
    """
    if not user.is_authenticated or not page:
        return True # Default to viewer if data is missing
    role = get_user_role(user, page)
    return role == 'viewer'


@register.filter
def is_creator(page, user):
    """
    A simple filter to check if the user is a creator for the page.
    Usage: {% if page|is_creator:request.user %}
    """
    if not user.is_authenticated or not page:
        return False
    role = get_user_role(user, page)
    return role == 'creator'