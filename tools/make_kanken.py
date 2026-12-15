"""漢検(10級〜3級)の 漢字データを 作る。

  python3 tools/make_kanken.py <joyo-kanji-counts の db/chars.json> <級の 表(json: {"4": "…", "3": "…"})>

もとの データ
- 級: 10級〜5級は 小学校の 学年別漢字配当表(src/data/kanji_grades.json と 同じ)。4級・3級は
  漢検の 級別漢字表(2020年度〜)を まとめた fosskers/rs-kanji(MIT)の exam_lists.rs から。
- 画数・音読み・訓読み: npm の joyo-kanji-counts(MIT)の db/chars.json(常用漢字表)
- 部首・書き順: KanjiVG(CC BY-SA 3.0、© Ulrich Apel)。部首は kvg:radical が general / tradit の 部分。
  漢検の 部首と ちがう ものは FIX で なおす。部首名は NAMES(位置で 「〜へん」「〜かんむり」など)。

出力
- src/data/kanken.json  {"lv": {"10": "一右…", …, "3": "…"}, "k": {"漢": [画数, [音], [訓], 部首, 部首名], …}}
  部首名が わからない ものは 部首・部首名を "" に(部首の 問題に 出さない)
- src/data/kanji_strokes.json に 4級・3級の 書き順を 足す
"""
import json, re, sys, pathlib, urllib.request
from concurrent.futures import ThreadPoolExecutor

root = pathlib.Path(__file__).resolve().parent.parent
src = json.load(open(sys.argv[1], encoding='utf-8'))
k43 = json.load(open(sys.argv[2], encoding='utf-8'))
grades = json.load(open(root / 'src/data/kanji_grades.json', encoding='utf-8'))
lv = {str(11 - int(g)): grades[g] for g in grades}
lv['4'] = k43['4']
lv['3'] = k43['3']
chars = [c for l in ['10', '9', '8', '7', '6', '5', '4', '3'] for c in lv[l]]
cache = pathlib.Path('/tmp/kvg'); cache.mkdir(exist_ok=True)

