# In apps/templatetags/page_extras.py

from django import template

register = template.Library()

# ... (your other filters like is_viewer might be here) ...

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