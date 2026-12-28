"""A tiny web shop and five Playwright tests, each failing (or not) for a different reason.

The pages and the API are served by page.route, so nothing listens on a port.
Run alone:  python suite.py
"""
import inspect, json, time

from playwright.sync_api import expect, sync_playwright

PAGE = """<!doctype html><meta charset="utf-8"><title>Shop</title>
<h1>Shop</h1>
<button id="sign-in-btn" onclick="document.querySelector('#user').textContent='Signed in as demo'">Sign in</button>
<p id="user"></p>
<p>Price: <span id="price">100</span></p>
<button id="apply" onclick="applyDiscount()">Apply 10% code</button>
<ul id="products"></ul>
<p id="stock"></p>
<script>
  function applyDiscount() {
    const el = document.querySelector('#price');
    let price = Number(el.textContent) * 0.9;
    price = price * 0.9;
    el.textContent = Math.round(price);
  }
  fetch('/api/products').then(r => { if (!r.ok) throw new Error('GET /api/products -> ' + r.status); return r.json(); })
    .then(list => document.querySelector('#products').innerHTML = list.map(p => '<li>' + p + '</li>').join(''))
    .catch(e => console.error(e.message));
  fetch('/api/stock').then(r => r.json()).then(s => document.querySelector('#stock').textContent = 'In stock: ' + s.count);
</script>"""

ATTEMPTS = {}  # test name -> how many times it has run in this process


def test_login(page):
    page.click("#login-button", timeout=1500)
    expect(page.locator("#user")).to_have_text("Signed in as demo")


def test_discount(page):
    page.click("#apply")
    expect(page.locator("#price")).to_have_text("90", timeout=1500)


def test_products(page):
    expect(page.locator("#products li")).to_have_count(2, timeout=1500)


def test_stock(page):
    expect(page.locator("#stock")).to_have_text("In stock: 5", timeout=1500)


def test_title(page):
    expect(page.locator("h1")).to_have_text("Shop", timeout=1500)


TESTS = {f.__name__: f for f in (test_login, test_discount, test_products, test_stock, test_title)}


def run_test(browser, name):
    ATTEMPTS[name] = ATTEMPTS.get(name, 0) + 1
    context = browser.new_context()
    page = context.new_page()
    console, network = [], []

    def serve(route):
        path = route.request.url.split("shop.test", 1)[1]
        if path == "/":
            return route.fulfill(content_type="text/html", body=PAGE)
        if path == "/api/products":
            status = 500 if name == "test_products" else 200
            return route.fulfill(status=status, content_type="application/json",
                                 body=json.dumps(["Pen", "Book"] if status == 200 else {"error": "db unavailable"}))
        if path == "/api/stock":
            if name == "test_stock" and ATTEMPTS[name] == 1:
                return route.abort("timedout")
            return route.fulfill(content_type="application/json", body='{"count": 5}')
        return route.fulfill(status=404, body="")

    page.route("http://shop.test/**", serve)
    page.on("console", lambda m: console.append(f"{m.type}: {m.text}"))
    page.on("response", lambda r: network.append(f"{r.request.method} {r.url} -> {r.status}"))
    page.on("requestfailed", lambda r: network.append(f"{r.method} {r.url} -> FAILED {r.failure}"))
    result = {"test": name, "attempt": ATTEMPTS[name], "status": "passed", "error": ""}
    started = time.monotonic()
    try:
        page.goto("http://shop.test/", timeout=5000)
        TESTS[name](page)
    except Exception as error:  # a failing test is data for the agent, not a crash
        result.update(status="failed", error=str(error)[:1500])
    result["duration_ms"] = int((time.monotonic() - started) * 1000)
    result["console"], result["network"] = console, network
    result["page"] = page.locator("body").inner_html()[:2000]
    context.close()
    return result


def source_of(name):
    return inspect.getsource(TESTS[name])


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for test in TESTS:
            r = run_test(browser, test)
            print(f"{r['status']:6} {test} ({r['duration_ms']} ms) {r['error'].splitlines()[0] if r['error'] else ''}")
        browser.close()
