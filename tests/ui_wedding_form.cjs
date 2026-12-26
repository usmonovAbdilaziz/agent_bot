const { chromium } = require('playwright');
const fs = require('node:fs/promises');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const root = path.resolve(__dirname, '..');
const details = { groom: 'Farrux', bride: 'Nasiba', date: '12.11.2027', time: '17:00', address: 'Qamashi tumani, Shirinabonu to‘yxonasi' };
const image = execFileSync('python3', ['-c', 'import sys,json; from wedding import render_wedding; sys.stdout.buffer.write(render_wedding(json.loads(sys.argv[1]),"wedding_anor"))', JSON.stringify(details)], { cwd: root });
(async () => {
  const browser = await chromium.launch();
  try {
    for (const width of [280, 390, 1280]) for (const colorScheme of ['light', 'dark']) {
      const page = await browser.newPage({ viewport: { width, height: 844 }, colorScheme });
      const errors = []; const posts = []; let preview = true; let failOnce = true;
      page.on('pageerror', e => errors.push(e.message));
      await page.addInitScript(() => { window.opened = []; window.Telegram = { WebApp: { initData: 'fixture', ready(){}, expand(){}, close(){ window.closed_ = true; }, openLink: u => window.opened.push(u), openTelegramLink: u => window.opened.push(u) } }; });
      await page.route('https://telegram.org/**', r => r.fulfill({ contentType: 'application/javascript', body: '' }));
      await page.route('http://qadam.test/**', async route => {
        const url = new URL(route.request().url());
        if (route.request().method() === 'POST') {
          posts.push(route.request().postDataJSON());
          if (failOnce) { failOnce = false; return route.fulfill({ status: 400, json: { error: 'Kelajakdagi sanani kiriting.' } }); }
          return route.fulfill({ json: url.pathname.endsWith('/rsvp') ? { rsvp: { attending: 1, guests: 2 } } : { saved: true } });
        }
        if (url.pathname.endsWith('/wedding-image')) return route.fulfill({ contentType: 'image/png', body: image });
        if (url.pathname.startsWith('/api/')) return route.fulfill({ json: { id: 1, title: 'Farrux & Nasiba', type: 'wedding', design: 'wedding_anor', status: preview ? 'draft' : 'ready', preview, details: preview ? {} : details, rsvp: null, rsvp_closed: false, create_url: preview ? '' : 'https://t.me/test_bot?start=g_1' } });
        const file = url.pathname === '/' ? 'index.html' : path.basename(url.pathname);
        return route.fulfill({ contentType: file.endsWith('.js') ? 'application/javascript' : file.endsWith('.css') ? 'text/css' : 'text/html', body: await fs.readFile(path.join(root, 'web_minimal', file)) });
      });
      const fits = async () => assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
      await page.goto('http://qadam.test/?invite=1&form=1');
      await page.getByLabel('Kuyov ismi').fill('Farrux');
      await page.getByLabel('Kelin ismi').fill('Nasiba');
      await page.getByLabel('To‘y sanasi').fill('2027-11-12');
      await page.getByLabel('Boshlanish vaqti').fill('17:00');
      await page.getByLabel('To‘yxona nomi va manzil').fill(details.address);
      await fits();
      if (process.env.SHOTS && width === 390) await page.screenshot({ path: `${process.env.SHOTS}/form-${colorScheme}.png` });
      await page.getByRole('button', { name: 'Saqlash' }).click();
      await page.getByText('Kelajakdagi sanani kiriting.').waitFor();
      assert.equal(await page.getByLabel('Kuyov ismi').inputValue(), 'Farrux');
      await page.getByRole('button', { name: 'Saqlash' }).click();
      await page.getByRole('heading', { name: 'Saqlandi' }).waitFor();
      assert.deepEqual(posts[1], details);
      await page.waitForFunction(() => window.closed_);

      preview = false;
      await page.goto('http://qadam.test/?invite=1');
      await page.waitForFunction(() => document.querySelector('img')?.naturalWidth > 0);
      await page.getByRole('button', { name: 'Xaritada qidirish' }).click();
      await page.getByRole('button', { name: /bepul taklifnoma/ }).click();
      const opened = await page.evaluate(() => window.opened);
      assert.ok(opened[0].startsWith('https://yandex.uz/maps/?text=Qamashi') && opened[1].endsWith('start=g_1'));
      await page.getByRole('button', { name: 'Kelaman' }).click();
      await page.getByRole('button', { name: 'Mehmonni qo‘shish' }).click();
      await fits();
      if (process.env.SHOTS && width === 390) await page.screenshot({ path: `${process.env.SHOTS}/guest-${colorScheme}.png`, fullPage: true });
      await page.getByRole('button', { name: 'Javobni yuborish' }).click();
      await page.getByText('Javobingiz uchun rahmat!').waitFor();
      assert.deepEqual(posts[2], { attending: 1, guests: 2 });
      assert.deepEqual(errors, []);
      await page.close();
    }
    console.log('Wedding form, answer and own-invitation button: 280, 390, 1280px light/dark PASS');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
