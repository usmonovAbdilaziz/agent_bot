// Draws the text-free birthday and sunnat card backgrounds: node scripts/render_card_art.cjs
const { chromium } = require('playwright');
const path = require('node:path');
const range = n => Array.from({ length: n }, (_, i) => i);
const at = (x, y, k, r, body) => `<g transform="translate(${x} ${y}) rotate(${r}) scale(${k})">${body}</g>`;

const balloon = (x, y, k, r, color, shade) => at(x, y, k, r,
  `<path d="M0 62C-10 100 12 130 0 190" fill="none" stroke="#1f2a63" stroke-width="1.6"/><path d="M-7 66L0 54 7 66z" fill="${shade}"/><path d="M0 58C-34 40-46 14-46-8a46 48 0 0 1 92 0C46 14 34 40 0 58z" fill="${color}"/><path d="M22-49A46 48 0 0 1 46-8C46 14 34 40 0 58 24 26 38-10 22-49z" fill="${shade}"/><path d="M-30-14c2-14 9-21 19-25" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round"/>`);
const cloud = (x, y, k) => at(x, y, k, 0, `<path d="M-90 40a34 34 0 0 1 4-66 46 46 0 0 1 84-20 40 40 0 0 1 66 22 33 33 0 0 1 8 64z" fill="#fff"/>`);
const flags = ['#ff5a4f', '#ffc22e', '#2f49d1', '#19a37f'];
const balloons = `<rect width="360" height="640" fill="#bfe4ff"/>
  <path d="M-5 16Q180 88 365 16" fill="none" stroke="#1f2a63" stroke-width="2"/>
  ${range(11).map(i => { const t = (i + .5) / 11, x = -5 + 370 * t, y = 16 + 144 * t * (1 - t); return at(x, y, 1, (0.5 - t) * 40, `<path d="M-14 0H14L0 28z" fill="${flags[i % 4]}"/>`); }).join('')}
  ${cloud(20, 628, 1.15)}${cloud(330, 636, 1.2)}${cloud(180, 655, 1.3)}
  ${balloon(34, 455, .74, -8, '#ff5a4f', '#d93a35')}${balloon(326, 440, .8, 9, '#2f49d1', '#2035a3')}${balloon(12, 372, .58, -14, '#ffc22e', '#eca30f')}${balloon(350, 352, .56, 14, '#19a37f', '#0f8265')}${balloon(74, 512, .5, 3, '#2f49d1', '#2035a3')}${balloon(290, 512, .52, -4, '#ffc22e', '#eca30f')}
  ${cloud(70, 672, .95)}${cloud(292, 676, .95)}`;

const confetti = [[28,150],[62,214],[24,300],[40,392],[330,170],[300,226],[338,312],[318,400],[22,104],[338,108],[20,470],[342,480]];
const night = `<rect width="360" height="640" fill="#1c1a4a"/>
  ${[[-5,24,150],[150,24,365]].map(([a, y, b], s) => { const n = s ? 6 : 5, sag = 42;
    return `<path d="M${a} ${y}Q${(a + b) / 2} ${y + sag * 2} ${b} ${y}" fill="none" stroke="#6f6bb8" stroke-width="2"/>` + range(n).map(i => { const t = (i + .5) / n, x = a + (b - a) * t, yy = y + sag * 4 * t * (1 - t); return `<circle cx="${x}" cy="${yy + 11}" r="15" fill="#ffd257" opacity=".18"/><rect x="${x - 3}" y="${yy - 1}" width="6" height="6" fill="#6f6bb8"/><circle cx="${x}" cy="${yy + 11}" r="7" fill="#ffd257"/>`; }).join(''); }).join('')}
  ${confetti.map(([x, y], i) => at(x, y, 1, i * 47, i % 3 ? `<rect x="-3" y="-7" width="6" height="14" rx="2" fill="${['#ff6b8b', '#5fd4c4', '#ffd257'][i % 3]}"/>` : `<circle r="4.5" fill="#ff6b8b"/>`)).join('')}
  <ellipse cx="180" cy="628" rx="150" ry="16" fill="#12103a"/><path d="M52 612h256l-14 14H66z" fill="#5fd4c4"/>
  <rect x="78" y="548" width="204" height="64" rx="8" fill="#ff6b8b"/><path d="M78 556a8 8 0 0 1 8-8h188a8 8 0 0 1 8 8v14c0 14-22 14-22 0 0 16-24 16-24 0 0 20-26 20-26 0 0 14-24 14-24 0 0 20-26 20-26 0 0 14-26 14-26 0 0 18-28 18-28 0 0 12-28 12-28 0z" fill="#fff1e8"/>
  <rect x="116" y="502" width="128" height="46" rx="7" fill="#ffd257"/><path d="M116 509a7 7 0 0 1 7-7h114a7 7 0 0 1 7 7v8c0 12-18 12-18 0 0 14-22 14-22 0 0 12-22 12-22 0 0 16-24 16-24 0 0 12-22 12-22 0 0 12-20 12-20 0z" fill="#fff1e8"/>
  ${[146, 180, 214].map((x, i) => `<rect x="${x - 4}" y="472" width="8" height="30" fill="${['#5fd4c4', '#ff6b8b', '#5fd4c4'][i]}"/><circle cx="${x}" cy="461" r="17" fill="#ffd257" opacity=".22"/><path d="M${x} 446c8 10 8 22 0 24-8-2-8-14 0-24z" fill="#ffd257"/>`).join('')}
  ${[100, 140, 180, 220, 260].map(x => `<circle cx="${x}" cy="598" r="5" fill="#ffd257"/>`).join('')}`;

