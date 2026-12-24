// ようじの プリントを ぜんぶ 作って、A4 1枚に 入るか・ことば あそびの 答えが 正しいかを しらべる
//   node tools/test/youji.js
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1100, height: 1400 } });
  await p.goto('file://' + path.resolve(process.argv[2] || 'build/test.html'));
  await p.evaluate(() => document.fonts.ready);
  const res = await p.evaluate(() => {
    const T = window.__T;
    const host = document.getElementById('sheets');
    document.body.dataset.view = 'sheet';
    const mm = 96 / 25.4;
    const bad = [];
    let n = 0, maxH = 0, worst = '';
    const words = new Set(T.YPOOL.map((x) => x.w));
    const SMALL = { 'ゃ': 'や', 'ゅ': 'ゆ', 'ょ': 'よ', 'っ': 'つ' };
    const last = (w) => SMALL[w[w.length - 1]] || w[w.length - 1];
    const jobs = [];
    T.YD.hira.forEach((_, i) => jobs.push({ ykind: 'hira', yrow: String(i), seed: 1 }));
    T.YD.kata.forEach((_, i) => jobs.push({ ykind: 'kata', yrow: String(i), seed: 1 }));
    T.YD.themes.forEach((_, i) => { for (const ywn of [7, 6, 5, 4, 3]) jobs.push({ ykind: 'word', ytheme: String(i), ywn, seed: 1 }); });
    for (const yscript of ['hira', 'kata'])
      for (const ycat of ['all', ...new Set(T.YD.pics[yscript].map((x) => x.cat))])
        for (const yhint of ['first', 'all', 'none'])
          for (let seed = 1; seed <= 6; seed++) jobs.push({ ykind: 'pic', yscript, ycat, yhint, seed });
    for (const yplay of ['shiri', 'search', 'miss', 'sort'])
      for (let seed = 1; seed <= 60; seed++) jobs.push({ ykind: 'play', yplay, seed });
    // 特別支援の だんかいで つかう せん・むすぶ・なまえ
    for (const ystep of [1, 2, 3]) for (let seed = 1; seed <= 12; seed++) jobs.push({ ykind: 'line', ystep, seed });
    for (const ymatch of ['same', 'word', 'kata']) for (const ystep of [1, 2, 3]) for (let seed = 1; seed <= 20; seed++)
      jobs.push({ ykind: 'match', ymatch, ystep, seed });
    for (const yname of ['', 'やまだ はな', 'たろう', 'すずき いちろう', 'ヤマダ ハナコ', 'あ']) jobs.push({ ykind: 'name', yname, seed: 1 });
    for (const ylimit of [1, 5, 10]) jobs.push({ ykind: 'hira', yrow: 'auto', ylimit, seed: 3 });
    // 線の 種類・かどの 点・線で なぞる・書き順
    for (const ylstyle of ['dash', 'dashf', 'dot', 'gray', 'grayb', 'solid']) for (const ystep of [1, 2, 3])
      jobs.push({ ykind: 'line', ystep, ylstyle, ycorner: true, seed: 2 });
    for (const yk of ['hira', 'kata']) T.YD[yk].forEach((_, i) => {
      jobs.push({ ykind: yk, yrow: String(i), ytrace: 'order', ylstyle: 'none', seed: 1 });
      jobs.push({ ykind: yk, yrow: String(i), ytrace: 'lines', ylstyle: 'dot', seed: 1 });
    });
    jobs.push({ ykind: 'word', ytheme: '14', ywn: 3, ytrace: 'lines', ylstyle: 'grayb', seed: 1 });
    jobs.push({ ykind: 'name', yname: 'やまだ はな', ytrace: 'lines', ylstyle: 'dashf', seed: 1 });
    for (const w of T.OH) w.sc.forEach((_, i) => jobs.push({ ykind: 'hanashi', yhan: w.id, seed: i + 1 }));
    for (const j of jobs) {
      const s = T.buildYoujiSheet(Object.assign({ no: 1 }, j));
      const where = `${j.ykind}${j.ytrace ? ' ' + j.ytrace : ''}${j.ylstyle ? ' ' + j.ylstyle : ''} ${j.yrow || j.ytheme || j.yplay || j.ymatch || j.yname || j.yhan || ''}${j.ywn ? ' ' + j.ywn + 'こ' : ''}${j.yscript ? j.yscript + ' ' + j.ycat + ' ' + j.yhint : ''}${j.ystep ? ' step' + j.ystep : ''} seed${j.seed}`;
      if (s.ykind === 'word' && s.words.length !== Math.min(7, j.ywn)) bad.push(`${where}: ことばが ${s.words.length}`);
      if (s.ykind === 'match') {
        const want = [0, 3, 4, 5][j.ystep];
        if (s.items.length !== want) bad.push(`${where}: ${s.items.length} くみ`);
        if (s.order.some((k, i) => k === i)) bad.push(`${where}: おなじ たかさに こたえ`);
        if ([...s.order].sort().join() !== s.items.map((_, i) => i).join()) bad.push(`${where}: ならびが へん`);
      }
      if (s.ykind === 'pic') {
        if (s.items.length < 6) bad.push(`${where}: 絵が ${s.items.length}`);
        if (new Set(s.items.map((x) => x.w)).size !== s.items.length) bad.push(`${where}: 同じ ことば`);
      }
      // 答えの しらべ
      if (s.play === 'shiri') {
        if (s.data.chains.length !== 4) bad.push(`${where}: しりとりが ${s.data.chains.length} つ`);
        for (const c of s.data.chains) for (let i = 1; i < c.length; i++)
          if (c[i][0] !== last(c[i - 1]) || c[i].endsWith('ん')) bad.push(`${where}: ${c[i - 1]}→${c[i]}`);
      } else if (s.play === 'search') {
        if (s.data.words.length !== 6) bad.push(`${where}: ことばが ${s.data.words.length}`);
        for (const w of s.data.words) if (w.cells.map(([y, x]) => s.data.grid[y][x]).join('') !== w.w) bad.push(`${where}: ${w.w} が ない`);
      } else if (s.play === 'miss') {
        if (s.data.items.length !== 8) bad.push(`${where}: ${s.data.items.length} 問`);
        for (const it of s.data.items) {
          if (it.choices[it.a] !== it.w[it.at]) bad.push(`${where}: ${it.w} の 答え`);
          it.choices.forEach((c, k) => { if (k !== it.a && words.has(it.w.slice(0, it.at) + c + it.w.slice(it.at + 1))) bad.push(`${where}: ${it.w} 答えが 2つ`); });
        }
      } else if (s.play === 'sort') {
        if (s.data.items.length !== 6) bad.push(`${where}: ${s.data.items.length} 問`);
        for (const it of s.data.items) if (it.letters.join('') === it.w || [...it.letters].sort().join('') !== [...it.w].sort().join('')) bad.push(`${where}: ${it.w}`);
      }
      for (const answer of [false, true]) {
        if (answer && !['play', 'pic', 'match', 'hanashi'].includes(j.ykind)) continue;
        host.innerHTML = T.youjiSheetHtml(s, { answer });
        const el = host.querySelector('.sheet');
        el.style.transform = '';
        const h = el.scrollHeight / mm;
        n++;
        if (h > maxH) { maxH = h; worst = where + (answer ? ' こたえ' : ''); }
        if (h > 297.5) bad.push(`${where}${answer ? ' こたえ' : ''}: ${h.toFixed(1)}mm`);
        if (el.scrollWidth > el.clientWidth + 2) bad.push(`${where}: よこに はみ出し`);
        if (j.ytrace && j.ytrace !== 'font' && ['hira', 'kata'].includes(j.ykind) && !el.querySelector('svg.ks')) bad.push(`${where}: 画の 線が ない`);
        if (j.ytrace === 'order') el.querySelectorAll('.masu-line').forEach((ml) => { if (ml.getBoundingClientRect().right > el.getBoundingClientRect().right) bad.push(`${where}: 書き順が はみ出し`); });
        if (s.ykind === 'pic') {
          const imgs = [...el.querySelectorAll('img.pic')];
          if (imgs.some((im) => !im.getAttribute('src'))) bad.push(`${where}: 絵が ない`);
          el.querySelectorAll('.pic-item').forEach((it, k) => {
            if (it.querySelectorAll('.mb').length !== [...s.items[k].w].length) bad.push(`${where}: ${s.items[k].w} の ます`);
          });
        }
      }
    }
    // たて書き(A4 よこ):ますや 絵が 下・左に はみ出さないか
    T.orient('l');
    const tjobs = [];
    T.YD.hira.forEach((_, i) => tjobs.push({ ykind: 'hira', yrow: String(i), seed: 1 }));
    T.YD.kata.forEach((_, i) => tjobs.push({ ykind: 'kata', yrow: String(i), seed: 1 }));
    T.YD.themes.forEach((_, i) => { for (const ywn of [7, 5, 3]) tjobs.push({ ykind: 'word', ytheme: String(i), ywn, seed: 1 }); });
    for (const ypn of [3, 5, 8]) for (let seed = 1; seed <= 4; seed++) { tjobs.push({ ykind: 'pic', ypn, seed }); tjobs.push({ ykind: 'ana', ypn, seed }); }
    for (const yplay of ['shiri', 'search', 'miss', 'sort']) for (let seed = 1; seed <= 6; seed++) tjobs.push({ ykind: 'play', yplay, seed });
    for (const yname of ['', 'あ', 'はな', 'さくら', 'さくらこ', 'みどりかわ', 'やまだ はな', 'やまだ はなこ', 'すずき いちろう', 'あいうえおかきくけこ', 'あい うえお かき'])
      tjobs.push({ ykind: 'name', yname, seed: 1 });
    let tn = 0;
    for (const j of tjobs) {
      const s = T.buildYoujiSheet(Object.assign({ no: 1, ytate: 'v' }, j));
      if (!s.tate) continue;
      host.innerHTML = T.youjiSheetHtml(s, {});
      T.applyOrient(host);
      const el = host.querySelector('.sheet'), lb = el.querySelector('.lbody');
      const where = `たて ${j.ykind} ${j.yrow || j.ytheme || j.yplay || j.yname || ''}${j.ywn ? ' ' + j.ywn + 'こ' : ''}${j.ypn ? ' ' + j.ypn + 'こ' : ''} seed${j.seed}`;
      tn++;
      if (!lb) { bad.push(`${where}: よこ むきに ならない`); continue; }
      const r = lb.getBoundingClientRect();
      for (const x of lb.querySelectorAll('.ybox, .mb, .wline, img, .acard, .yn')) {
        const q = x.getBoundingClientRect();
        if (!q.width) continue;
        if (q.bottom > r.bottom + 0.3 * mm || q.left < r.left - 0.3 * mm || q.right > r.right + 0.3 * mm) { bad.push(`${where}: はみ出し(${((q.bottom - r.bottom) / mm).toFixed(1)}mm)`); break; }
      }
    }
    T.orient('');
    return { n: n + tn, maxH, worst, bad };
  });
  await b.close();
  console.log(`ようじ プリント ${res.n} 枚  いちばん 高い ${res.maxH.toFixed(1)}mm (${res.worst})`);
  if (res.bad.length) {
    console.log(`NG ${res.bad.length} 件`);
    res.bad.slice(0, 30).forEach((x) => console.log(' -', x));
    process.exit(1);
  }
  console.log('OK ようじの プリントは どれも 1枚に 入り、答えも 合っています');
})();
