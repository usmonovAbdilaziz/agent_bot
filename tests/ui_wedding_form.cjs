const { chromium } = require('playwright');
const fs = require('node:fs/promises');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const root = path.resolve(__dirname, '..');
const common = { date: '12.11.2027', time: '17:00', address: 'Qamashi tumani, Shirinabonu to‘yxonasi' };
const kinds = {
  wedding: { design: 'wedding_anor', own: { groom: 'Farrux', bride: 'Nasiba' }, labels: ['Kuyov ismi', 'Kelin ismi', 'To‘y sanasi', 'To‘yxona nomi va manzil'], fact: 'Farrux va Nasiba' },
  birthday: { design: 'birthday_balloons', own: { name: 'Madina', age: '7' }, labels: ['Tug‘ilgan kun egasining ismi', 'Necha yoshga to‘ladi', 'Bayram sanasi', 'Bayram o‘tadigan manzil'], fact: 'Madina' },
  sunnat: { design: 'sunnat_doppi', own: { name: 'Ali va Vali', host: 'Karimovlar oilasi' }, labels: ['Farzand ismi', 'Kim taklif qiladi', 'To‘y sanasi', 'To‘yxona nomi yoki manzil'], fact: 'Karimovlar oilasi' }
};
const render = (details, design) => execFileSync('python3', ['-c', 'import sys,json; from wedding import render_wedding; sys.stdout.buffer.write(render_wedding(json.loads(sys.argv[1]),sys.argv[2]))', JSON.stringify(details), design], { cwd: root });
(async () => {
  const browser = await chromium.launch();
  try {
    for (const [kind, { design, own, labels, fact }] of Object.entries(kinds)) {
    const details = { ...own, ...common };
    const stored = kind === 'wedding' ? details : { ...details, event: kind };
    const image = render(stored, design);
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
        if (url.pathname.startsWith('/api/')) return route.fulfill({ json: { id: 1, title: fact, type: 'wedding', design, status: preview ? 'draft' : 'ready', preview, details: preview ? (kind === 'wedding' ? {} : { event: kind }) : stored, rsvp: null, rsvp_closed: false, create_url: preview ? '' : 'https://t.me/test_bot?start=g_1' } });
        const file = url.pathname === '/' ? 'index.html' : path.basename(url.pathname);
        return route.fulfill({ contentType: file.endsWith('.js') ? 'application/javascript' : file.endsWith('.css') ? 'text/css' : 'text/html', body: await fs.readFile(path.join(root, 'web_minimal', file)) });
      });
      const fits = async () => assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
      await page.goto('http://qadam.test/?invite=1&form=1');
      await page.getByLabel(labels[0]).fill(Object.values(own)[0]);
      await page.getByLabel(labels[1]).fill(Object.values(own)[1]);
      await page.getByLabel(labels[2]).fill('2027-11-12');
      await page.getByLabel('Boshlanish vaqti').fill('17:00');
      await page.getByLabel(labels[3]).fill(details.address);
      await fits();
      if (process.env.SHOTS && width === 390) await page.screenshot({ path: `${process.env.SHOTS}/form-${kind}-${colorScheme}.png` });
      await page.getByRole('button', { name: 'Saqlash' }).click();
      await page.getByText('Kelajakdagi sanani kiriting.').waitFor();
      assert.equal(await page.getByLabel(labels[0]).inputValue(), Object.values(own)[0]);
      await page.getByRole('button', { name: 'Saqlash' }).click();
      await page.getByRole('heading', { name: 'Saqlandi' }).waitFor();
      assert.deepEqual(posts[1], details);
      await page.waitForFunction(() => window.closed_);

      preview = false;
      await page.goto('http://qadam.test/?invite=1');
      await page.waitForFunction(() => document.querySelector('img')?.naturalWidth > 0);
      await page.getByText(fact, { exact: true }).waitFor();
      await page.getByRole('button', { name: 'Xaritada qidirish' }).click();
      await page.getByRole('button', { name: /bepul taklifnoma/ }).click();
      const opened = await page.evaluate(() => window.opened);
      assert.ok(opened[0].startsWith('https://yandex.uz/maps/?text=Qamashi') && opened[1].endsWith('start=g_1'));
      await page.getByRole('button', { name: 'Kelaman' }).click();
      await page.getByRole('button', { name: 'Mehmonni qo‘shish' }).click();
      await fits();
      if (process.env.SHOTS && width === 390) await page.screenshot({ path: `${process.env.SHOTS}/guest-${kind}-${colorScheme}.png`, fullPage: true });
      await page.getByRole('button', { name: 'Javobni yuborish' }).click();
      await page.getByText('Javobingiz uchun rahmat!').waitFor();
      assert.deepEqual(posts[2], { attending: 1, guests: 2 });
      assert.deepEqual(errors, []);
      await page.close();
    }
    }
    console.log('Wedding, birthday and sunnat form, answer and own-invitation button: 280, 390, 1280px light/dark PASS');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
