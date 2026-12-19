"""Sonde Wikisource : télécharge, pour chaque auteur de poetree/auteurs.json, la page d'auteur
et un échantillon des pages qu'elle cite (wikitexte, HTML rendu, modèles, catégories, sous-pages).
Sert à étudier la structure des pages ; le résultat va sur la branche « sonde »."""
import json, os, pathlib, time, urllib.parse, urllib.request, urllib.error, gzip
UA = 'poemes-app/1.0 (https://github.com/dftczz2nzj-bit/poemes; sonde)'
OUT = pathlib.Path('sortie'); OUT.mkdir(exist_ok=True)
N_LIENS = int(os.environ.get('N_LIENS', 150)); N_HTML = int(os.environ.get('N_HTML', 150)); LANG = os.environ.get('LANG_WS', 'fr')
FIN = time.time() + 60 * float(os.environ.get('MINUTES', 320))
def get(l, **p):
    p.update(format='json', formatversion=2)
    url = f'https://{l}.wikisource.org/w/api.php?' + urllib.parse.urlencode(p)
    for e in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                time.sleep(0.15); return json.load(r)
        except Exception as x:
            if e == 3: return {'erreur': str(x)}
            time.sleep(4 * (e + 1))
def parse(l, t):
    j = get(l, action='parse', page=t, prop='text|links|templates|categories|sections|displaytitle', redirects=1)
    p = j.get('parse') or {}
    return {'title': p.get('title'), 'html': (p.get('text') or '')[:20000], 'links': [x['title'] for x in p.get('links', []) if x.get('ns') == 0 and x.get('exists')],
            'templates': [x['title'] for x in p.get('templates', [])], 'categories': [x['category'] for x in p.get('categories', [])],
            'sections': [s.get('line') for s in p.get('sections', [])], 'err': j.get('error', {}).get('code') or j.get('erreur')}
def infos(l, titres):
    out = {}
    for i in range(0, len(titres), 40):
        lot = titres[i:i + 40]
        j = get(l, action='query', titles='|'.join(lot), prop='revisions|categories|templates|pageprops|info', rvprop='content', rvslots='main',
                cllimit='max', tllimit='max', redirects=1)
        q = j.get('query', {})
        red = {r['to']: r['from'] for r in q.get('redirects', [])}
        for p in q.get('pages', []):
            wt = (((p.get('revisions') or [{}])[0].get('slots') or {}).get('main') or {}).get('content', '')
            out[red.get(p['title'], p['title'])] = {'title': p['title'], 'missing': p.get('missing', False), 'len': p.get('length'), 'wt': wt[:8000],
                'cats': [c['title'] for c in p.get('categories', [])], 'tpl': [t['title'] for t in p.get('templates', [])][:60],
                'qid': (p.get('pageprops') or {}).get('wikibase_item'), 'disambig': 'disambiguation' in (p.get('pageprops') or {})}
    return out
def wd(ids):
    out = {}
    ids = [i for i in dict.fromkeys(ids) if i]
    for i in range(0, len(ids), 50):
        u = 'https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode({'action': 'wbgetentities', 'ids': '|'.join(ids[i:i+50]), 'props': 'claims|labels', 'languages': 'en|fr', 'format': 'json'})
        for e in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60) as r: j = json.load(r); break
            except Exception:
                j = {}; time.sleep(4 * (e + 1))
        for k, v in j.get('entities', {}).items():
            c = v.get('claims', {})
            val = lambda p: [((x.get('mainsnak') or {}).get('datavalue') or {}).get('value') for x in c.get(p, [])]
            ids_ = lambda p: [x.get('id') for x in val(p) if isinstance(x, dict) and x.get('id')]
            out[k] = {'label': (v.get('labels', {}).get('fr') or v.get('labels', {}).get('en') or {}).get('value'),
                      'P31': ids_('P31'), 'P629': ids_('P629'), 'P50': ids_('P50'), 'P7937': ids_('P7937'), 'P361': ids_('P361'), 'P1433': ids_('P1433'),
                      'P577': [x.get('time') for x in val('P577') if isinstance(x, dict)]}
    return out
def sous(l, t):
    j = get(l, action='query', list='allpages', apprefix=t + '/', apnamespace=0, aplimit=60)
    return [x['title'] for x in j.get('query', {}).get('allpages', [])]
if __name__ != '__main__': AUTEURS = json.load(open('poetree/auteurs.json')) + [{'l': 'en', 'w': 'Author:Rudyard Kipling'}, {'l': 'fr', 'w': 'Auteur:Rudyard Kipling'}]
else: AUTEURS = json.load(open('poetree/auteurs.json')) + [{'l': 'en', 'w': 'Author:Rudyard Kipling'}, {'l': 'fr', 'w': 'Auteur:Rudyard Kipling'}]
for a in (AUTEURS if __name__ == '__main__' else []):
    if a['l'] != LANG or time.time() > FIN: continue
    l, w = a['l'], a['w']; nom = (l + '_' + w.split(':', 1)[1]).replace(' ', '_').replace('/', '_')
    f = OUT / (nom + '.json.gz')
    if f.exists(): continue
    print(l, w, flush=True)
    auteur = parse(l, w); auteur['wt'] = infos(l, [w]).get(w, {}).get('wt', '')
    liens = [t for t in auteur['links'] if ':' not in t.split('/')[0] or l not in ('en',)][:N_LIENS]
    pages = infos(l, liens)
    for i, t in enumerate(liens[:N_HTML]):
        if time.time() > FIN: break
        pages.setdefault(t, {})['parse'] = parse(l, t)
        pages[t]['sous'] = sous(l, pages[t].get('title') or t)
        for s in (pages[t]['sous'][:3] if i < 40 else []):  # quelques sous-pages, pour voir les poèmes eux-mêmes
            pages.setdefault(s, {})['parse'] = parse(l, s)
    sp = [s for t in liens for s in pages.get(t, {}).get('sous', [])[:3]]
    pages.update({k: {**pages.get(k, {}), **v} for k, v in infos(l, [s for s in sp if 'wt' not in pages.get(s, {})]).items()})
    qs = [p.get('qid') for p in pages.values()] + [infos(l, [w]).get(w, {}).get('qid')]
    ents = wd(qs); ents.update(wd([x for e in ents.values() for x in e['P629'] + e['P361'] + e['P1433']]))
    f.write_bytes(gzip.compress(json.dumps({'l': l, 'w': w, 'auteur': auteur, 'pages': pages, 'wikidata': ents}, ensure_ascii=False).encode()))
print('fini')
