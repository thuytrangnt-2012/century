# API review: shop_api.py

Most serious first. These findings come from reading the code; none of the calls were run. Each example assumes a fresh `reset()`.

## 1. `create_order` accepts any quantity
```python
create_order({"bag": -5})               # total == -1000
create_order({"bag": 1, "pen": -20})    # total == 0, a free bag
create_order({"pen": 0.25})             # total == 2.5, though money is in whole units
```
**Fix:** require `type(q) is int and q > 0` for every quantity and raise `ValueError` otherwise, before an id is taken.

## 2. `apply_code` lets the same code be applied repeatedly
```python
o = create_order({"bag": 1})
for _ in range(8):
    apply_code(o["id"], "HALF")         # 100, 50, 25, 12, 6, 3, 1, 0
```
**Fix:** raise `ValueError` if `code in order["codes"]`. If only one code per order is intended, reject any second code.

## 3. `apply_code` changes paid and cancelled orders
```python
o = create_order({"bag": 1})
pay(o["id"])
apply_code(o["id"], "HALF")             # paid order's total drops from 200 to 100
```
The recorded total no longer matches what was due at payment.

**Fix:** raise `ValueError` unless `order["status"] == "new"`.

## 4. `cancel` works from any status
```python
o = create_order({"bag": 1})
pay(o["id"])
cancel(o["id"])                         # "cancelled"; the payment is no longer visible in status
cancel(o["id"])                         # succeeds again
```
**Fix:** allow cancelling only `"new"` orders. If paid orders may be cancelled, make that an explicit refund step or status (such as `"refunded"`), and reject repeat cancels.

## 5. Returned orders are the stored objects
```python
o = create_order({"bag": 1})
o["total"] = 0
o["status"] = "new"                     # can also be done after pay(), allowing a second payment
get_order(o["id"])["total"]             # 0
```
This affects `create_order`, `get_order`, `apply_code`, `pay` and `cancel`, and bypasses any checks added above.

**Fix:** return `copy.deepcopy(order)` from public functions, and use a private lookup internally for mutation.

## 6. An unknown order id raises a bare `KeyError`
```python
get_order(999)                          # KeyError: 999
pay("1")                                # KeyError: '1'
```
Other bad input raises `ValueError` with a message, so callers have to handle two kinds of error. This affects every function that takes `order_id`.

**Fix:** raise one documented error from the lookup, such as `ValueError(f"unknown order {order_id}")`, or a custom `OrderNotFound`.

## 7. `reset` reuses ids
```python
old = create_order({"pen": 1})["id"]
reset()
create_order({"bag": 1})
get_order(old)                          # returns the unrelated bag order
```
This matters only if `reset` is reachable outside tests.

**Fix:** document it as test-only, or do not restart the id counter.

## Questions to settle
- **Stacking different codes:** `SAVE10` and `HALF` can both be applied. If that is not intended, see the fix for item 2.
- **Rounding:** `//` rounds the total down after each code, in the customer's favour (a total of 5 with `SAVE10` becomes 4, not 4.5). Confirm this and document it.
- **Threads:** if calls can run concurrently, the check-then-write steps in `pay` and `apply_code` need a lock.
