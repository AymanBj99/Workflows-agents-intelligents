# apps/permissions.py
from apps.models import PageMembership

def check_page_access(user, page, min_role='viewer'):
    """
    Checks if a user has the required role to access a page.

    Args:
        user: The user instance from the request.
        page: The SocialPage object to check access for.
        min_role (str): The minimum role required ('viewer', 'creator', 'admin').

    Returns:
        bool: True if the user has access, False otherwise.
    """
    if not user.is_authenticated or not page:
        return False

    # Superusers have access to everything
    if user.is_superuser:
        return True

    try:
        membership = PageMembership.objects.get(user=user, page=page)
        user_role = membership.role
    except PageMembership.DoesNotExist:
        return False

    # Define the hierarchy of roles
    role_hierarchy = {
        'viewer': 1,
        'creator': 2,
        'admin': 3
    }

    # Get the numeric value for the user's role and the required minimum role
    user_level = role_hierarchy.get(user_role, 0)
    required_level = role_hierarchy.get(min_role, 0)

    # User has access if their role level is greater than or equal to the required level
    return user_level >= required_level