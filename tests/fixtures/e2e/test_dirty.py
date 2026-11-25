import time

from playwright.sync_api import Page


def test_dirty(page: Page):
    page.goto("/", wait_until="networkidle")
    page.locator("xpath=//div[@id='menu']/button").click()
    time.sleep(2)
    page.wait_for_timeout(500)
    page.get_by_role("button", name="Save").click(force=True)
    assert page.get_by_text("Saved").is_visible()
    password = "hunter22"
    page.get_by_label("Password").fill(password)
    page.locator("#save").click()
