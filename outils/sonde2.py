"""Sonde 2 : pour chaque auteur, catégories de TOUS les liens de sa page, et chaînes d'aiguillage suivies jusqu'au texte."""
import json, os, pathlib, time, gzip, re, sys
sys.path.insert(0, 'outils')
from sonde import get, parse, infos, sous, wd, AUTEURS, UA
LANG = os.environ.get('LANG_WS', 'fr'); OUT = pathlib.Path('sortie2'); OUT.mkdir(exist_ok=True)
ROUTE = re.compile(r'(Versions pages|Disambiguation pages|disambiguation|Homonymie|Éditions multiples|Traductions multiples|Translations pages|^Catégorie:Œuvres$)')
def route(p): return any(ROUTE.search(c) for c in p.get('cats', [])) or re.search(r'\{\{\s*(versions|disambiguation|homonymie|translations|similar)', p.get('wt', ''), re.I)
for a in AUTEURS:
    if a['l'] != LANG: continue
    l, w = a['l'], a['w']; print(l, w, flush=True)
    au = parse(l, w); liens = au['links']
    P = infos(l, liens)
    chaines = {}
    todo = [(t, 0) for t, p in P.items() if route(p)][:120]
    vus = set()
    while todo:
        t, d = todo.pop(0)
        if t in vus or d > 3: continue
        vus.add(t)
        pr = parse(l, t); cibles = [x for x in pr['links'] if not x.startswith(('Author:', 'Auteur:'))][:12]
        inf = infos(l, cibles)
        chaines[t] = {'d': d, 'html': pr['html'][:6000], 'cibles': {k: {kk: v.get(kk) for kk in ('cats', 'len', 'qid', 'title')} | {'wt': v.get('wt', '')[:1500]} for k, v in inf.items()}}
        for k, v in inf.items():
            if route(v): todo.append((k, d + 1))
            elif d < 3 and len(chaines) < 400:
                ss = sous(l, v.get('title') or k)
                chaines[t]['cibles'][k]['sous'] = ss[:60]
    pathlib.Path(OUT / (l + '_' + w.split(':', 1)[1].replace(' ', '_').replace('/', '_') + '.json.gz')).write_bytes(
        gzip.compress(json.dumps({'l': l, 'w': w, 'liens': liens, 'pages': {k: {kk: v.get(kk) for kk in ('cats', 'len', 'qid', 'title', 'disambig')} | {'wt': v.get('wt', '')[:2500]} for k, v in P.items()}, 'chaines': chaines}, ensure_ascii=False).encode()))
print('fini')
