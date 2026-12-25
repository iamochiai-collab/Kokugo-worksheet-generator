// プリントの はみ出し・問題数・答えを しらべる
// node tools/test/layout.js [build/test.html]
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const file = 'file://' + path.resolve(process.argv[2] || 'build/test.html');
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1100, height: 1400 } });
  const bad = [];
  await page.goto(file);
  const grades = await page.evaluate(() => window.__T.BANKS.length);

  for (let g = 1; g <= grades; g++) {
    for (const kind of ['both', 'read', 'write', 'long']) {
      for (const level of [1, 2, 3]) {
        for (const seed of [1, 7, 23, 99]) {
          const r = await page.evaluate(([g, kind, level, seed]) => {
            const T = window.__T;
            if (kind === 'long' && !T.hasLong(g)) return null;
            const count = kind === 'write' ? 12 : 16;
            const opt = { grade: g, kind, level, count, seed, no: 1 };
            if (kind === 'long') [opt.nRead, opt.nWrite] = T.defaultCounts('long', g);
            const sheet = T.buildSheet(opt);
            const host = document.getElementById('sheets');
            host.innerHTML = T.sheetHtml(sheet, {}) + T.sheetHtml(sheet, { answer: true });
            document.body.dataset.view = 'sheet';
            for (const el of host.querySelectorAll('.sheet')) el.style.transform = '';
            T.fitOver(host);   // アプリと おなじ(1枚を こえたら 行の すきまを つめる)
            const mm = 96 / 25.4;
            const els = [...host.querySelectorAll('.sheet')];
            const over = els.map((el) => Math.round(el.scrollHeight / mm));
            const items = host.querySelectorAll('.sheet:first-child .item').length;
            const nos = [...host.querySelectorAll('.sheet:first-child .item .n')].map((e) => e.textContent);
            const reads = host.querySelectorAll('.sheet:first-child .q-read:not(.vq-list) .q-item').length;
            const vocab = host.querySelectorAll('.sheet:first-child .vocab .v, .sheet:first-child .vq-list .q-item').length;
            const answers = [...host.querySelectorAll('.sheet.answer .ans')].length;
            const empty = sheet.groups.some((grp) => grp.items.length === 0);
            const want = kind === 'long' ? opt.nRead + opt.nWrite : count;
            const wantQ = sheet.story ? sheet.story.questions.length : 0;
            const wantV = sheet.story ? sheet.story.vocab.length : 0;
            return { over, items, nos, answers, empty, reads, vocab, want, wantQ, wantV };
          }, [g, kind, level, seed]);
          if (!r) continue;
          const where = `学年${g} ${kind} ★${level} seed${seed}`;
          for (const h of r.over) if (h > 297) bad.push(`${where}: 紙から はみ出し ${h}mm`);
          if (r.items !== r.want) bad.push(`${where}: 問題が ${r.items} 問(${r.want} 問の はず)`);
          if (r.empty) bad.push(`${where}: 空の 大問が ある`);
          if (!r.answers) bad.push(`${where}: 答えが 出ていない`);
          if (kind === 'long') {
            if (r.reads !== r.wantQ) bad.push(`${where}: 長文の問いが ${r.reads} 問(${r.wantQ} 問の はず)`);
            if (r.vocab !== r.wantV) bad.push(`${where}: 言葉の意味が ${r.vocab} 問(${r.wantV} 問の はず)`);
          }
          const expect = Array.from({ length: r.items }, (_, i) => `(${i + 1})`);
          if (r.nos.join() !== expect.join()) bad.push(`${where}: 番号が ずれている -> ${r.nos.join(' ')}`);
        }
      }
    }
  }
  // 漢字の 読み書きの たて書き(svg):1枚に 入る 数の くみあわせ ぜんぶで、1ページに おさまり、問題が ぜんぶ 出るか
  const vbad = await page.evaluate(() => {
    const T = window.__T, out = [];
    for (let g = 1; g <= T.BANKS.length; g++) for (const tk of [false, true]) for (const big of [false, true]) for (const grow of [false, true]) {
      const lk = (tk ? 'tk' : 'normal') + (big ? 'L' : '');
      for (let nr = 0; nr <= 16; nr += 2) for (let nw = 0; nw <= 16; nw += 2) {
        if (!nr && !nw || !T.fits(lk, nr, nw, g)) continue;
        for (const level of [1, 2, 3]) for (const seed of [1, 7, 23, 99]) {
          const kind = nr && nw ? 'both' : nr ? 'read' : 'write';
          const sheet = T.buildSheet({ grade: g, kind, level, count: nr + nw, seed, no: 1, nRead: nr, nWrite: nw, tk, big });
          const L = T.ktLayout(sheet, grow), where = `たて書き 学年${g} 読み${nr} 書き${nw}${tk ? ' 大きい字' : ''}${big ? ' 大きいます' : ''} ★${level} seed${seed}`;
          const placed = L.pages.flat().reduce((a, e) => a + e.b.its.length, 0);
          if (placed !== nr + nw) out.push(`${where}: 問題が ${placed} 問(${nr + nw} 問の はず)`);
          // ふつうの 数(よこ書きの はじめの 数)は 1ページ。読みと 書きの 数が かたよる ときは 2ページまで
          const def = ((tk ? T.TK_DEFAULTS : T.DEFAULTS)[kind] || []).join() === [nr, nw].join();
          if (L.pages.length > (def ? 1 : 2)) out.push(`${where}: ${L.pages.length} ページに なった`);
          for (const p of L.pages) for (const e of p) {
            const bottom = e.y + (e.head ? 13 : e.cont ? 5 : 0) + e.b.h;
            if (bottom > 250.01) out.push(`${where}: 下に はみ出し ${bottom.toFixed(1)}mm`);
          }
          const html = T.ktSheetsHtml(sheet, { answer: true, grow }).join('');
          if (!html.includes('<svg')) out.push(`${where}: 紙が できない`);
        }
      }
    }
    return out;
  });
  bad.push(...vbad);
  await browser.close();
  if (bad.length) {
    console.log(`NG ${bad.length} 件`);
    for (const b of bad.slice(0, 40)) console.log(' -', b);
    process.exit(1);
  }
  console.log('OK すべての くみあわせで はみ出し・番号のずれは ありません');
})();
