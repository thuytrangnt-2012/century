"""Four synthetic test logs, the same on every run. Each is mostly noise; two of them share one root cause."""
CASES = {
    "test_checkout": ("api_error", [
        "ERROR api POST /api/pay -> 500 PoolTimeout: db connection pool exhausted (size=5)",
        "FAIL  expect(#receipt).to_be_visible: element not found"]),
    "test_orders": ("api_error", [
        "ERROR api GET /api/orders -> 503 PoolTimeout: db connection pool exhausted (size=5)",
        "FAIL  expect(#orders li).to_have_count(3): actual 0"]),
    "test_login": ("locator_outdated", [
        "WARN  runner waiting for locator('#login-button') ... page has button#sign-in-btn \"Sign in\"",
        "FAIL  Page.click: Timeout 1500ms exceeded"]),
    "test_total": ("app_bug", [
        "ERROR console TypeError: Cannot read properties of undefined (reading 'qty') at cart.js:14",
        "FAIL  expect(#total).to_have_text('200'): actual 'NaN'"]),
}
DECOYS = {20: "ERROR console GET /favicon.ico -> 404 (ignored by the app)",
          60: "WARN  console DeprecationWarning: unload listeners are deprecated"}


def lines_of(test):
    lines = [f"INFO  step {i:03} GET /static/chunk-{i % 17}.js -> 200 in {20 + i * 7 % 90}ms" for i in range(150)]
    for position, text in DECOYS.items():
        lines[position] = text
    lines[97:99] = CASES[test][1]
    return lines
