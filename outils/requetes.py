"""Exécute les requêtes de outils/requetes.json (liste de [nom, url]) et range les réponses dans reponses/ (branche « reponses »)."""
import json, pathlib, time, urllib.request
UA = 'poemes-app/1.0 (https://github.com/dftczz2nzj-bit/poemes; banc d essai)'
out = pathlib.Path('reponses'); out.mkdir(exist_ok=True); res = {}
for nom, url in json.load(open('outils/requetes.json')):
    for e in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r: res[nom] = json.load(r); break
        except Exception as x: res[nom] = {'erreur': str(x)}; time.sleep(3)
    time.sleep(0.1)
(out / 'reponses.json').write_text(json.dumps(res, ensure_ascii=False))
