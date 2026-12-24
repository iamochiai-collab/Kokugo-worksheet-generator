"""「名作を読もう」の データを 作る。

  python3 tools/make_meisaku.py   → src/data/meisaku.json

src/meisaku/<id>.txt      本文(青空文庫。漢字《よみ》つき)と、==== の あとに 底本・入力・校正の 記録
src/meisaku/scenes*.txt   作品(@)・場面(s 段落の はんい|名前)・語句(v)・問い(q 問い|正しい 答え|まちがい|まちがい)

ふりがな:本文に ある 《よみ》を いちばんに 使い、同じ 作品の 同じ 語にも 使う。のこりは tools/furigana.py と 同じ やり方。
"""
import json, pathlib, re, sys
root = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / 'tools'))
import furigana as F
K = F.KANJI_CH
SRC = root / 'src' / 'meisaku'
RB = re.compile(rf'(?:｜([^《｜]+)|([{K}]+))《([^》]+)》')
# 作品の 中での 読み(形態素解析が まちがえる もの)
FIXW = json.loads((SRC / 'yomi.json').read_text(encoding='utf-8')) if (SRC / 'yomi.json').exists() else {}


def plain(s):
    return RB.sub(lambda m: m.group(1) or m.group(2), s)


def mark(raw, known, fix):
    """本文 1段落 → {漢字|よみ} つき"""
    out, pos = [], 0
    def rest(t):
        if not t: return ''
        # 作品ごとの 読み → 解析
        res = ''
        keys = sorted(fix, key=len, reverse=True)
        parts = re.split('(' + '|'.join(map(re.escape, keys)) + ')', t) if keys else [t]
        for p in parts:
            if p in fix:
                res += ''.join(f'{{{a}|{b}}}' if b else a for a, b in F.align(p, fix[p]))
            elif p:
                m = F.markup(p) if F.HAS_KANJI.search(p) else p
                if m is None: sys.exit('ふりがな: ' + p[:40])
                res += re.sub(r'\{([^|}]+)\|([^}]+)\}', lambda x: '{%s|%s}' % (x.group(1), known.get(x.group(1), x.group(2))), m)
        return res
    # ルビの ところは 目じるしに おきかえて、まわりは つなげた まま 解析すると 文の つながりが きれないが、
    # 読みが まざらない ように 前後で 分ける
    for m in RB.finditer(raw):
        out.append(rest(raw[pos:m.start()]))
        out.append('{%s|%s}' % (m.group(1) or m.group(2), F.hira(m.group(3))))
        pos = m.end()
    out.append(rest(raw[pos:]))
    return ''.join(out)


works, ruby, mean, bad = [], {}, {}, []
W = S = None
for f in sorted(SRC.glob('scenes*.txt')):
    for ln, line in enumerate(f.read_text(encoding='utf-8').split('\n'), 1):
        if not line.strip() or line.startswith('#'): continue
        k, body = line[0], line[2:]
        if k == '@':
            wid, title, author, frm, note = body.split('|')
            txt, src = (SRC / f'{wid}.txt').read_text(encoding='utf-8').split('\n====\n')
            paras = txt.split('\n')
            known = {}
            for p in paras:
                for m in RB.finditer(p):
                    b = m.group(1) or m.group(2)
                    if len(b) >= 2 or b not in '一二三': known.setdefault(b, F.hira(m.group(3)))
            fix = {**FIXW.get('_all', {}), **FIXW.get(wid, {})}
            for b in fix.pop('_drop', []): known.pop(b, None)
            who = {}
            for key in ('底本', '入力', '校正'):
                m = re.search(rf'^{key}：(.+)$', src, re.M)
                if m: who[key] = m.group(1).strip()
            W = {'id': wid, 'title': title, 'author': author, 'from': int(frm), 'note': note, 'src': who, 'scenes': []}
            W['_p'], W['_k'], W['_f'] = paras, known, fix
            works.append(W)
        elif k == 's':
            rng, name = body.split('|')
            idx = []
            for r in rng.split(','):
                a, _, b = r.partition('-')
                idx += range(int(a), int(b or a) + 1)
            raw = [W['_p'][i] for i in idx]
            # 「＋」で はじまる 行は、長い 段落を とちゅうで 分けた もの(まえの 行に つづける)
            glue = lambda xs: '\n'.join(xs).replace('\n＋', '').lstrip('＋')
            ps = glue([plain(x) for x in raw])
            ruby[ps] = glue([mark(x, W['_k'], W['_f']) for x in raw])
            S = {'id': f"m-{W['id']}-{len(W['scenes']) + 1:02d}", 'name': name, 'passage': ps, 'questions': [], 'vocab': []}
            W['scenes'].append(S); S['_i'] = idx
        elif k == 'v':
            for x in body.split(';'):
                w, m = x.split('=')
                if w in mean and mean[w] != m: bad.append(f'{f.name}:{ln} 意味が 2つ: {w}')
                mean[w] = m; S['vocab'].append(w)
        elif k == 'q':
            q, *c = body.split('|')
            if len(c) != 3 or len(set(c)) != 3: bad.append(f'{f.name}:{ln} 選択肢: {body}')
            S['questions'].append({'q': q, 'c': c, 'a': 0})
for W in works:
    seen = [i for s in W['scenes'] for i in s.pop('_i')]
    miss = [i for i in range(len(W['_p'])) if i not in seen]
    print(W['title'], len(W['scenes']), '場面', max(len(s['passage']) for s in W['scenes']), '字まで', '使わない段落', [W['_p'][i][:12] for i in miss])
    if len(seen) != len(set(seen)) or seen != sorted(seen): bad.append(W['title'] + ' 段落の じゅん')
    for s in W['scenes']:
        if not 3 <= len(s['questions']) <= 4: bad.append(s['id'] + ' 問いの 数')
        for t in [s['name']] + s['vocab'] + [q['q'] for q in s['questions']] + [c for q in s['questions'] for c in q['c']]:
            if F.HAS_KANJI.search(t): ruby[t] = mark(t, W['_k'], W['_f'])
    for t in (W['title'], W['author'], W['note']):
        if F.HAS_KANJI.search(t): ruby[t] = mark(t, W['_k'], W['_f'])
    for k in ('_p', '_k', '_f'): del W[k]
for m in mean.values():
    if F.HAS_KANJI.search(m) and m not in ruby: ruby[m] = F.markup(m) or m
for t, m in ruby.items():
    if re.sub(r'\{([^|}]+)\|[^}]+\}', r'\1', m) != t: bad.append('ふりがなが ずれた: ' + t[:30])
for b in bad: print('NG', b)
(root / 'src' / 'data' / 'meisaku.json').write_text(json.dumps({'works': works, 'ruby': ruby, 'mean': mean}, ensure_ascii=False, indent=0) + '\n', encoding='utf-8')
print(len(works), '作品', sum(len(w['scenes']) for w in works), '場面', sum(len(s['questions']) for w in works for s in w['scenes']), '問', len(ruby), 'ふりがな')
sys.exit(1 if bad else 0)
