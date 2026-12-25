import { execFileSync, spawn, type ChildProcess } from 'node:child_process';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { expect, test, type Page } from '@playwright/test';

const command = process.env.TEL_EXTRACTION ?? 'tel-extraction';
const home = mkdtempSync(join(tmpdir(), 'tel-e2e-'));
const env = { ...process.env, TEL_EXTRACTION_HOME: join(home, 'home') };
let server: ChildProcess;
let url = '';
let exported = '';

test.beforeAll(async () => {
  const port = 8800 + test.info().workerIndex;
  server = spawn(command, ['serve', '--demo', '--no-browser', '--port', String(port)], { env });
  url = await new Promise((resolve, reject) => {
    server.stdout!.on('data', (chunk) => {
      const found = String(chunk).match(/http:\S+token=\S+/);
      if (found) resolve(found[0]);
    });
    server.on('error', reject);
    server.on('exit', (code) => reject(new Error(`server stopped: ${code}`)));
  });
  await expect.poll(() => fetch(url, { redirect: 'manual' }).then((r) => r.status, () => 0)).toBe(303);
  execFileSync(command, ['demo', '--out', join(home, 'site')], { env });
  exported = `file://${join(home, 'site', 'index.html')}`;
});
test.afterAll(() => {
  server.kill();
});

const SIZES = { phone: { width: 390, height: 780 }, tablet: { width: 820, height: 1000 }, laptop: { width: 1360, height: 820 } };

function watch(page: Page): string[] {
  const problems: string[] = [];
  page.on('pageerror', (e) => problems.push(e.message));
  page.on('console', (m) => ['error', 'warning'].includes(m.type()) && problems.push(m.text()));
  return problems;
}
const noSideScroll = async (page: Page) =>
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
const count = (page: Page) => page.locator('main header p[role=status]');

for (const [name, viewport] of Object.entries(SIZES)) {
  for (const mode of ['app', 'exported page'] as const) {
    test.describe(`${mode} on a ${name}`, () => {
      test.use({ viewport });

      test('reads, searches, filters and shows photos', async ({ page }) => {
        const problems = watch(page);
        await page.goto(mode === 'app' ? url : exported);
        await expect(page.locator('article').first()).toBeVisible();
        await expect(count(page)).toContainText('۴۵۴');
        // opens at the newest message
        await expect(page.locator('article').last()).toBeInViewport();
        await noSideScroll(page);

        await page.getByRole('searchbox', { name: 'جستجو در پیام‌ها' }).fill('تلسكوپ');
        await expect(count(page)).toContainText('پیدا شد');
        await expect(page.locator('article .mark').first()).toBeVisible();
        await page.getByRole('searchbox', { name: 'جستجو در پیام‌ها' }).fill('چیزی‌که‌نیست');
        await expect(page.getByText('پیامی پیدا نشد')).toBeVisible();
        await page.getByRole('searchbox', { name: 'جستجو در پیام‌ها' }).fill('');

        await page.getByRole('group', { name: 'نوع پیام' }).getByRole('button', { name: 'عکس' }).click();
        await expect(count(page)).toContainText('۴۶');
        await page.locator('article .album button').last().click();
        const viewer = page.getByRole('dialog', { name: 'نمایش تمام‌صفحه' });
        await expect(viewer.locator('img')).toBeVisible();
        await page.keyboard.press('ArrowRight');
        await page.keyboard.press('Escape');
        await expect(viewer).toBeHidden();
        await noSideScroll(page);
        expect(problems).toEqual([]);
      });

      test('has a month list, a gallery and statistics', async ({ page }) => {
        const problems = watch(page);
        await page.goto(mode === 'app' ? url : exported);
        await expect(page.locator('article').first()).toBeVisible();
        const months = page.getByRole('navigation', { name: 'ماه‌ها' });
        if (name !== 'laptop') await page.getByRole('button', { name: 'ماه‌ها', exact: true }).click();
        await months.getByRole('button').first().click();
        await expect(page.locator('article').first()).toContainText('امشب ماه');
        await expect(page.locator('article').first()).toBeInViewport();

        if (name === 'phone') await page.getByRole('navigation', { name: 'بخش‌ها' }).getByRole('button', { name: 'گالری' }).click();
        else await page.evaluate(() => (location.hash = 'gallery'));
        await expect(page.getByText('عکس و ویدیو', { exact: false }).first()).toBeVisible();
        await expect(page.locator('main img').first()).toBeVisible();
        await noSideScroll(page);

        await page.evaluate(() => (location.hash = 'stats'));
        await expect(page.getByRole('heading', { name: 'پیام در هر ماه' })).toBeVisible();
        await page.getByRole('button', { name: 'جدول' }).click();
        await expect(page.getByRole('table')).toBeVisible();
        await noSideScroll(page);
        expect(problems).toEqual([]);
      });
    });
  }
}