# 漢検の 部首と KanjiVG が ちがう もの(わかって いる もの)
FIX = {'巣': '木', '単': '十', '争': '亅', '乾': '乙', '思': '心', '問': '口', '聞': '耳'}
# 部首名(位置ごと。* は それいがい)。ここに ない 部首は 部首の 問題に 出さない
N = lambda **kw: kw
NAMES = {
 '亻': 'にんべん', '𠆢': 'ひとやね', '人': N(top='ひとやね', any='ひと'), '儿': 'ひとあし', '氵': 'さんずい', '水': N(bottom='したみず', any='みず'),
 '扌': 'てへん', '手': 'て', '忄': 'りっしんべん', '心': N(bottom='こころ', any='こころ'), '艹': 'くさかんむり', '⻌': 'しんにょう', '辶': 'しんにょう',
 '⻏': 'おおざと', '⻖': 'こざとへん', '衤': 'ころもへん', '衣': 'ころも', '礻': 'しめすへん', '示': 'しめす', '灬': 'れんが', '火': N(left='ひへん', any='ひ'),
 '木': N(left='きへん', any='き'), '糸': N(left='いとへん', any='いと'), '言': N(left='ごんべん', any='げん'), '金': N(left='かねへん', any='かね'),
 '口': N(left='くちへん', any='くち'), '囗': 'くにがまえ', '土': N(left='つちへん', any='つち'), '日': N(left='ひへん', any='ひ'), '曰': 'ひらび',
 '月': N(left='つきへん', any='つき'), '女': N(left='おんなへん', any='おんな'), '子': N(left='こへん', any='こ'), '宀': 'うかんむり', '冖': 'わかんむり',
 '穴': 'あなかんむり', '竹': 'たけかんむり', '⺮': 'たけかんむり', '雨': 'あめかんむり', '广': 'まだれ', '疒': 'やまいだれ', '厂': 'がんだれ', '尸': 'しかばね',
 '門': 'もんがまえ', '匚': 'はこがまえ', '行': 'ぎょうがまえ', '刂': 'りっとう', '刀': 'かたな', '力': 'ちから', '攵': 'のぶん', '夂': 'ふゆがしら', '欠': 'あくび',
 '殳': 'るまた', '頁': 'おおがい', '隹': 'ふるとり', '彡': 'さんづくり', '斤': 'おのづくり', '寸': 'すん', '戈': 'ほこづくり', '王': 'おうへん', '玉': 'たま',
 '禾': 'のぎへん', '米': N(left='こめへん', any='こめ'), '石': N(left='いしへん', any='いし'), '目': N(left='めへん', any='め'), '田': N(left='たへん', any='た'),
 '貝': N(left='かいへん', any='かい'), '車': N(left='くるまへん', any='くるま'), '馬': N(left='うまへん', any='うま'), '魚': N(left='うおへん', any='うお'),
 '鳥': 'とり', '犭': 'けものへん', '弓': N(left='ゆみへん', any='ゆみ'), '方': N(left='ほうへん', any='ほう'), '歹': 'がつへん', '足': N(left='あしへん', any='あし'),
 '⻊': 'あしへん', '走': 'そうにょう', '彳': 'ぎょうにんべん', '巾': N(left='きんべん', any='はば'), '山': N(left='やまへん', any='やま'), '酉': 'とりへん',
 '舟': 'ふねへん', '耳': N(left='みみへん', any='みみ'), '飠': 'しょくへん', '食': N(left='しょくへん', any='しょく'), '革': 'かわへん', '骨': 'ほねへん',
 '大': 'だい', '小': 'しょう', '⺌': 'つかんむり', '羽': 'はね', '耂': 'おいかんむり', '罒': 'あみがしら', '虍': 'とらかんむり', '立': N(left='たつへん', any='たつ'),
 '廴': 'えんにょう', '十': 'じゅう', '亠': 'なべぶた', '丶': 'てん', '丿': 'の', '乙': 'おつ', '亅': 'はねぼう', '一': 'いち', '二': 'に', '八': 'はち',
 '冂': 'どうがまえ', '凵': 'うけばこ', '勹': 'つつみがまえ', '卩': 'ふしづくり', '又': 'また', '士': 'さむらい', '夕': 'ゆうべ', '工': 'たくみ', '己': 'おのれ',
 '干': 'かん', '幺': 'いとがしら', '戸': 'と', '斗': 'とます', '止': 'とめる', '比': 'くらべる', '毛': 'け', '氏': 'うじ', '气': 'きがまえ', '爪': 'つめ',
 '父': 'ちち', '片': 'かたへん', '牛': N(left='うしへん', any='うし'), '牜': 'うしへん', '犬': 'いぬ', '甘': 'あまい', '生': 'うまれる', '用': 'もちいる', '白': 'しろ',
 '皮': 'けがわ', '皿': 'さら', '矢': N(left='やへん', any='や'), '自': 'みずから', '至': 'いたる', '臣': 'しん', '舌': 'した', '色': 'いろ', '虫': N(left='むしへん', any='むし'),
 '血': 'ち', '見': 'みる', '角': N(left='つのへん', any='つの'), '谷': 'たに', '豆': 'まめ', '赤': 'あか', '身': 'み', '辛': 'からい', '里': 'さと', '長': 'ながい',
 '非': 'あらず', '面': 'めん', '音': 'おと', '風': 'かぜ', '香': 'かおり', '高': 'たかい', '鬼': 'おに', '麦': 'むぎ', '黄': 'き', '黒': 'くろ', '鼻': 'はな', '歯': 'は',
 '聿': 'ふでづくり', '肉': 'にく', '癶': 'はつがしら', '而': 'しかして', '缶': 'ほとぎ', '襾': 'にし', '西': 'にし', '无': 'なし', '入': 'いる', '几': 'つくえ',
 '匕': 'ひ', '卜': 'ぼく', '厶': 'む', '弋': 'しきがまえ', '彐': 'けいがしら', '支': 'しにょう', '文': 'ぶん', '老': 'おいかんむり', '豕': 'ぶた', '首': 'くび',
 '飛': 'とぶ', '韋': 'なめしがわ', '冫': 'にすい', '匸': 'かくしがまえ', '毋': 'なかれ', '羊': 'ひつじ', '⺷': 'ひつじ', '丨': 'たてぼう',
 '巛': 'かわ', '川': 'かわ', '青': 'あお', '艮': 'こんづくり', '耒': 'すきへん', '臼': 'うす', '𦥑': 'うす', '玄': 'げん', '廾': 'にじゅうあし', '尢': 'だいのまげあし',
 '舛': 'まいあし', '釆': 'のごめへん', '髟': 'かみがしら', '鹿': 'しか', '隶': 'れいづくり', '頁': 'おおがい', '爿': 'しょうへん', '网': 'あみがしら', '瓦': 'かわら', '疋': 'ひき', '辰': 'しんのたつ',
}


def svg(ch):
    p = cache / f'{ord(ch):05x}.svg'
    if not p.exists():
        try:
            p.write_text(urllib.request.urlopen(f'https://raw.githubusercontent.com/KanjiVG/kanjivg/master/kanji/{ord(ch):05x}.svg', timeout=30).read().decode('utf-8'), encoding='utf-8')
        except Exception:
            return ''
    return p.read_text(encoding='utf-8')


