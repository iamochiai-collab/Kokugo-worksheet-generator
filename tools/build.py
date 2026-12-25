"""国語プリントを 1つの HTML に まとめる。

  python3 tools/build.py   → docs/index.html(公開用) と build/test.html(検査用)

src/template.html の つぎの ところを おきかえる。
  {{DATA}}            src/data/words*.tsv を JavaScript の データに して 入れる
  {{VERSION}}         「第N版(新しく した 日)」(src/update-days.txt から)
  {{CHARA:名前}}      assets/chara/名前.webp を data URI で 入れる
  {{ICON:大きさ}}      assets/icon/icon-大きさ.png を data URI で 入れる
  {{UI:名前}}         assets/ui/名前.webp を data URI で 入れる
  {{VENDOR:ファイル}} vendor/ の ファイルを そのまま 入れる
  {{FONT:ファイル}}   vendor/ の フォント(woff2)を data URI で 入れる
"""
import base64, datetime, json, os, pathlib, re, subprocess, sys

root = pathlib.Path(__file__).resolve().parent.parent
tpl = (root / 'src' / 'template.html').read_text(encoding='utf-8')

# --- 版(ばん):「第N版(新しく した 日)」を 自動で つける ---
# src/update-days.txt に 新しく した 日を ためて おく。src や tools を かえて ビルド すると、今日(日本時間)を 書きたす。
# 「あたらしく なったこと」(CHANGES)の 日づけも 入れる。N = 日の 数 + 39(第59版 = 2026-12-03 に つなげる)。
DAYS_FILE = root / 'src' / 'update-days.txt'
days = {l.strip() for l in DAYS_FILE.read_text(encoding='utf-8').splitlines() if l.strip() and not l.startswith('#')}
for y, m, d in re.findall(r'\{ d: "(\d\d)/(\d\d)/(\d\d)"', tpl):
    days.add(f'20{y}-{m}-{d}')
try:
    dirty = subprocess.run(['git', 'status', '--porcelain', '--', 'src', 'tools', ':!src/update-days.txt'], cwd=root,
                           capture_output=True, text=True).stdout.strip()
except Exception:
    dirty = ''
