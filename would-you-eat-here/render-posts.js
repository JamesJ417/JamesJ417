// node render-posts.js <out-dir>   -> one 1080 x 1350 PNG per post
const { chromium } = require('playwright'), path = require('path'), fs = require('fs');
(async () => {
  const out = process.argv[2]; fs.mkdirSync(out, { recursive: true });
  // the site's logo with its navy parts turned white and its orange lightened, as the site does on navy
  const logo = fs.readFileSync(path.join(__dirname, '../film/assets/logo.svg'), 'utf8').replace(/#14335C/gi, '#ffffff').replace(/#CE501D/gi, '#ff9d73');
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1080, height: 1350 } });
  await p.goto('file://' + path.join(__dirname, 'posts.html'));
  await p.evaluate((l) => document.querySelectorAll('.logo').forEach((e) => { e.innerHTML = l; }), logo);
  await p.evaluate(() => document.fonts.ready);
  for (const e of await p.$$('.p')) {
    const id = (await e.getAttribute('id')).slice(1);
    const bad = await e.evaluate((n) => { const r = (q) => n.querySelector(q).getBoundingClientRect(), g = n.querySelector('.g > *').getBoundingClientRect();
      const wide = [...n.querySelectorAll('.big,.say,.g,.row div,.f')].some((c) => c.scrollWidth > c.clientWidth + 12); return [r('.say').bottom > g.top - 24 && 'words touch graphic', wide && 'too wide'].filter(Boolean).join(', '); });
    if (bad) console.log(id + ': ' + bad);
    await e.screenshot({ path: path.join(out, id + '.png') });
  }
  await b.close();
})();
