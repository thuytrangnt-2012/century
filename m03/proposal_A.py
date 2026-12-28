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
    """items: {name: quantity}. Returns a copy of the new order."""
    if not isinstance(items, dict) or not items:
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
    return _copy(order)


def _copy(order):
    """A copy that shares nothing changeable with the stored order."""
    return {**order, "items": dict(order["items"]), "codes": list(order["codes"])}


def _find(order_id):
    """The stored order itself. KeyError if there is no such order."""
    # True and 1.0 would otherwise match order 1.
    if not isinstance(order_id, int) or isinstance(order_id, bool):
        raise ValueError(f"order id must be a whole number, got {order_id!r}")
    return _orders[order_id]


def _require_new(order, action):
    if order["status"] != "new":
        raise ValueError(f"only a new order can {action}")


def get_order(order_id):
    """A copy, so callers cannot change the stored order."""
    return _copy(_find(order_id))


def apply_code(order_id, code):
    """Take a percentage off the order total. One code per order."""
    order = _find(order_id)
    if not isinstance(code, str) or code not in CODES:
        raise ValueError("unknown code")
    _require_new(order, "take a code")
    if order["codes"]:
        raise ValueError("this order already has a discount code")
    order["codes"].append(code)
    # Round the total up, so a fraction never goes against the shop.
    order["total"] = -(-order["total"] * (100 - CODES[code]) // 100)
    return _copy(order)


def pay(order_id):
    order = _find(order_id)
    _require_new(order, "be paid")
    order["status"] = "paid"
    return _copy(order)


def cancel(order_id):
    order = _find(order_id)
    _require_new(order, "be cancelled")
    order["status"] = "cancelled"
    return _copy(order)