if dirty:
    days.add(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d'))
head_line = DAYS_FILE.read_text(encoding='utf-8').splitlines()[0]
DAYS_FILE.write_text(head_line + '\n' + '\n'.join(sorted(days)) + '\n', encoding='utf-8')
VERSION = f'第{len(days) + 39}版({max(days)})'
tpl = tpl.replace('{{VERSION}}', VERSION)

LABELS = {1: '小1', 2: '小2', 3: '小3', 4: '小4', 5: '小5', 6: '小6', 7: '中学'}


def load(path):
    rows = []
    for line in path.read_text(encoding='utf-8').split('\n'):
        if not line.strip() or line.startswith('#'):
            continue
        f = line.split('\t')
        if len(f) != 4:
            sys.exit(f'{path.name}: 列が {len(f)} つ -> {line!r}')
        rows.append({'w': f[0], 'r': f[1], 's': f[2], 'lv': int(f[3])})
    return rows


blocks, total = [], 0
for path in sorted(root.glob('src/data/words*.tsv')):
    grade = int(re.search(r'words(\d+)', path.name).group(1))
    rows = load(path)
    total += len(rows)
    body = ',\n    '.join(json.dumps(r, ensure_ascii=False) for r in rows)
    blocks.append(
        f'  var words{grade} = {{ grade: {grade}, '
        f'label: {json.dumps(LABELS[grade], ensure_ascii=False)}, entries: [\n    {body}\n  ] }};')

# --- 漢検 4級・3級の 語(src/data/kanken4.tsv・kanken3.tsv) ---
kkw = {}
for path in sorted(root.glob('src/data/kanken[0-9]*.tsv')):
    kkw[int(re.search(r'kanken(\d+)', path.name).group(1))] = load(path)
blocks.append(f'  var kankenWords = {json.dumps(kkw, ensure_ascii=False)};')

# --- 読解(長文)の データ ---
reads = []
for path in sorted(root.glob('src/data/read*.json')):
    grade = re.search(r'read(\d+)', path.name).group(1)
    data = json.loads(path.read_text(encoding='utf-8'))
    reads.append(f'  var read{grade} = {json.dumps(data, ensure_ascii=False)};')
    print(f'  {path.name}: {len(data)} 話')
blocks += reads

# --- 名作を 読もう(tools/make_meisaku.py が 作る) ---
ms = root / 'src' / 'data' / 'meisaku.json'
if ms.exists():
    blocks.append(f'  var meisakuData = {json.dumps(json.loads(ms.read_text(encoding="utf-8")), ensure_ascii=False)};')
# ようじの「おはなし」(src/ohanashi.txt)
oh = []
for ln in (root / "src" / "ohanashi.txt").read_text(encoding="utf-8").split("\n"):
    k, body = ln[:1], ln[2:].strip()
    if k == "@":
        i, n, o = body.split("|"); oh.append({"id": i, "name": n, "from": o, "sc": []})
    elif k == "s": oh[-1]["sc"].append({"name": body, "t": [], "q": []})
    elif k == "t": oh[-1]["sc"][-1]["t"].append(body)
    elif k == "q":
        q = body.split("|")
        assert len(q) == 4 and len(set(q)) == 4, body
        oh[-1]["sc"][-1]["q"].append(q)
blocks.append(f'  var ohanashiData = {json.dumps(oh, ensure_ascii=False)};')

# --- 長文プリントの 土台の 高さ(tools/measure_layout.js が 書く) ---
qwr = root / 'src' / 'data' / 'qwrite.json'
if qwr.exists():
    blocks.append(f'  var qwriteData = {qwr.read_text(encoding="utf-8").strip()};')
lay = root / 'src' / 'data' / 'layout.json'
if lay.exists():
    blocks.append(f'  var layoutData = {lay.read_text(encoding="utf-8").strip()};')

# --- ふりがな(tools/furigana.py が 作る)と 学年別漢字配当表 ---
for name, var in [('ruby.json', 'rubyData'), ('kanji_grades.json', 'kanjiGrades'), ('kanji_info.json', 'kanjiInfo'), ('youji.json', 'youjiData'), ('kana_strokes.json', 'kanaStrokes'), ('kanji_strokes.json', 'kanjiStrokes'), ('kanken.json', 'kankenData'), ('kanken_extra.json', 'kankenExtra')]:
    f = root / 'src' / 'data' / name
    if f.exists():
        blocks.append(f'  var {var} = {json.dumps(json.loads(f.read_text(encoding="utf-8")), ensure_ascii=False)};')

# --- 語句の 意味(src/data/vocab_mean.tsv。文章問題の「意味を えらぶ」で 使う) ---
vm = root / 'src' / 'data' / 'vocab_mean.tsv'
if vm.exists():
    vmd = {}
    for line in vm.read_text(encoding='utf-8').splitlines():
        if line.strip() and not line.startswith('#'):
            w, m = line.split('\t')
            vmd[w] = m
    blocks.append(f'  var vocabMean = {json.dumps(vmd, ensure_ascii=False)};')
    print(f'  vocab_mean.tsv: {len(vmd)} 語')

# --- ことばの きまり(src/data/kimari.txt。tools/kimari.py で 読む) ---
sys.path.insert(0, str(root / 'tools'))
from kimari import load_kimari
kimari = load_kimari(root / 'src' / 'data' / 'kimari.txt')
blocks.append(f'  var kimariData = {json.dumps(kimari, ensure_ascii=False)};')
print(f'  kimari.txt: {len(kimari)} こ')

# --- ようじの「え を みて かこう」の 絵(assets/pics/*.svg。Fluent Emoji フラット・MIT。ビルドで 白黒に する) ---
sys.path.insert(0, str(root / 'tools'))
from lineart import to_mono   # 色つきの 絵を、白黒でも わかる 絵(うすい 灰色 + 黒い りんかく)に する
pics = {f.stem: 'data:image/svg+xml;base64,' + base64.b64encode(to_mono(f.read_text(encoding='utf-8')).encode()).decode()
        for f in sorted((root / 'assets' / 'pics').glob('*.svg'))}
# 白黒の 線画(assets/pics-line/*.png。tools/prep_line_pics.py で ととのえた もの)が あれば そちらを つかう
line = sorted((root / 'assets' / 'pics-line').glob('*.png'))
for f in line:
    pics[f.stem] = 'data:image/png;base64,' + base64.b64encode(f.read_bytes()).decode()
print(f'  絵: {len(pics)} まい(うち 線画 {len(line)})')
blocks.append(f'  var youjiPics = {json.dumps(pics)};')
# 日記メモの 気持ちカードの 絵(assets/feel/*.png。ChatGPT の 白黒 線画)
feel = {f.stem: 'data:image/png;base64,' + base64.b64encode(f.read_bytes()).decode() for f in sorted((root / 'assets' / 'feel').glob('*.png'))}
blocks.append(f'  var feelPics = {json.dumps(feel)};')
# はんたいの ことばの 絵(assets/hantai/<くみ>-<0|1>.png。ChatGPT の 白黒 線画。2まいで 同じ 大きさの わく → 大小が のこる)
hantai = {f.stem: 'data:image/png;base64,' + base64.b64encode(f.read_bytes()).decode() for f in sorted((root / 'assets' / 'hantai').glob('*.png'))}
blocks.append(f'  var hantaiPics = {json.dumps(hantai)};')
# たからさがしの はこ(assets/takara/chest.png。ChatGPT の 白黒 線画。前の 面の 白い 四角に しるしを 書く)
takara = {f.stem: 'data:image/png;base64,' + base64.b64encode(f.read_bytes()).decode() for f in sorted((root / 'assets' / 'takara').glob('*.png'))}
blocks.append(f'  var takaraPics = {json.dumps(takara)};')
# マーク・ひょうしきの 絵(assets/marks/*.png。ChatGPT の 白黒 ピクトグラム。名前は MARKS の id)
marks = {f.stem: 'data:image/png;base64,' + base64.b64encode(f.read_bytes()).decode() for f in sorted((root / 'assets' / 'marks').glob('*.png'))}
blocks.append(f'  var markPics = {json.dumps(marks)};')

assert tpl.count('{{DATA}}') == 1
out = tpl.replace('{{DATA}}', '\n'.join(blocks).strip())

out = re.sub(r'\{\{CHARA:(\w+)\}\}',
             lambda m: 'data:image/webp;base64,' + base64.b64encode(
                 (root / 'assets' / 'chara' / f'{m.group(1)}.webp').read_bytes()).decode(), out)
# {{ICON:大きさ}} は assets/icon/icon-大きさ.png を data URI で 入れる(タブや ホーム画面の アイコン)
out = re.sub(r'\{\{ICON:(\d+)\}\}',
             lambda m: 'data:image/png;base64,' + base64.b64encode(
                 (root / 'assets' / 'icon' / f'icon-{m.group(1)}.png').read_bytes()).decode(), out)
# {{UI:名前}} は assets/ui/名前.webp を data URI で 入れる(メニューの タブ・あたらしく などの 小さい 絵。算数プリントと おなじ もの)
out = re.sub(r'\{\{UI:(\w+)\}\}',
             lambda m: 'data:image/webp;base64,' + base64.b64encode(
                 (root / 'assets' / 'ui' / f'{m.group(1)}.webp').read_bytes()).decode(), out)
# {{FONT:ファイル}} は vendor/ の フォントを data URI で 入れる(ようじの なぞり書き用 Klee One の かなだけ)
out = re.sub(r'\{\{FONT:([\w.\-]+)\}\}',
             lambda m: 'data:font/woff2;base64,' + base64.b64encode((root / 'vendor' / m.group(1)).read_bytes()).decode(), out)
out = re.sub(r'\{\{VENDOR:([\w.\-]+)\}\}',
             lambda m: (root / 'vendor' / m.group(1)).read_text(encoding='utf-8'), out)
assert '{{' not in out, out[out.index('{{'):out.index('{{') + 60]

(root / 'docs').mkdir(exist_ok=True)
(root / 'docs' / 'index.html').write_text(out, encoding='utf-8')

hook = ('  window.__T = { OH, BANKS, READS, hasLong, buildSheet, sheetHtml, makeRng, splitWord, pickEntries, LAYOUT, fits, maxFor, estHeight, layoutOf, defaultCounts, labelsFor, longSheetFor, rubyHtml, learned, storiesOf, genresOf, genreFor, buildYoujiSheet, youjiSheetHtml, vocabQ, kakiSvg, pathPts, vmSet: (v) => (state.vmode = v), orient: (o) => { document.body.dataset.orient = o === "l" ? "l" : ""; }, applyOrient, hasLong, YD, YPOOL, KM, kimariTopics, buildKimariSheet, kimariSheetHtml, fixZoom, fitOver, buildRenshuSheet, renshuSheetHtml, KINFO, fillSheets, fitForPrint, state, codeBase, kkBuild, kkSheetsHtml, kkPages, kkOnKun, KK_QS, ktSheetsHtml, ktLayout, DEFAULTS, TK_DEFAULTS };\n'
        '  renderHome();')
assert out.count('  renderHome();') == 1
(root / 'build').mkdir(exist_ok=True)
(root / 'build' / 'test.html').write_text(out.replace('  renderHome();', hook, 1), encoding='utf-8')

print(f'built docs/index.html ({len(out.encode()) / 1e6:.2f} MB) 語い {total} 語')
