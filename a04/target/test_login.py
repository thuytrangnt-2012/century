from playwright.sync_api import expect


def test_login(page):
    page.click("#login-button", timeout=1500)
    expect(page.locator("#user")).to_have_text("Signed in as demo", timeout=1500)
