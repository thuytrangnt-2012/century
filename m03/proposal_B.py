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
    quantities = {}
    for name, quantity in items.items():
        # A whole float such as 2.0 is accepted and stored as 2.
        if isinstance(quantity, float) and quantity.is_integer():
            quantity = int(quantity)
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise ValueError(f"quantity must be a whole number above zero, got {quantity!r}")
        quantities[name] = quantity
    order = {"id": next(_ids), "items": quantities, "status": "new", "codes": [],
             "total": sum(PRICES[n] * q for n, q in quantities.items())}
    _orders[order["id"]] = order
    return order


def get_order(order_id):
    return _orders[order_id]


def apply_code(order_id, code):
    """Take a percentage off the order total.

    Case and surrounding spaces in the code are ignored. Repeating a code that
    is already on the order changes nothing, whatever the order's status.
    """
    order = get_order(order_id)
    if isinstance(code, str):
        code = code.strip().upper()
    if code not in CODES:
        raise ValueError("unknown code")
    if code in order["codes"]:
        return order
    if order["status"] != "new":
        raise ValueError("only a new order can take a code")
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
    """Cancel an unpaid order. Cancelling again changes nothing."""
    order = get_order(order_id)
    if order["status"] == "paid":
        raise ValueError("a paid order cannot be cancelled: there is no refund step")
    order["status"] = "cancelled"
    return order
