// Render frames of an episode's film.html with headless Chromium.
//   node render.js <episode-dir> still 2.5 9.3 <out-dir>        full-preview stills at chosen seconds
//   node render.js <episode-dir> frames <worker> <workers> <work-dir>
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const ep = path.resolve(process.argv[2]), mode = process.argv[3];
  const browser = await chromium.launch();
  let page = await browser.newPage();
  await page.goto('file://' + path.join(ep, 'film.html'));
  const film = await page.evaluate(() => window.FILM);
  await page.close();
  page = await browser.newPage({ viewport: { width: film.W, height: film.H }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(ep, 'film.html'));
  await page.evaluate(() => window.init());
  if (mode === 'still') {
    const out = process.argv[process.argv.length - 1];
    fs.mkdirSync(out, { recursive: true });
    for (const s of process.argv.slice(4, -1)) {
      await page.evaluate((t) => window.seek(t, 'full'), parseFloat(s));
      await page.screenshot({ path: path.join(out, 't' + parseFloat(s).toFixed(2).padStart(5, '0') + '.png') });
    }
  } else {
    const worker = parseInt(process.argv[4], 10), workers = parseInt(process.argv[5], 10), out = process.argv[6];
    const total = Math.round(film.DURATION * film.FPS);
    for (const d of ['A', 'B', 'H']) fs.mkdirSync(path.join(out, d), { recursive: true });
    const name = (f) => String(f).padStart(5, '0') + '.png';
    for (let f = worker; f < total; f += workers) {
      const t = f / film.FPS;
      const cut = film.CUTS.find((c) => c.dur > 0 && f >= Math.round(c.t * film.FPS) && f < Math.round((c.t + c.dur) * film.FPS));
      if (!cut) { await page.evaluate((t) => window.seek(t, 'full'), t); await page.screenshot({ path: path.join(out, 'A', name(f)) }); continue; }
      for (const track of ['A', 'B']) { await page.evaluate(([t, k]) => window.seek(t, k), [t, track]); await page.screenshot({ path: path.join(out, track, name(f)) }); }
      await page.evaluate((t) => window.seek(t, 'H'), t);
      await page.screenshot({ path: path.join(out, 'H', name(f)), omitBackground: true });
    }
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
