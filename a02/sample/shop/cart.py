from .prices import calc


def subtotal(items):
    return sum(calc(i["price"], i["qty"]) for i in items)
