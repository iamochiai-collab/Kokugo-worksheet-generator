"""長文の データに ふりがなを つけて src/data/ruby.json を 作る。

  pip install 'fugashi[unidic-lite]'      # 形態素解析(はじめに 1回)
  python3 tools/furigana.py

src/data/read*.json の 本文・問い・選択肢・語句と、src/data/vocab_mean.tsv の 語句の 意味と、src/data/kimari.txt(ことばの きまり)の 文を 形態素解析して、
漢字の ところに 読みを つける。結果は「もとの 文 → ふりがなつきの 文」の 表で、
ふりがなつきの 文は {漢字|かんじ} の 形で 書く。アプリは ふりがなを つける ときだけ これを 使う。

読みまちがいを 見つけたら、下の FIX に「語: 読み」を 足して もう一度 走らせる。
1字の 読み(実を → み、的に当 → まと)や 数と 助数詞(一回 → いっかい)の ように、前後を 見ないと きめられない ものは POST に 足す。
"""
import json, pathlib, re, sys

import fugashi

root = pathlib.Path(__file__).resolve().parent.parent
KANJI_CH = r'㐀-䶿一-鿿豈-﫿々〆ヶ'
HAS_KANJI = re.compile(f'[{KANJI_CH}]')
RUN = re.compile(f'([{KANJI_CH}]+|[^{KANJI_CH}]+)')

# 形態素解析が まちがえやすい 読み(この 教材の 文での 読み)
FIX = {
    '一日': 'いちにち', '何回': 'なんかい', '何度': 'なんど', '何日': 'なんにち', '何年': 'なんねん',
    '何人': 'なんにん', '何本': 'なんぼん', '何千': 'なんぜん', '何十': 'なんじゅう', '何時': 'なんじ',
    '一人': 'ひとり', '二人': 'ふたり', '大人': 'おとな', '今日': 'きょう', '明日': 'あした',
    '昨日': 'きのう', '今年': 'ことし', '上手': 'じょうず', '下手': 'へた', '一番': 'いちばん',
    'お兄さん': 'おにいさん', '兄さん': 'にいさん', '姉さん': 'ねえさん', '母さん': 'かあさん', '父さん': 'とうさん',
    '一人一人': 'ひとりひとり', '一つ一つ': 'ひとつひとつ', '大輔': 'だいすけ',
    '昔': 'むかし', '風流': 'ふうりゅう', '最中': 'さいちゅう', '目じるし': 'めじるし', '五色': 'ごしょく',
    '来なさい': 'きなさい', '「望」': '「ぼう」', '振り返': 'ふりかえ', '半月': 'はんげつ', '汚す': 'よごす',
    '一行も': 'いちぎょうも', '既読': 'きどく', '私': 'わたし',
    '七月七日': 'しちがつなのか', '七月': 'しちがつ', '七日': 'なのか', '大こん': 'だいこん', '七五三': 'しちごさん', '風車': 'ふうしゃ', '小刀': 'こがたな', '白玉': 'しらたま', '竹馬': 'たけうま', '鳴きのう': 'なきのう', '一石二鳥': 'いっせきにちょう', '最高峰': 'さいこうほう', '犬歯': 'けんし', '階': 'かい', '見とり算': 'みとりざん', '大蛇': 'だいじゃ', '割る': 'わる', '女形': 'おんながた', '一対一': 'いったいいち', '一対二': 'いったいに', '続く': 'つづく', '高山植物': 'こうざんしょくぶつ', '歩ける': 'あるける', '四日': 'よっか', '四十日': 'よんじゅうにち', 'なん日': 'なんにち', '生日': 'じょうび',
    '月曜日': 'げつようび', '火曜日': 'かようび', '水曜日': 'すいようび', '秋・冬': 'あき・ふゆ',
    '一本': 'いっぽん', '三本': 'さんぼん', '四本': 'よんほん', '五本': 'ごほん', '六本': 'ろっぽん', '八本': 'はっぽん',
    '四つ': 'よっつ', '六つ': 'むっつ', '四かく': 'しかく', '一まわり': 'ひとまわり', '一さじ': 'ひとさじ', '下で': 'したで', '二本': 'にほん', 'なん本': 'なんぼん', '七がつ': 'しちがつ', '言う': 'いう', '丸い': 'まるい', '八つ': 'やっつ', '千本': 'せんぼん', '百本': 'ひゃっぽん', '十本': 'じっぽん', '米': 'こめ', 'つくえの 下': 'つくえの した', '日本': 'にほん', '七星': 'しちせい', '白色': 'しろいろ', '公みん館': 'こうみんかん', '発こう': 'はっこう', '立こうほ': 'りっこうほ', '五音': 'ごおん', '半日': 'はんにち', 'きん止': 'きんし', '法りつ': 'ほうりつ', '正しく': 'ただしく', '円つなぎ': 'えんつなぎ', '何位': 'なんい', '競ぎ': 'きょうぎ', '黒えん': 'こくえん', '便として': 'べんとして', '便を': 'べんを', 'ちょ金箱': 'ちょきんばこ', '塩水': 'しおみず', '一目': 'ひとめ', '一行': 'いちぎょう', '亮太': 'りょうた', '家中': 'いえじゅう', '何十枚': 'なんじゅうまい', '何百枚': 'なんびゃくまい', '一杯': 'いっぱい', '正義': 'せいぎ', '「未」': '「み」', '船山に': 'ふねやまに', '山道': 'やまみち', '目分量': 'めぶんりょう', '「来」': '「らい」', '健人': 'けんと', '日本国憲法': 'にほんこくけんぽう', '土器': 'どき', '東大寺': 'とうだいじ', '「明」': '「めい」', '松前': 'まつまえ', '河原': 'かわら', '発明家': 'はつめいか', '一発目': 'いっぱつめ', '当時、都では': 'とうじ、みやこでは', '都を新しく': 'みやこをあたらしく', '中南米': 'ちゅうなんべい', '宝物': 'たからもの', '町中を': 'まちじゅうを', '絹糸': 'きぬいと', '中谷': 'なかや', '亮': 'りょう', '大樹': 'だいき', '素ぶり': 'すぶり', '家で飼': 'いえでか', '何千枚': 'なんぜんまい', '「希」': '「き」', '毎回的の': 'まいかいまとの', '口に 苦し': 'くちに にがし', '春風に': 'はるかぜに', '一日中': 'いちにちじゅう', '一年中': 'いちねんじゅう', '国中': 'くにじゅう', '体中': 'からだじゅう', '学校中': 'がっこうじゅう', '日本中': 'にほんじゅう', '町中　': 'まちじゅう　', '意気地': 'いくじ', '活気付く': 'かっきづく', '位置付ける': 'いちづける', '元気付ける': 'げんきづける', '米作り': 'こめづくり', '10画': '10かく', '十分以内': 'じっぷんいない', '久重': 'ひさしげ', '久留米': 'くるめ', '佐伯': 'さえき', '楚の国': 'そのくに', '軽々': 'かるがる', '兵十': 'ひょうじゅう', 'けい示': 'けいじ', '「憂」': '「ゆう」', '三輪車': 'さんりんしゃ', '亮一': 'りょういち',
}


