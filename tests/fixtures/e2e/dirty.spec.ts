import { expect, test } from '@playwright/test';

test('dirty', async ({ page }) => {
  await page.goto('/', { waitUntil: 'networkidle' });
  await page.locator('//div[@id="menu"]/button').click();
  await page.locator('ul > li:nth-child(3)').click();
  await page.waitForTimeout(2000);
  await page.getByRole('button', { name: 'Save' }).click({ force: true });
  expect(await page.getByText('Saved').isVisible()).toBe(true);
  expect(page.getByText('Saved')).toBeVisible();
  await page.getByLabel('Password').fill('hunter22');
  await page.locator('.save-button').click();
});
