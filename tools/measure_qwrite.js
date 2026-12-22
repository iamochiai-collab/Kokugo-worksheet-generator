// 文章読解の 問いを「書く(書きぬき・記述)」に した ときに、三択より どれだけ 高く なるかを 話ごとに はかる
//   node tools/measure_qwrite.js  → src/data/qwrite.json({ 話の id: ふえる mm })
//   漢字 ＋ 長文の プリントで、漢字の 数を きめる ときに 使う(文章だけの ときは 字の 大きさで 合わせるので 使わない)
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1100, height: 1400 } });
  await p.goto('file://' + path.resolve(process.argv[2] || 'build/test.html')); await p.evaluate(() => document.fonts.ready);
  const r = await p.evaluate(() => {
    const T = window.__T, host = document.getElementById('sheets'); document.body.dataset.view = 'sheet';
    const mm = 96 / 25.4; const add = {}; const conv = {}; const mx = {};
    for (let g = 1; g <= 7; g++) for (const furi of ['none', 'over', 'all']) {
      const cnt = T.storiesOf(g, 'all').length;
      for (let seed = 1; seed <= cnt; seed++) {
        const o = { grade: g, gStory: g, kind: 'long', level: 2, seed, no: 1, furi, genre: 'all', nRead: 0, nWrite: 0 };
        const hs = []; let id = '';
        for (const qmode of ['choice', 'write']) {
          const s = T.buildSheet(Object.assign({}, o, { qmode }));
          id = s.story.id;
          if (qmode === 'write' && furi === 'none') { const c = conv[g] = conv[g] || { nuki: 0, free: 0, keep: 0 }; for (const q of s.story.questions) if (q.cv) c[q.t]++; else if (!q.t) c.keep++; }
          for (const answer of [false, true]) {
            host.innerHTML = T.sheetHtml(s, { answer });
            const h = host.querySelector('.q-read').getBoundingClientRect().height / mm;
            hs.push(h);
          }
        }
        const d = Math.max(hs[2] - hs[0], hs[3] - hs[1]);
        const v = Math.max(0, Math.ceil(d * 2) / 2);
        add[id] = Math.max(add[id] || 0, v);
        mx[g] = Math.max(mx[g] || 0, v);
      }
    }
    return { add, conv, mx };
  });
  await b.close();
  const out = {};
  for (const k of Object.keys(r.add).sort()) if (r.add[k] > 0) out[k] = r.add[k];
  fs.writeFileSync('src/data/qwrite.json', JSON.stringify(out) + '\n');
  console.log('話', Object.keys(r.add).length, '・ふえる 話', Object.keys(out).length, '・学年ごとの いちばん 大きい ふえ方(mm)', JSON.stringify(r.mx));
  console.log('かえた 問い', JSON.stringify(r.conv));
})();
