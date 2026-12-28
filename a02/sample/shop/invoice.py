from .cart import subtotal


def total(items):
    return round(subtotal(items) * 1.1, 2)


def format_total(items):
    return f"{total(items):,.2f} USD"
