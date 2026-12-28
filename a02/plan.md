# Plan

Goal: Refactor the package shop without changing behaviour: (1) rename the function calc to line_total and its parameters to price and quantity; (2) create shop/config.py holding TAX_RATE = 0.1 and CURRENCY = "USD"; (3) create shop/money.py with add_tax(amount) and format_money(amount) that use shop/config.py; (4) every other module uses these instead of repeating the tax factor or the currency text.

- [x] 1. `shop/config.py`: Create the file with two constants: `TAX_RATE = 0.1` and `CURRENCY = "USD"`.
- [x] 2. `shop/money.py`: Create the file with `from .config import CURRENCY, TAX_RATE` and two functions. `add_tax(amount)` returns `amount * (1 + TAX_RATE)` without rounding (`1 + 0.1 == 1.1` in Python, so results match the current ones). `format_money(amount)` returns `f"{amount:,.2f} {CURRENCY}"` and adds no tax.
- [x] 3. `shop/prices.py`: Rename `calc(p, q)` to `line_total(price, quantity)`, returning `price * quantity`. Do not keep a `calc` alias.
- [x] 4. `shop/cart.py`: Change the import to `from .prices import line_total` and use `line_total(i["price"], i["qty"])` in `subtotal`. The item dictionary key stays `"qty"`.
- [x] 5. `shop/invoice.py`: Add `from .money import add_tax, format_money` and keep the `subtotal` import. `total` returns `round(add_tax(subtotal(items)), 2)`. `format_total` returns `format_money(total(items))`.
- [x] 6. `shop/report.py`: Change the import to `from .prices import line_total` and add `from .money import add_tax, format_money`. `lines` returns `[f"{i['name']}: {format_money(add_tax(line_total(i['price'], i['qty'])))}" for i in items]`, with no extra rounding.

Status: completed | tokens: 16508