# 部首と 部首名を そのまま きめる もの(位置の 名前が 合わない もの・漢検の 部首と ちがう もの)
SET = {'巨': ('工', 'たくみ'), '当': ('⺌', 'しょう'), '厳': ('⺍', 'つ'), '聖': ('耳', 'みみ'), '命': ('口', 'くち'),
       '器': ('口', 'くち'), '秀': ('禾', 'のぎ'), '才': ('手', 'て')}


def radical(ch, s):
    if ch in SET:
        return SET[ch]
    best = None
    for a in re.findall(r'<g id="kvg:[0-9a-f]+-g\d+"([^>]*kvg:radical="(?:general|tradit)"[^>]*)>', s):
        el = re.search(r'kvg:element="([^"]+)"', a)
        org = re.search(r'kvg:original="([^"]+)"', a)
        pos = re.search(r'kvg:position="([^"]+)"', a)
        best = (el.group(1) if el else '', org.group(1) if org else '', pos.group(1) if pos else '')
        break
    if ch in FIX:
        return FIX[ch], NAMES.get(FIX[ch]) if isinstance(NAMES.get(FIX[ch]), str) else (NAMES.get(FIX[ch]) or {}).get('any', '')
    if not best:
        return (ch, SELF[ch]) if ch in SELF else ('', '')
    el, org, pos = best
    if el == '月' and org == '肉':
        return '月', 'にくづき'
    n = NAMES.get(el) or NAMES.get(org)
    if isinstance(n, dict):
        n = n.get(pos) or n.get('any')
    if el == ch and ch in SELF:
        return ch, SELF[ch]
    shown = el if el in NAMES else (org or el)
    return (shown, n) if n else ('', '')


# それ自体が 部首の 漢字(一・口 など)の 部首名
SELF = dict(zip('一雨音火貝玉金月犬見口山子糸耳車手十女小人水生青夕石赤川足大竹虫田土二日入白八文木目立力羽角弓牛魚言戸工行高黄谷黒止矢自首色食心西走長鳥刀肉馬麦父風米方毛門用里血皿歯身豆皮鼻面羊衣欠香氏鹿臣飛阜老士支示比非革干穴己骨至寸舌片玄甘矛舟鬼鼓乙又斗斤辛',
  'いち あめ おと ひ かい たま かね つき いぬ みる くち やま こ いと みみ くるま て じゅう おんな しょう ひと みず うまれる あお ゆうべ いし あか かわ あし だい たけ むし た つち に ひ いる しろ はち ぶん き め たつ ちから はね つの ゆみ うし うお げん と たくみ ぎょうがまえ たかい き たに くろ とめる や みずから くび いろ しょく こころ にし はしる ながい とり かたな にく うま むぎ ちち かぜ こめ ほう け もん もちいる さと ち さら は み まめ けがわ はな めん ひつじ ころも あくび かおり うじ しか しん とぶ おか おいかんむり さむらい しにょう しめす くらべる あらず かくのかわ かん あなかんむり おのれ ほね いたる すん した かた げん あまい ほこ ふね おに つづみ おつ また とます おのづくり からい'.split()))


def short(d):
    return re.sub(r'(\d+\.\d)\d+', r'\1', d)


with ThreadPoolExecutor(16) as ex:
    svgs = dict(zip(chars, ex.map(svg, chars)))
out, miss, norad = {}, [], 0
for c in chars:
    j = src.get(c)
    if not j:
        miss.append(c); continue
    rs = [r for r in j['pronounce'].split('|') if r and not r.startswith(('（', '('))]
    on = [r for r in rs if '゠' <= r[0] <= 'ヿ']
    kun = [r for r in rs if not ('゠' <= r[0] <= 'ヿ')]
    r, n = radical(c, svgs[c])
    norad += not r
    out[c] = [int(j['stroke_count']), on, kun, r, n]
(root / 'src/data/kanken.json').write_text(json.dumps({'lv': lv, 'k': out}, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
# 書き順(4級・3級の 分を 足す)
sp = root / 'src/data/kanji_strokes.json'
st = json.loads(sp.read_text(encoding='utf-8'))
add = 0
for c in lv['4'] + lv['3']:
    paths = re.findall(r'<path id="kvg:[0-9a-f]+-s(\d+)"[^>]*\sd="([^"]+)"', svgs[c])
    if paths and c not in st:
        st[c] = [short(d) for _, d in sorted(paths, key=lambda x: int(x[0]))]; add += 1
    if c in st and c in out and len(st[c]) != out[c][0]:
        print('  画数が ちがう:', c, out[c][0], len(st[c]))
sp.write_text(json.dumps(st, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
print(f'kanken.json: {len(out)} 字(部首なし {norad})  書き順 +{add}  ない:', ''.join(miss))
