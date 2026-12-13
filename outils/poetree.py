"""Copie dans le dépôt les listes et les textes de PoeTree pour les auteurs de poetree/auteurs.json.
PoeTree refuse les appels d'une application web (CORS) : ce script tourne sur GitHub.
Ce qui est déjà copié n'est pas retéléchargé ; relancer complète."""
import json, os, pathlib, subprocess, time, urllib.parse, urllib.request, urllib.error

API = os.environ.get('POETREE_API', 'https://poetree.org/api/')
WS = os.environ.get('WIKISOURCE_API', 'https://{}.wikisource.org/w/api.php')
ROOT = pathlib.Path('poetree')
UA = 'poemes-app/1.0 (https://github.com/dftczz2nzj-bit/poemes)'
FIN = time.time() + 60 * float(os.environ.get('MINUTES', 100))
journal = []

def note(*m):
    journal.append(' '.join(map(str, m)))
    print(journal[-1], flush=True)

def get(url):
    for essai in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or essai == 3: raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if essai == 3: raise
        time.sleep(5 * (essai + 1))

def ecrire(chemin, donnees):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(donnees, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

def wikidata(l, titre):
    q = urllib.parse.urlencode({'action': 'query', 'prop': 'pageprops', 'titles': titre, 'format': 'json'})
    for page in get(WS.format(l) + '?' + q).get('query', {}).get('pages', {}).values():
        return page.get('pageprops', {}).get('wikibase_item')

def publier(final=False):
    """Enregistre au fil de l'eau ; la page n'est republiée que toutes les dix minutes et à la fin."""
    global publie, attente
    if not os.environ.get('PUBLIER'): return
    run = lambda *c: subprocess.run(c, check=True)
    run('git', 'add', 'poetree')
    if subprocess.run(['git', 'diff', '--cached', '--quiet']).returncode:
        run('git', 'commit', '-qm', 'Copie des données PoeTree')
        run('git', 'pull', '-q', '--rebase')
        run('git', 'push', '-q')
        attente = True
    if attente and (final or time.time() - publie > 600):
        run('gh', 'api', '-X', 'POST', f"repos/{os.environ['GITHUB_REPOSITORY']}/pages/builds", '--silent')
        publie, attente = time.time(), False

publie, attente = 0, False

def demandes(liste):
    """Ajoute à auteurs.json ceux que l'application vient d'envoyer."""
    try:
        recus = json.loads(os.environ.get('AUTEURS') or '[]')
        assert isinstance(recus, list)
    except (ValueError, AssertionError):
        return note('Demande illisible')
    for a in recus[:200]:
        if not isinstance(a, dict): continue
        l, w = a.get('l'), a.get('w')
        if l in LANGUES and isinstance(w, str) and 0 < len(w) <= 200 and w.isprintable() and {'l': l, 'w': w} not in liste:
            liste.append({'l': l, 'w': w})
    (ROOT / 'auteurs.json').write_text('[\n' + ',\n'.join(' ' + json.dumps(a, ensure_ascii=False) for a in liste) + '\n]\n', encoding='utf-8')

def auteur(l, titre, index):
    absent = {'n': 0}
    qid = wikidata(l, titre)
    if not qid:
        index[f'{l}:{titre}'] = absent
        return note(l, titre, ': pas de fiche Wikidata')
    q = urllib.parse.urlencode({'corpus': l, 'wiki': qid})
    try:
        poemes, sources = get(API + 'poems?' + q), get(API + 'sources?' + q)
    except urllib.error.HTTPError as e:
        if e.code not in (400, 404, 422): raise
        poemes, sources = [], []
    if not isinstance(poemes, list) or not poemes:
        index[f'{l}:{titre}'] = absent
        return note(l, titre, ': absent de PoeTree')
    poemes = [p for p in poemes if not p.get('duplicate')]
    liste = ROOT / f'{l}-{qid}.json'
    garde = ('id_', 'title', 'id_source', 'year_created_from', 'year_created_to')
    # la liste d'abord : elle est utilisable avant que tous les textes soient là
    ecrire(liste, {
        'sources': [{'id_': s['id_'], 'title': s.get('title')} for s in sources if isinstance(sources, list)],
        'poems': [{k: p.get(k) for k in garde} for p in poemes]})
    index[f'{l}:{titre}'] = {'f': f'{l}-{qid}', 'n': len(poemes)}
    ecrire(ROOT / 'index.json', index)
    publier()
    textes, complet = 0, True
    for p in poemes:
        cible = ROOT / 't' / l / f"{int(p['id_'])}.json"
        if cible.exists():
            textes += 1
            continue
        if time.time() > FIN:
            complet = False
            break
        try:
            corps = get(API + f"poem?corpus={l}&id_poem={int(p['id_'])}&words=0").get('body') or []
        except Exception as e:
            note(l, titre, ': poème', p['id_'], 'non copié,', e)
            complet = False
            continue
        strophes, derniere = [], object()
        for v in corps:
            if v.get('id_stanza') != derniere:
                derniere = v.get('id_stanza')
                strophes.append([])
            strophes[-1].append(v.get('text') or '')
        if not strophes: continue
        ecrire(cible, strophes)
        textes += 1
        time.sleep(0.1)
    if complet: index[f'{l}:{titre}']['c'] = 1
    note(l, titre, ':', len(poemes), 'poèmes,', textes, 'textes')

LANGUES = ('cs', 'de', 'en', 'es', 'fr', 'hu', 'it', 'no', 'pt', 'ru', 'sl')
fichier = ROOT / 'index.json'
index = json.loads(fichier.read_text(encoding='utf-8')) if fichier.exists() else {}
liste = json.loads((ROOT / 'auteurs.json').read_text(encoding='utf-8'))
demandes(liste)
cle = lambda a: f"{a['l']}:{a['w']}"
# les nouveaux d'abord ; ceux qui sont complets ou absents ne sont pas redemandés
a_faire = sorted((a for a in liste if not (index.get(cle(a), {}).get('c') or index.get(cle(a), {}).get('n') == 0)),
                 key=lambda a: cle(a) in index)
if a_faire:
    # si PoeTree refuse le robot, ne rien noter comme absent
    try:
        get(API + 'corpora')
    except Exception as e:
        note('PoeTree ne répond pas au robot :', type(e).__name__, e)
        a_faire = []
for a in a_faire:
    if time.time() > FIN:
        note('Temps écoulé : relancer pour continuer.')
        break
    try:
        auteur(a['l'], a['w'], index)
    except Exception as e:
        note(a['l'], a['w'], ': échec,', type(e).__name__, e)
    ecrire(fichier, index)
    publier()
(ROOT / 'journal.txt').write_text('\n'.join(journal) + '\n', encoding='utf-8')
publier(final=True)
