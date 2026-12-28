from .prices import calc


def lines(items):
    return [f"{i['name']}: {calc(i['price'], i['qty']) * 1.1:,.2f} USD" for i in items]
