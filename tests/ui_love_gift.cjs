const { chromium } = require('playwright');
const fs = require('node:fs/promises');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const shots = path.join(root, 'output/love-gift');

(async () => {
  await fs.mkdir(shots, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  try {
    for (const width of [280, 390, 1280]) {
      const page = await browser.newPage({ viewport: { width, height: 844 }, reducedMotion: 'reduce' });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      let locked = true, status = 'ready', preview = false, acceptCalls = 0, unlockCalls = 0;
      await page.addInitScript(() => {
        window.closedCount = 0;
        window.Telegram = { WebApp: { initData: 'fixture', ready() {}, expand() {}, close() { window.closedCount++; } } };
      });
      await page.route('https://telegram.org/**', route => route.fulfill({ contentType: 'application/javascript', body: '' }));
      const detail = () => ({ id: 1, type: 'fun', design: 'love_gift', title: 'Munis',
        description: locked ? '' : 'Siz bilan o‘tgan har bir kun — men uchun sovg‘a.\n\nOddiy suhbatlarimiz ham, birga kulgan onlarimiz ham qalbimda alohida joy olgan. Siz bilan hayot yanada iliq va chiroyli.\n\nBu kichik syurpriz sizga tabassum ulashsa, men uchun eng katta sovg‘a shu. Yaxshi ham borsiz.',
        media_kind: 'none', status, preview, details: { gift_locked: locked && !preview,
          gift_music_url: locked ? '' : 'https://open.spotify.com/track/example' } });
      await page.route('http://qadam.test/**', async route => {
        const url = new URL(route.request().url());
        if (url.pathname.endsWith('/unlock')) {
          unlockCalls++;
          if (route.request().postDataJSON().code !== '1402') return route.fulfill({ status: 400, json: { error: 'Kod mos kelmadi. Yana urinib ko‘ring.' } });
          locked = false;
          return route.fulfill({ json: detail() });
        }
        if (url.pathname.endsWith('/accept')) {
          acceptCalls++;
          if (acceptCalls === 1) return route.fulfill({ status: 502, json: { error: 'Aloqa uzildi. Qayta urinib ko‘ring.' } });
          status = 'accepted';
          return route.fulfill({ json: { accepted: true } });
        }
        if (url.pathname.startsWith('/api/')) return route.fulfill({ json: detail() });
        const file = url.pathname === '/' ? 'index.html' : path.basename(url.pathname);
        const type = { '.js': 'application/javascript', '.css': 'text/css', '.webp': 'image/webp', '.ttf': 'font/ttf' }[path.extname(file)] || 'text/html';
        return route.fulfill({ contentType: type, body: await fs.readFile(path.join(root, 'web_minimal', file)) });
      });
      const noOverflow = async () => assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `overflow at ${width}`);
      const screenshot = async name => {
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.screenshot({ path: path.join(shots, name), fullPage: true });
      };
      await page.goto('http://qadam.test/?invite=1');
      await page.locator('#gift-code').waitFor();
      await page.evaluate(() => document.fonts.ready);
      await noOverflow();
      if (width !== 280) await screenshot(`${width === 390 ? 'mobile' : 'desktop'}-code.png`);
      await page.locator('#gift-code').fill('0000');
      await page.getByRole('button', { name: 'Kodni tekshirish' }).click();
      await page.getByText('Kod mos kelmadi. Yana urinib ko‘ring.').waitFor();
      assert.equal(await page.locator('#gift-code').inputValue(), '');
      for (const digit of ['1','4','0','2']) await page.getByRole('button', { name: digit, exact: true }).click();
      await page.getByRole('button', { name: 'Kodni tekshirish' }).click();
      await page.locator('.yes').click();
      await page.getByText('Aloqa uzildi. Qayta urinib ko‘ring.').waitFor();
      assert.equal(await page.locator('.gift-selection').count(), 0);
      await page.locator('.yes').click();
      await page.locator('.gift-selection').waitFor();
      assert.equal(acceptCalls, 2);
      await noOverflow();
      if (width !== 280) await screenshot(`${width === 390 ? 'mobile' : 'desktop'}-gifts.png`);
      for (const [name, scene] of [['Maktubim', 'letter'], ['Bizning kuyimiz', 'music'], ['Sizga lolalar', 'flowers']]) {
        await page.getByRole('button', { name: new RegExp(name) }).click();
        await page.locator(`.gift-${scene}`).waitFor();
        if (scene === 'flowers') await page.waitForFunction(() => document.querySelector('.gift-flowers img')?.naturalWidth > 0);
        if (scene === 'music') assert.equal(await page.getByRole('link', { name: 'Musiqani ochish' }).getAttribute('href'), 'https://open.spotify.com/track/example');
        await noOverflow();
        if (width === 390) await screenshot(`mobile-${scene}.png`);
        await page.getByRole('button', { name: 'Sovg‘alarga qaytish' }).click();
      }
      await page.waitForTimeout(3_000);
      assert.equal(await page.evaluate(() => window.closedCount), 0);
      await page.reload();
      await page.locator('.gift-selection').waitFor();
      assert.equal(unlockCalls, 2);
      preview = true;
      status = 'draft';
      locked = false;
      await page.reload();
      await page.getByRole('button', { name: 'Sovg‘alarni ko‘rib chiqish' }).click();
      await page.locator('.gift-selection').waitFor();
      assert.equal(acceptCalls, 2, 'preview must not accept');
      assert.deepEqual(errors, []);
      await page.close();
    }
    console.log('Love gift: code/retry, server-confirmed gifts, letter/music/flowers, preview and accepted reload; no overflow at 280/390/1280px PASS');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