test('marks, notes, replies and the theme', async ({ page }) => {
  const problems = watch(page);
  await page.goto(url);
  await page.getByRole('searchbox', { name: 'جستجو در پیام‌ها' }).fill('کارگاه ساخت');
  const card = page.locator('article').last();
  await expect(card).toContainText('کارگاه');
  await card.getByRole('button', { name: 'یادداشت و برچسب' }).click();
  await page.getByRole('textbox', { name: 'یادداشت' }).fill('یادم بماند');
  await page.getByLabel('برچسب‌ها').fill('کارگاه، مهم');
  await page.getByRole('button', { name: 'ذخیره‌ی نشان' }).click();
  await expect(page.locator('article').last()).toContainText('یادم بماند');

  await page.evaluate(() => (location.hash = 'marks'));
  await expect(page.getByRole('group', { name: 'برچسب' }).getByRole('button', { name: 'مهم' })).toBeVisible();
  await page.getByRole('group', { name: 'برچسب' }).getByRole('button', { name: 'مهم' }).click();
  await expect(count(page)).toContainText('۱ پیام');

  await page.evaluate(() => (location.hash = 'feed'));
  await page.getByRole('searchbox', { name: 'جستجو در پیام‌ها' }).fill('چون ستاره برای ما');
  await page.locator('article').last().getByRole('button', { name: /در پاسخ به/ }).click();
  await expect(page.locator('article.found')).toContainText('چرا ستاره‌ها');

  await page.getByRole('button', { name: /پوسته/ }).click();
  await page.getByRole('button', { name: /پوسته/ }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  expect(problems).toEqual([]);
});

test('adding a note keeps the reader where they were', async ({ page }) => {
  await page.goto(url);
  await page.getByRole('button', { name: /رصدخانه‌ی محله/ }).first().click();
  await expect(page.locator('article').first()).toBeVisible();
  await page.getByRole('navigation', { name: 'ماه‌ها' }).getByRole('button').nth(2).click();
  await page.waitForTimeout(500);
  // the month jumped to starts at the top of the view; older messages wait above it
  const shown = await page.locator('article').evaluateAll((all) => {
    const top = all[0].parentElement!.parentElement!.getBoundingClientRect().top;
    return all.find((a) => a.getBoundingClientRect().top >= top - 5)!.getAttribute('data-ids');
  });
  const card = page.locator(`article[data-ids="${shown}"]`);
  await expect(card).toBeInViewport();
  const id = shown;
  await card.getByRole('button', { name: 'یادداشت و برچسب' }).click();
  await page.getByRole('textbox', { name: 'یادداشت' }).fill('همین‌جا');
  await page.getByRole('button', { name: 'ذخیره‌ی نشان' }).click();
  const same = page.locator(`article[data-ids="${id}"]`);
  await expect(same).toContainText('همین‌جا');
  await page.waitForTimeout(500);
  await expect(same).toBeInViewport();
});
