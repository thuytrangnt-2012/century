from playwright.sync_api import expect


def test_discount(page):
    page.click("#apply", timeout=1500)
    expect(page.locator("#price")).to_have_text("90", timeout=1500)
