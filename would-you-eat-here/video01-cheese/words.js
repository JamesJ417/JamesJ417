// node words.js <out-dir> <fps> <seconds> <times-json> <beat> [words.html]   -> transparent word layer, one PNG per frame, four pages at once
const { chromium } = require('playwright'), path = require('path'), fs = require('fs');
(async () => {
  const [out, fps, sec] = [process.argv[2], +process.argv[3], +process.argv[4]]; fs.mkdirSync(out, { recursive: true });
  const logo = fs.readFileSync(path.join(__dirname, '../../film/assets/logo.svg'), 'utf8').replace(/#14335C/gi, '#ffffff').replace(/#CE501D/gi, '#ff9d73');
  const b = await chromium.launch();
  await Promise.all([0, 1, 2, 3].map(async (w) => {
    const p = await b.newPage({ viewport: { width: 1080, height: 1920 } }); await p.goto('file://' + (process.argv[7] || path.join(__dirname, 'words.html')));
    await p.evaluate((l) => { document.getElementById('lg').innerHTML = l; return document.fonts.load('850 100px "Public Sans"'); }, logo); await p.evaluate(() => document.fonts.ready); await p.evaluate(([T, B]) => window.setTimes(T, B), [JSON.parse(process.argv[5]), +process.argv[6]]);
    for (let f = w; f < Math.round(fps * sec); f += 4) { await p.evaluate((t) => window.seek(t), f / fps); await p.screenshot({ path: path.join(out, String(f).padStart(4, '0') + '.png'), omitBackground: true }); }
  }));
  await b.close();
})();
