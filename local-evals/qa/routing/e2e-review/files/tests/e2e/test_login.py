"""Browser tests for the login page."""
from playwright.sync_api import Page, expect


def test_login_shows_the_cart(page: Page):
    page.goto("http://127.0.0.1:8000/login")
    page.locator("#user").fill("demo")
    page.locator("#pw").fill("demo-password")
    page.locator("button").click()
    page.wait_for_timeout(2000)
    expect(page.locator(".cart")).to_be_visible()
