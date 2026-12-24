// 名作を 読もう: ぜんぶの 場面が 1まいに 入るか・小さく なりすぎないか  node tools/test/meisaku.js
const { chromium } = require('playwright'); const path = require('path');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1300, height: 900 } });
  const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route(/^https?:/, (r) => r.abort());
  await p.goto('file://' + path.resolve('build/test.html')); await p.waitForTimeout(800);
  await p.evaluate(() => document.querySelectorAll('dialog[open]').forEach((d) => d.close()));
  const G = (process.argv[2] || '1,2,3,4,5,6,7').split(',').map(Number);
  for (const g of G) {
    const r = await p.evaluate((g) => {
      const $ = (id) => document.getElementById(id), T = window.__T, set = (id, v) => { $(id).value = v; $(id).dispatchEvent(new Event('change', { bubbles: true })); };
      document.querySelector(`.hg[data-grade="${g}"]`).click();
      document.querySelector('#home-kinds .kk-card[data-kind="meisaku"]').click();
      const works = [...$('f-mwork').options].map((o) => o.value), out = { n: 0, bad: [], min: { h: [9], v: [9] } };
      $('f-ans').checked = true;
      for (const w of works) {
        set('f-mwork', w);
        for (const [dir, furi, q, v] of [['v', 'over', 'choice', 'write'], ['v', 'all', 'write', 'write'], ['h', 'over', 'choice', 'write'], ['h', 'all', 'write', 'choice']]) {
          set('f-stdir', dir); set('f-furi', furi); set('f-qmode', q); if (g >= 3) set('f-vmode', v);
          $('btn-msall').click();
          for (const s of document.querySelectorAll('#sheets .sheet')) {
            out.n++;
            const nm = [w, s.querySelector('.ms-n').textContent, dir, furi, q].join(' ');
            s.style.transform = '';
            const box = s.querySelector('.lbody'), zm = s.querySelector('.st-zoom');
            const z = Number((box || zm).dataset.z), key = dir;
            if (z < out.min[key][0]) out.min[key] = [z, nm];
            const lim = (dir === 'v' ? 210 : 297) * 96 / 25.4 + 1.5;
            if (s.offsetHeight > lim) out.bad.push('高さ ' + nm + ' ' + s.offsetHeight);
            if (box && (box.scrollWidth > box.clientWidth + 1 || box.scrollHeight > box.clientHeight + 1)) out.bad.push('はみ出し ' + nm);
            if (/undefined|NaN/.test(s.textContent)) out.bad.push('文字 ' + nm);
            if (!s.querySelector('.reading-box').textContent.trim()) out.bad.push('空 ' + nm);
          }
        }
      }
      document.querySelector('#btn-home').click();
      return { n: out.n, bad: out.bad.length, ex: out.bad.slice(0, 8), min: out.min };
    }, g);
    console.log(g, JSON.stringify(r)); await p.waitForTimeout(200);
  }
  console.log('エラー', errs.slice(0, 5)); await b.close();
})();
