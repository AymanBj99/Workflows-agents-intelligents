from django import template

register = template.Library()

@register.filter
def days_between(start_date, end_date):
    """Returns the number of days between two dates (inclusive)."""
    if not start_date or not end_date:
        return ''
    return (end_date - start_date).days + 1