# shop_api

A small order service. Money is in whole units. Orders live in memory only.

## Data

| Item | Price |
|---|---|
| `pen` | 10 |
| `book` | 50 |
| `bag` | 200 |

| Code | Percent off |
|---|---|
| `SAVE10` | 10 |
| `HALF` | 50 |

An order is a `dict`:

| Key | Meaning |
|---|---|
| `id` | `int`, starting at 1 |
| `items` | `{name: quantity}`, a copy of what was passed in |
| `status` | `"new"`, `"paid"` or `"cancelled"` |
| `codes` | list of applied codes, in order |
| `total` | the amount after any codes |

The functions return the stored order itself, not a copy. Changing the returned dict changes the stored order, and earlier references show later updates.

The examples below run in sequence, starting from a fresh import.

## `reset()`

Forgets every order and restarts ids at 1.

- **Arguments:** none.
- **Returns:** `None`.
- **Errors:** none.

```python
import shop_api

shop_api.reset()
```

## `create_order(items)`

Creates and stores an order with status `"new"`. The total is the sum of price × quantity.

- **Arguments:** `items`, a `dict` of `{name: quantity}`.
- **Returns:** the new order.
- **Errors:**
  - `ValueError` if `items` is empty or otherwise falsy (such as `None`).
  - `ValueError` if a name is not a known item.
  - Quantities are **not validated**. Zero, negative and fractional numbers are accepted, so the total can be zero, negative or a `float`.
  - A quantity that cannot be multiplied and summed (such as `"2"` or `None`) raises `TypeError`. No order is stored, but an id is used up.

```python
order = shop_api.create_order({"book": 1, "pen": 2})
# {'id': 1, 'items': {'book': 1, 'pen': 2}, 'status': 'new', 'codes': [], 'total': 70}
```

## `get_order(order_id)`

Looks up an order.

- **Arguments:** `order_id`, the order's id.
- **Returns:** the order.
- **Errors:** `KeyError` if there is no such order.

```python
shop_api.get_order(1)["total"]  # 70
```

## `apply_code(order_id, code)`

Takes a percentage off the current total, rounding the result down, and records the code.

- **Arguments:** `order_id`, the order's id; `code`, a discount code (case-sensitive).
- **Returns:** the updated order.
- **Errors:**
  - `KeyError` if there is no such order (checked first).
  - `ValueError` if the code is unknown.
- **Not checked:**
  - The same code can be applied repeatedly, and codes stack. Each one applies to the already reduced total.
  - The order's status is ignored, so the total of a paid or cancelled order can still be reduced.

```python
shop_api.apply_code(1, "SAVE10")["total"]  # 63
shop_api.apply_code(1, "HALF")["total"]    # 31 (31.5 rounded down)
```

## `pay(order_id)`

Marks a new order as paid. It only changes the status; no payment is processed.

- **Arguments:** `order_id`, the order's id.
- **Returns:** the updated order.
- **Errors:**
  - `KeyError` if there is no such order.
  - `ValueError` if the status is not `"new"`.

```python
shop_api.pay(1)["status"]  # 'paid'
```

## `cancel(order_id)`

Sets the status to `"cancelled"`.

- **Arguments:** `order_id`, the order's id.
- **Returns:** the updated order.
- **Errors:** `KeyError` if there is no such order.
- **Not checked:** any status can be cancelled, including `"paid"` (no refund is handled) and `"cancelled"`.

```python
shop_api.cancel(1)["status"]  # 'cancelled', although the order was paid
```
