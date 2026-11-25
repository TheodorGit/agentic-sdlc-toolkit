import os

from playwright.sync_api import Page, expect


def test_signed_in_user_sees_the_dashboard_heading(page: Page):
    page.goto("/login")
    page.get_by_label("Email").fill("user@example.com")
    page.get_by_label("Password").fill(os.environ["E2E_PASSWORD"])
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
    # a comment that mentions time.sleep( and force=True is ignored
