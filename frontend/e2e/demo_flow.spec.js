import { test, expect } from '@playwright/test';

const DEMO_EMAIL = 'demo@medguard.ai';
const DEMO_PASSWORD = 'MedGuard2026!';

// The jury demo runs from local/on-device data even when Flask is not up.
// localStorage keeps demo mode active across client-side route changes.
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('mg_demo_mode', '1'));
});

/**
 * Sign in through the real UI. The Quick Demo Access button uses the same
 * credentials as the login form; the form is a fallback in case the button
 * label changes. Login is intentionally exercised here (not token injection)
 * so the E2E suite covers the entry point a jury member actually uses.
 */
async function loginViaUI(page) {
  await page.goto('/login');

  const quickDemo = page.getByRole('button', { name: /Sign in as Mrs\. Sumitra Kulkarni/i });
  if (await quickDemo.isVisible().catch(() => false)) {
    await quickDemo.click();
  } else {
    await page.getByPlaceholder('you@example.com').fill(DEMO_EMAIL);
    await page.getByPlaceholder('Enter password').fill(DEMO_PASSWORD);
    await page.getByRole('button', { name: /^Sign In$/ }).click();
  }

  // LoginPage reloads the app after success; the header only exists when authed.
  await expect(page.getByRole('button', { name: /Clinical Suite/i })).toBeVisible({ timeout: 25_000 });

  // Headings are localized; English keeps the jury assertions deterministic.
  const english = page.getByRole('button', { name: 'English', exact: true });
  if (await english.isVisible().catch(() => false)) await english.click();
}

/**
 * The Safety screen has no dedicated top-level nav item. The supported in-app
 * path is Clinical Suite -> Molecular Safety -> "Back to DDI Safety". A direct
 * URL is kept only as a last resort so the rest of the flow still runs.
 */
async function navigateToSafety(page) {
  const suite = page.getByRole('button', { name: /Clinical Suite/i });
  if (await suite.isVisible().catch(() => false)) {
    try {
      await suite.click();
      const molecular = page.getByRole('button', { name: /Molecular Safety/i }).first();
      await molecular.click({ timeout: 5_000 });
      await page.getByRole('button', { name: /Back to DDI Safety/i }).click({ timeout: 10_000 });
      return;
    } catch {
      // Fall through to the direct route below.
    }
  }
  await page.goto('/safety');
}

async function backendReachable(request, baseURL) {
  try {
    const response = await request.get(`${baseURL}/api/health`, { timeout: 3_000 });
    if (!response.ok()) return false;
    const body = await response.json();
    return body?.status === 'healthy' && body?.mode !== 'on_device_edge';
  } catch {
    return false;
  }
}

test('jury flow: login, dashboard dose tap, and adherence update', async ({ page }) => {
  await loginViaUI(page);

  await expect(page.getByRole('heading', { name: "Today's Pills" })).toBeVisible();

  // aria-label ("Mark dose as taken now") wins over the visible CTA text.
  const takeButtons = page.getByRole('button', { name: /Mark dose as taken now/i });
  await expect(takeButtons.first()).toBeVisible();
  await expect(takeButtons.first()).toContainText('I HAVE TAKEN THIS PILL NOW');
  // Dose cards are the mg-card elements that contain a pending dose action.
  const doseCard = page.locator('.mg-card').filter({ has: takeButtons }).first();
  await expect(doseCard).toBeVisible();

  const progress = page.getByText(/\d+ of \d+ doses taken/i).first();
  await expect(progress).toBeVisible();
  const progressBefore = await progress.innerText();
  const pendingBefore = await takeButtons.count();
  const loggedBefore = await page.getByText('Dose Logged as Taken').count();

  await takeButtons.first().click();

  // One-tap logging replaces the action with the logged state immediately.
  await expect(takeButtons).toHaveCount(pendingBefore - 1);
  await expect(page.getByText('Dose Logged as Taken')).toHaveCount(loggedBefore + 1);
  await expect(progress).not.toHaveText(progressBefore);
});

test('jury flow: clinical suite reaches a Safety panel', async ({ page }) => {
  await loginViaUI(page);
  await navigateToSafety(page);

  await expect(page.getByRole('heading', { name: /Safety Warnings|Medication Safety/i })).toBeVisible();
  await expect(
    page.getByText(/Important Safety Alerts/i)
      .or(page.getByText(/All Clear — No Safety Concerns/i))
      .or(page.getByText(/Safety Check Results/i))
      .first(),
  ).toBeVisible();
});

test('jury flow: Family Caregiver panel renders', async ({ page }) => {
  await loginViaUI(page);

  await page.getByRole('button', { name: 'Family Caregiver' }).first().click();

  await expect(page.getByRole('heading', { name: 'Family Caregiver' })).toBeVisible();
  await expect(
    page.getByText(/Medication Adherence|Today's Activity|Primary Caregiver|All Medications On Track/i).first(),
  ).toBeVisible();
});

test('jury flow: audit ledger opens from the header and shows records (backend only)', async ({ page, baseURL, request }) => {
  test.skip(
    !(await backendReachable(request, baseURL)),
    'Backend API unreachable: the app is in offline/edge mode and has no server audit ledger.',
  );

  await loginViaUI(page);
  await page.getByRole('button', { name: /Clinical Suite/i }).click();
  await page.getByRole('button', { name: /21 CFR Part 11 Audit Ledger/i }).click();

  await expect(page.getByText('21 CFR Part 11 Cryptographic Audit Trail')).toBeVisible();
  await expect(page.getByRole('columnheader', { name: /SHA-256 Record Hash/i })).toBeVisible();
  await expect(page.locator('table tbody tr').first()).toBeVisible();
});

test('jury flow: landing page hero and interactive DDI sandbox', async ({ page }) => {
  await loginViaUI(page);

  // /landing is inside the authenticated clinical suite in this build.
  await page.goto('/landing');

  await expect(page.getByRole('heading', { name: /Know before the first dose/i })).toBeVisible();
  const sandbox = page.locator('#sandbox');
  await expect(sandbox).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Try the interaction check' })).toBeVisible();

  const amiodaronePreset = page.getByRole('button', { name: 'Warfarin + Amiodarone', exact: true });
  await amiodaronePreset.click();
  await expect(amiodaronePreset).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByText(/Amiodarone can make Warfarin work more strongly/i)).toBeVisible();
  await expect(page.getByText(/Keep your regular INR blood test appointments/i)).toBeVisible();

  // A second preset must swap in a different plain-language warning.
  await page.getByRole('button', { name: 'Warfarin + Combiflam', exact: true }).click();
  await expect(page.getByText(/Combiflam can irritate the stomach lining/i)).toBeVisible();
  await expect(page.getByText(/Do not take Combiflam for pain or fever/i)).toBeVisible();
  await expect(sandbox.locator('.landing-tag')).toContainText(/Do not take together|Needs close monitoring/i);
});