# 形態素解析の あとで、前後を 見て 1字の 読みを 直す(FIX は「語」で 直すので、「事実を」の ような 熟語まで かわって しまう ものは ここで)。
# {漢字|よみ} の 形の 文に たいして 上から じゅんに re.sub する。(?<!\}) は「前が 漢字では ない」(熟語の 一部では ない)。
_HA = str.maketrans('はひふへほ', 'ぱぴぷぺぽ')
_ONE_CNT = '個|冊|分|分間|匹|周|品|回|回転|対|才|拍|曲|歩|滴|点|球|着|票|種類|級|軒|通|週間|階|頭|勝|光年|直線'
_ONE_KANA = 'か(?=\\{?[月所]|しょ|げつ)|かい|けん|こ(?=[がのほ])|さつ|しゅう|しゅん|てき|とう|ぴき|ぷん'


def _soku(num):
    """一・六・八・十・百 の あとの 助数詞で つまる 音(いっかい・じっぷん)に する"""
    def f(m):
        nx = m.group(2)
        if nx.startswith('{'):
            w, r = nx[1:-1].split('|')
            if w.startswith('分') and r[0] not in 'ふぷ':   # 十分(じゅうぶん)は そのまま
                return m.group(0)
            nx = '{%s|%s}' % (w, r[0].translate(_HA) + r[1:])
        return '{%s|%s}%s' % (m.group(1), num, nx)
    return f


