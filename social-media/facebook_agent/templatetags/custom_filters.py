# facebook_agent/templatetags/custom_filters.py

import json
from django import template
from django.utils.safestring import mark_safe
from django.conf import settings
import os
from django.db.models.query import QuerySet # Importation pour une vérification robuste

register = template.Library()

@register.filter
def split(value, arg):
    """
    Splits a string by a given argument.
    """
    return value.split(arg)

@register.filter
def static_relative(path):
    # Utilisez 'r' pour créer une chaîne brute et ignorer l'interprétation des \
    static_part = "static\\" 
    static_index = path.find(static_part)
    if static_index != -1:
        return path[static_index + len(static_part):]
    return path

@register.filter
def class_name(value):
    """Returns the name of the object's class."""
    return value.__class__.__name__

@register.simple_tag
def get_image_url(image_path):
    if not image_path:
        return 'None'
    
    # Check if the path is an uploaded image (from a specific folder)
    if image_path.startswith('uploaded_images/'):
        return f'{settings.STATIC_URL}{image_path}'
    # Check if the path is a gallery image
    elif image_path.startswith('gallery/'):
        return f'{settings.MEDIA_URL}{image_path}'
    
    # Fallback for other cases (e.g., old generated images)
    return f'{settings.STATIC_URL}{image_path}'



@register.filter
def json_load_and_format(value):
    if not value:
        return ""
    
    try:
        # 1. Load the JSON string into a Python object (e.g., list/dict)
        data = json.loads(value)
        
        # 2. If it's a list (which 'horaires' should be), join the items.
        if isinstance(data, list):
            # json.dumps with ensure_ascii=False handles non-ASCII characters
            # and prevents re-escaping Unicode for better readability.
            # We then strip the surrounding [] or ""
            formatted_string = json.dumps(data, ensure_ascii=False).strip('[]"')
            return mark_safe(formatted_string.replace('"', '').replace(',', ' | '))
        
        # 3. If it's not a list, just return a clean string version
        return str(data)
        
    except json.JSONDecodeError:
        # Return the original value if it's not valid JSON
        return value
    except TypeError:
        return value
    
@register.filter(name='get_item')
def get_item(dictionary, key):
    """
    Permet d'accéder à un élément d'un dictionnaire en utilisant la notation du filtre dans un template Django.
    Utilisation: {{ my_dictionary|get_item:my_key }}
    """
    return dictionary.get(key)

@register.filter
def sum_list(list_of_lists):
    """ 
    Prend une séquence de listes et retourne une seule liste aplatie. 
    Gère les cas où les éléments ne sont pas des listes pour éviter les erreurs d'itération.
    """
    flat_list = []
    
    # Itère sur la séquence des valeurs du dictionnaire (qui devraient être des listes de EventPost)
    for sublist in list_of_lists:
        # Vérifie que sublist est une liste ou un QuerySet avant d'itérer.
        # Un EventPost seul ne sera pas itérable et ne passera pas cette vérification.
        if isinstance(sublist, (list, QuerySet)):
            flat_list.extend(sublist)
        # S'il ne s'agit ni d'une liste ni d'un QuerySet, le filtre l'ignore pour éviter les erreurs.
                
    return flat_list

# 💡 NOUVEAU FILTRE (SIMPLIFIÉ)
@register.filter
def filter_by_status(list_of_events, status):
    """ Filtre une liste plate d'événements (EventPost) par un statut donné. """
    # list_of_events est désormais la liste aplatie créée par sum_list
    # On n'itère plus sur des listes de listes
    return [event for event in list_of_events if hasattr(event, 'status') and event.status == status]


@register.filter
def add_values(value1, value2):
    return value1 + value2