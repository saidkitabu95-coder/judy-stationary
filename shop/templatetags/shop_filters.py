from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def tzs(value):
    """Format a numeric amount in Tanzanian Shillings, e.g. TSh 65,000."""
    if value is None or value == '':
        return 'TSh 0'
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return f'TSh {value}'
    rounded = int(amount.quantize(Decimal('1')))
    return f'TSh {rounded:,}'
