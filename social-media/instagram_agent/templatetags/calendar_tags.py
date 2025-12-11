# instagram_agent/templatetags/calendar_tags.py

from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """
    Permet d'accéder à une valeur de dictionnaire avec une clé variable dans les templates Django.
    Exemple d'utilisation : {{ my_dict|get_item:my_key }}
    """
    return dictionary.get(key)