const pepper = (x, y, k, r, c = '#fff') => at(x, y, k, r, `<path d="M4 34C-24 30-30 2-14-16-4-28 14-32 22-22 10-22 6-14 12-2 20 14 18 30 4 34z" fill="none" stroke="${c}" stroke-width="4.5"/><path d="M0 22C-13 16-14 2-6-6-4 4 4 10 0 22z" fill="${c}"/><circle cx="24" cy="-28" r="4" fill="${c}"/>`);
const doppi = `<rect width="360" height="640" fill="#e4f3ea"/>
  <rect y="548" width="360" height="92" fill="#15191c"/><rect y="542" width="360" height="6" fill="#1c8a5b"/><rect y="552" width="360" height="2.5" fill="#fff"/>
  ${range(5).map(i => pepper(36 + i * 72, 596, .82, 0)).join('')}${range(6).map(i => at(i * 72, 596, 1, 45, '<rect x="-6" y="-6" width="12" height="12" fill="#1c8a5b"/><rect x="-2.5" y="-2.5" width="5" height="5" fill="#fff"/>')).join('')}
  <ellipse cx="180" cy="154" rx="106" ry="11" fill="#bcdcca"/>
  <path d="M84 112C92 50 138 28 180 20c42 8 88 30 96 92Q180 132 84 112z" fill="#15191c"/><path d="M180 20v100" stroke="#3a4248" stroke-width="2"/><path d="M180 20C150 44 134 76 130 112M180 20c30 24 46 56 50 92" fill="none" stroke="#3a4248" stroke-width="2"/>
  ${pepper(155, 86, .62, 8)}${pepper(205, 86, .62, 8)}${pepper(112, 90, .46, -4)}${pepper(248, 90, .46, 14)}
  <path d="M80 110Q180 128 280 110l-3 36Q180 166 83 146z" fill="#15191c"/><path d="M80 111Q180 129 280 111M83 145Q180 165 277 145" fill="none" stroke="#fff" stroke-width="2.2"/>
  ${range(9).map(i => { const t = (i + .5) / 9; return `<path transform="translate(${84 + 192 * t} ${128 + 37 * t * (1 - t) * 2})" d="M-8 8V0a8 8 0 0 1 16 0v8M0 8V1" fill="none" stroke="#fff" stroke-width="2.4"/>`; }).join('')}`;

const dome = (x, y, k, ribs = 7) => at(x, y, k, 0, `<rect x="-46" y="6" width="92" height="60" fill="#f4d3a4"/><rect x="-46" y="10" width="92" height="22" fill="#1b4f9c"/>${range(7).map(i => `<rect x="${-42 + i * 13}" y="15" width="7" height="12" transform="rotate(45 ${-38.5 + i * 13} 21)" fill="#ffe9c9"/>`).join('')}<path d="M-44 6C-60-34-30-70 0-96 30-70 60-34 44 6z" fill="#159aa8"/>${range(ribs).map(i => { const a = -36 + i * 72 / (ribs - 1); return `<path d="M${a} 6Q${a * 1.45} -46 0 -94" fill="none" stroke="#0d7684" stroke-width="3"/>`; }).join('')}<rect x="-48" y="2" width="96" height="6" fill="#0d7684"/><path d="M0-94v-22" stroke="#c98a1c" stroke-width="3"/><circle cy="-108" r="4" fill="#c98a1c"/>`);
const tower = (x, h) => `<path d="M${x - 13} 640L${x - 9} ${640 - h}h18l4 ${h}z" fill="#f4d3a4"/>${range(Math.floor(h / 30)).map(i => `<path d="M${x - 10} ${656 - h + i * 30}h20v9h-20z" fill="${i % 2 ? '#1b4f9c' : '#159aa8'}"/>`).join('')}<path d="M${x - 14} ${640 - h}h28l-4-9h-20z" fill="#1b4f9c"/><path d="M${x - 9} ${631 - h}a9 13 0 0 1 18 0z" fill="#159aa8"/>`;
const bird = (x, y, k) => at(x, y, k, 0, '<path d="M-16-6Q-6-10 0 2 6-10 16-6 7-4 0 8-7-4-16-6z" fill="#16356b"/>');
const domes = `<rect width="360" height="640" fill="#ffe0b8"/><circle cx="180" cy="196" r="164" fill="#ffecd0"/>
  ${bird(46, 66, .9)}${bird(78, 48, .6)}${bird(312, 78, .8)}${bird(286, 54, .5)}
  ${tower(28, 210)}${tower(332, 210)}${dome(92, 588, .82)}${dome(268, 588, .82)}
  <rect x="126" y="520" width="108" height="120" fill="#f4d3a4"/><rect x="126" y="520" width="108" height="120" fill="none" stroke="#1b4f9c" stroke-width="8"/>${range(4).map(i => `<rect x="${140 + i * 23}" y="531" width="10" height="10" transform="rotate(45 ${145 + i * 23} 536)" fill="#159aa8"/>`).join('')}<path d="M146 640v-46c0-22 18-32 34-42 16 10 34 20 34 42v46z" fill="#1b4f9c"/><path d="M156 640v-42c0-16 12-24 24-32 12 8 24 16 24 32v42z" fill="#16356b"/>`;

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 360, height: 640 }, deviceScaleFactor: 2 });
  for (const [name, art] of Object.entries({ 'birthday-balloons': balloons, 'birthday-night': night, 'sunnat-doppi': doppi, 'sunnat-domes': domes })) {
    await page.setContent(`<style>body{margin:0}svg{display:block}</style><svg width="360" height="640" viewBox="0 0 360 640">${art}</svg>`);
    await page.screenshot({ path: path.resolve(__dirname, '..', 'wedding_assets', `${name}.png`) });
  }
  await browser.close();
})();