POST = [
    # 実(み)・種(たね)・葉(は) など、1字で 使う ときは 訓読み
    (r'(?<!\})\{実\|じつ\}(?=[をがでの]|$)', '{実|み}'),
    (r'(?<=の)( ?)\{実\|じつ\}(?=は)', r'\1{実|み}'),
    (r'\{実\|じつ\}(?=けん)', '{実|じっ}'),
    (r'(?<![}るぐ])\{種\|しゅ\}', '{種|たね}'),
    (r'(?<!\})\{葉\|よう\}(?=が)', '{葉|は}'),
    (r'\{虫眼\|むしめ\}\{鏡\|きょう\}', '{虫眼鏡|むしめがね}'),
    (r'(?<!\{望遠\|ぼうえん\})(?<!び)\{鏡\|きょう\}', '{鏡|かがみ}'),
    (r'(?<!\})\{的\|てき\}(?=に\{?当)', '{的|まと}'),
    (r'\{弦\|げん\}(?=が\{鳴)', '{弦|つる}'),
    (r'(?<!\})\{時\|じ\}(?=[にの])', '{時|とき}'),
    (r'(?<=「)\{月\|がつ\}', '{月|つき}'),
    (r'(?<=[ 　」。、])\{店\|てん\}', '{店|みせ}'),
    (r'(?<![}ぁ-んァ-ン])\{体\|たい\}(?=[のじ]|\{全体)', '{体|からだ}'),
    (r'\{角\|かく\}(?=が)', '{角|かど}'),
    (r'(?<=その)( ?)\{間\|かん\}(?=[、 ])', r'\1{間|あいだ}'),
    (r'(?<=」)\{中\|ちゅう\}(?=に)', '{中|なか}'),
    (r'(?<=クラス)\{中\|ちゅう\}', '{中|じゅう}'),
    (r'(?<!\})\{日\|じつ\}(?=が)', '{日|ひ}'),
    (r'(?<!\})\{年\|ねん\}(?=を)', '{年|とし}'),
    (r'(?<![}き])\{数\|すう\}(?=[をがは])', '{数|かず}'),
    (r'(?<!\})\{音\|おん\}(?=を|」)', '{音|おと}'),
    (r'(?<=の )\{市\|し\}(?=が)', '{市|いち}'),
    (r'(?<!\})\{池\|ち\}', '{池|いけ}'),
    (r'^\{綿\|めん\}(?=の\{実)', '{綿|わた}'),
    (r'(?<=[ウエ] )\{上\|じょう\}(?=の)', '{上|うえ}'),
    (r'(?<=[ウエ] )\{下\|か\}(?=の)', '{下|した}'),
    (r'\{上\|じょう\}(?=\{一段)', '{上|かみ}'),
    (r'\{下\|か\}(?=\{一段)', '{下|しも}'),
    # 一つぶ・一さら・一はり(訓読みの 助数詞)
    (r'\{一\|いち\}(?=\{[粒皿針]\|)', '{一|ひと}'),
    # 数と 助数詞:いっかい・いっさつ・いっぽ・はっしゅうかん・じっぷん・ひゃっかい
    (r'\{(一)\|いち\}(\{(?:%s)\|[^}]*\})' % _ONE_CNT, _soku('いっ')),
    (r'\{(一)\|いち\}((?:%s))' % _ONE_KANA, _soku('いっ')),
    (r'\{(六)\|ろく\}(\{回\|[^}]*\}|か(?=\{?月|げつ))', _soku('ろっ')),
    (r'\{(八)\|はち\}(\{週(?:間)?\|[^}]*\})', _soku('はっ')),
    (r'\{(十)\|じゅう\}(\{(?:個|分|回|才|歳|点|週間)\|[^}]*\}|かい|こ(?=[もの ]|$)|さつ(?!ま)|ぷん)', _soku('じっ')),
    (r'\{(百)\|ひゃく\}(\{(?:個|回|歩)\|[^}]*\}|こ(?=[もの ]|$))', _soku('ひゃっ')),
]


def post_fix(m):
    for pat, rep in POST:
        m = re.sub(pat, rep, m)
    return m


def hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


def align(surface, reading):
    """「読ん」+「よん」→ [('読', 'よ'), ('ん', None)] のように 漢字の ところだけに 読みを わりあてる"""
    runs = RUN.findall(surface)
    pat = ''.join('(.+?)' if HAS_KANJI.match(r) else re.escape(hira(r)) for r in runs)
    m = re.fullmatch(pat, reading)
    if not m:
        return [(surface, reading)]
    out, i = [], 0
    for r in runs:
        if HAS_KANJI.match(r):
            i += 1
            out.append((r, m.group(i)))
        else:
            out.append((r, None))
    return out


tagger = fugashi.Tagger()


