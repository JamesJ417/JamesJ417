// node render-posts.js <out-dir>   -> one 1080 x 1350 PNG per post
const { chromium } = require('playwright'), path = require('path'), fs = require('fs');
(async () => {
  const out = process.argv[2]; fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1080, height: 1350 } });
  await p.goto('file://' + path.join(__dirname, 'posts.html')); await p.evaluate(() => document.fonts.ready);
  for (const e of await p.$$('.p')) {
    const id = (await e.getAttribute('id')).slice(1);
    const over = await e.evaluate((n) => { const f = n.querySelector('.f').getBoundingClientRect().top; return [...n.children].filter((c) => !c.matches('.f,.bar') && (c.getBoundingClientRect().bottom > f - 10 || c.scrollWidth > c.clientWidth + 2)).length; });
    if (over) console.log('check overlap or overflow:', id);
    await e.screenshot({ path: path.join(out, id + '.png') });
  }
  await b.close();
})();
