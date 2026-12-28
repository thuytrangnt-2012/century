"""A small order service. Money is in whole units; orders live in memory."""
import itertools

PRICES = {"pen": 10, "book": 50, "bag": 200}
CODES = {"SAVE10": 10, "HALF": 50}

_orders = {}
_ids = itertools.count(1)


def reset():
    """Forget every order."""
    global _ids
    _orders.clear()
    _ids = itertools.count(1)


def create_order(items):
    """items: {name: quantity}. Returns the new order."""
    if not items:
        raise ValueError("an order needs at least one item")
    for name in items:
        if name not in PRICES:
            raise ValueError(f"unknown item {name}")
    for quantity in items.values():
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise ValueError(f"quantity must be a whole number above zero, got {quantity!r}")
    order = {"id": next(_ids), "items": dict(items), "status": "new", "codes": [],
             "total": sum(PRICES[n] * q for n, q in items.items())}
    _orders[order["id"]] = order
    return order


def get_order(order_id):
    return _orders[order_id]


def apply_code(order_id, code):
    """Take a percentage off the order total."""
    order = get_order(order_id)
    if code not in CODES:
        raise ValueError("unknown code")
    order["codes"].append(code)
    order["total"] = order["total"] * (100 - CODES[code]) // 100
    return order


def pay(order_id):
    order = get_order(order_id)
    if order["status"] != "new":
        raise ValueError("only a new order can be paid")
    order["status"] = "paid"
    return order


def cancel(order_id):
    order = get_order(order_id)
    order["status"] = "cancelled"
    return order
