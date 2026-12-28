# Business rules (from the owner of the shop)

- R1. A discount code is used at most once on an order. Asking for it again is an error the caller must see.
- R2. An order takes one discount code. A second, different code is refused with an error.
- R3. This service never changes money that was taken: no discount and no cancel on a paid order.
