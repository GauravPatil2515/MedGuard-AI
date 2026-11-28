import { test, expect } from '@playwright/test';

/**
 * Offline / on-device edge mode: all /api calls are aborted so the app must
 * use its local encrypted store and rule-based fallback. This is the mode a
 * booth visitor sees when the Flask backend is not running.
 */
test.beforeEach(async ({ page }) => {
  // Keep on-device mode active after client-side navigation drops ?demo=1.
  await page.addInitScript(() => localStorage.setItem('mg_demo_mode', '1'));
  await page.route('**/api/**', (route) => route.abort());
});

async function signInIfNeeded(page) {
  await page.goto('/?demo=1');

  const quickDemo = page.getByRole('button', { name: /Sign in as Mrs\. Sumitra Kulkarni/i });
  if (await quickDemo.isVisible().catch(() => false)) {
    await quickDemo.click();
  } else if (await page.getByPlaceholder('you@example.com').isVisible().catch(() => false)) {
    // Auth screen with a changed Quick Demo button: use the normal form.
    await page.getByPlaceholder('you@example.com').fill('demo@medguard.ai');
    await page.getByPlaceholder('Enter password').fill('MedGuard2026!');
    await page.getByRole('button', { name: /^Sign In$/ }).click();
  }
  // If a session already exists the app goes straight to the dashboard.
  await expect(page.getByRole('button', { name: /Clinical Suite/i })).toBeVisible({ timeout: 25_000 });

  const english = page.getByRole('button', { name: 'English', exact: true });
  if (await english.isVisible().catch(() => false)) await english.click();
}

test('offline mode renders the app and never claims a live neural pass', async ({ page }) => {
  await signInIfNeeded(page);

  await expect(page.getByRole('heading', { name: "Today's Pills" })).toBeVisible();
  await expect(page.getByText(/Live Neural Forward Pass/i)).toHaveCount(0);

  // The provenance label that is only correct when the local rules were used.
  await page.getByRole('button', { name: /Clinical Suite/i }).click();
  await page.getByRole('button', { name: /Molecular Safety/i }).first().click();

  // In offline mode the view either shows the honest provenance badge or,
  // when no cached scores exist at all, an explicit unavailable state.
  await expect(
    page.getByText(/Offline Cached Mode/i)
      .or(page.getByText(/Data unavailable/i))
  ).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText(/Live Neural Forward Pass/i)).toHaveCount(0);
});
