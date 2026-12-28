# Proposal A

Priority: protect the shop's money and data. Refuse anything doubtful with a ValueError.

Only shop_api.py changes, with no new imports (the first version was rejected for importing copy; a small _copy helper replaces it). I have not run the tests; I checked them by reading, and expect all 21 to pass.

Open points, decided to protect money and data:
1. One discount code per order. A second code, the same or different, raises ValueError, so codes cannot be stacked.
2. Codes apply only to new orders. Paid and cancelled orders are refused.
3. Only new orders can be cancelled. Paid orders are refused because there is no refund step. Cancelling an already cancelled order also raises ValueError.
4. All returned orders are copies, so a caller cannot edit a stored total or status. A caller that relied on a returned dict updating itself must call get_order again.
5. Non-integer order ids (including True and 1.0), non-string codes and non-dict items raise ValueError. A missing integer id still raises KeyError.
6. Discounted totals round up. With the current prices and codes nothing needs rounding.

Not addressed: there is no locking for concurrent calls and no upper limit on quantity.
