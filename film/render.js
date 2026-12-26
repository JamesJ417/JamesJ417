// Render frames of film.html with headless Chromium.
//   node render.js still 2.5 9.3 out/stills            a few full-preview stills (seconds)
//   node render.js frames <worker> <workers> work     every frame of every track, split across workers
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const here = __dirname;
const assets = {
  map: fs.readFileSync(path.join(here, 'assets/map.svg'), 'utf8'),
  scene: fs.readFileSync(path.join(here, 'assets/scene.svg'), 'utf8'),
  logo: fs.readFileSync(path.join(here, 'assets/logo.svg'), 'utf8'),
};

async function open(scale = 1) {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: scale });
  await page.goto('file://' + path.join(here, 'film.html'));
  await page.evaluate((a) => window.init(a), assets);
  return { browser, page };
}

(async () => {
  const mode = process.argv[2];
  if (mode === 'still') {
    const out = process.argv[process.argv.length - 1];
    fs.mkdirSync(out, { recursive: true });
    const { browser, page } = await open();
    for (const s of process.argv.slice(3, -1)) {
      await page.evaluate((t) => window.seek(t, 'full'), parseFloat(s));
      await page.screenshot({ path: path.join(out, `t${parseFloat(s).toFixed(2)}.png`) });
    }
    await browser.close();
    return;
  }
  const worker = parseInt(process.argv[3], 10), workers = parseInt(process.argv[4], 10), out = process.argv[5];
  const { browser, page } = await open();
  const film = await page.evaluate(() => window.FILM);
  const total = Math.round(film.DURATION * film.FPS);
  for (const d of ['A', 'B', 'H']) fs.mkdirSync(path.join(out, d), { recursive: true });
  const name = (f) => String(f).padStart(5, '0') + '.png';
  for (let f = worker; f < total; f += workers) {
    const t = f / film.FPS;
    // Inside a composited cut the plates and the headline are rendered apart.
    const cut = film.CUTS.find((c) => c.dur > 0 && f >= Math.round(c.t * film.FPS) && f < Math.round((c.t + c.dur) * film.FPS));
    if (!cut) {
      await page.evaluate((t) => window.seek(t, 'full'), t);
      await page.screenshot({ path: path.join(out, 'A', name(f)) });
      continue;
    }
    for (const track of ['A', 'B']) {
      await page.evaluate(([t, k]) => window.seek(t, k), [t, track]);
      await page.screenshot({ path: path.join(out, track, name(f)) });
    }
    await page.evaluate((t) => window.seek(t, 'H'), t);
    await page.screenshot({ path: path.join(out, 'H', name(f)), omitBackground: true });
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