def tokens(text):
    """FIX の 語を さきに さがして、のこりを 形態素解析する"""
    keys = sorted(FIX, key=len, reverse=True)
    pos, out = 0, []
    pat = re.compile('|'.join(map(re.escape, keys)))
    for m in pat.finditer(text):
        out += tag(text[pos:m.start()])
        out += align(m.group(0), FIX[m.group(0)])
        pos = m.end()
    out += tag(text[pos:])
    return out


def tag(text):
    out, pos = [], 0
    for w in tagger(text):
        s = w.surface
        # 形態素解析は 空白を 消すので、もとの 文を たどって 空白も そのまま のこす
        i = text.find(s, pos)
        if i < 0:
            continue
        if i > pos:
            out.append((text[pos:i], None))
        pos = i + len(s)
        k = getattr(w.feature, 'kana', None)
        if not HAS_KANJI.search(s) or not k or k == '*':
            out.append((s, None))
        else:
            out += align(s, hira(k))
    if pos < len(text):
        out.append((text[pos:], None))
    return out


def markup(text):
    segs = tokens(text)
    plain = ''.join(s for s, _ in segs)
    if plain != text:                     # 空白などが ずれたら、ふりがなを あきらめて もとの 文に する
        return None
    return post_fix(''.join(f'{{{s}|{r}}}' if r else s for s, r in segs))


def main():
    table, lost = {}, []
    for path in sorted(root.glob('src/data/read*.json')):
        for d in json.loads(path.read_text(encoding='utf-8')):
            texts = [d['passage']] + [q['q'] for q in d['questions']] + \
                    [c for q in d['questions'] if not q.get('t') for c in q['c']] + d['vocab'] + \
                    [x[0] if isinstance(x, list) else x for q in d['questions'] if q.get('t') in ('tf', 'order') for x in q['items']] + \
                    [q['ex'] for q in d['questions'] if q.get('t') == 'free' and q.get('ex')]
            for t in texts:
                if t in table or not HAS_KANJI.search(t):
                    continue
                m = markup(t)
                if m is None:
                    lost.append(t[:30])
                else:
                    table[t] = m

    # --- 語句の 意味(src/data/vocab_mean.tsv。「意味を えらぶ」問題の 選択肢) ---
    vm = root / 'src' / 'data' / 'vocab_mean.tsv'
    if vm.exists():
        for line in vm.read_text(encoding='utf-8').splitlines():
            if not line.strip() or line.startswith('#'):
                continue
            t = line.split('\t')[1]
            if t in table or not HAS_KANJI.search(t):
                continue
            m = markup(t)
            if m is None:
                lost.append(t[:30])
            else:
                table[t] = m

    # --- ことばの きまり(src/data/kimari.txt)の 文 ---
    # データに もともと ある ｜漢字《よみ》 は そのまま のこし(アプリが「むずかしい 漢字」と して あつかう)、
    # のこりの 漢字に {漢字|よみ} を つける。
    sys.path.insert(0, str(root / 'tools'))
    from kimari import load_kimari
    EXPL = re.compile(r'(｜[^《]+《[^》]+》)')
    km_texts = []
    for t in load_kimari(root / 'src' / 'data' / 'kimari.txt'):
        for sec in t['sections']:
            km_texts += [sec['title'], sec['inst']] + sec.get('legend', []) + sec.get('box', [])
            for it in sec['items']:
                if isinstance(it, dict):
                    km_texts += it['order']
                    continue
                for q in it:
                    if q[0] in ('t', 'u'): km_texts.append(q[1])
                    elif q[0] == 'c': km_texts += q[1]
                    elif q[0] == 'w': km_texts += [q[1], q[2]]
    km_n = 0
    for t in km_texts:
        if t in table or not HAS_KANJI.search(EXPL.sub('', t)):
            continue
        out = []
        for part in EXPL.split(t):
            if EXPL.fullmatch(part) or not HAS_KANJI.search(part):
                out.append(part)
            else:
                m = markup(part)
                if m is None:
                    lost.append(part[:30])
                    m = part
                out.append(m)
        table[t] = ''.join(out)
        km_n += 1
    print(f'ことばの きまり: {km_n} 文')

    pathlib.Path(root / 'src' / 'data' / 'ruby.json').write_text(
        json.dumps(table, ensure_ascii=False, indent=0) + '\n', encoding='utf-8')
    print(f'ruby.json: {len(table)} 文に ふりがな', f'(あきらめた {len(lost)} 文)' if lost else '')
    for t in lost[:10]:
        print('  -', t)


if __name__ == '__main__':
    main()
