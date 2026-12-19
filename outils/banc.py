"""Banc d'essai : ouvre l'application dans un navigateur sans écran et fait trier les œuvres de chaque auteur,
avec le vrai Wikisource. Le résultat (natures, liste finale, pages écartées) va sur la branche « banc »."""
import asyncio, json, pathlib, subprocess, time, sys
from playwright.async_api import async_playwright
cfg = json.load(open('outils/banc.json'))
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8765'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
async def main():
    out = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for a in cfg['auteurs']:
            c = await b.new_context(service_workers='block'); pg = await c.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto('http://localhost:8765/index.html'); await pg.wait_for_timeout(1500)
            t0 = time.time()
            try:
                r = await pg.evaluate("""async ([l,w,n,ouvrir])=>{const a={n,l,w,c:[]};S.authors.push(a);save();
                 const all=await authorWorks(a);const avant=[...a.c];await classerAuteur(a,all,()=>true,{force:true});
                 const nat={};for(const[k,v]of Object.entries(S.nat||{}))nat[k.slice(l.length+1)]=v;
                 const essais={};for(const t of ouvrir){try{const p=await page(l,t,0,{n},n);essais[t]=p?[p.title,!!p.doc.querySelector('.poem,.prp-pages-output'),p.doc.body.textContent.trim().slice(0,160)]:null}catch(e){essais[t]='erreur '+e.message}}
                 let ui='',poemes=null;if(ouvrir.length){show(author(a));for(let i=0;i<90&&!S.wd?.[l+':'+n];i++)await new Promise(f=>setTimeout(f,1000));await new Promise(f=>setTimeout(f,3000));ui=document.querySelector('main,#app,body').innerText.slice(0,6000);
                  try{const e=await everyPoem(a);poemes={n:e.poems.length,ex:e.poems.slice(0,400).map(x=>x.t)}}catch(e){poemes='erreur '+e.message}}
                 const nat2={};for(const[k,v]of Object.entries(S.nat||{}))nat2[k.slice(l.length+1)]=v;
                 return{ui,poemes,nat2,wd:S.wd?.[l+':'+n],c2:[...a.c],liens:all.map(x=>[x.t,x.section]),c:a.c,kind:Object.fromEntries(Object.entries(S.kind||{}).map(([k,v])=>[k.slice(l.length+1),v])),cache:Object.keys(S.hidden||{}).map(k=>k.slice(l.length+1)),nat,essais}}""",
                    [a['l'], a['w'], a['n'], a.get('ouvrir', [])])
            except Exception as e:
                r = {'erreur': str(e)}
            r['secondes'] = round(time.time() - t0); r['erreurs_js'] = errs[:5]
            out[a['l'] + ':' + a['n']] = r; print(a['n'], r.get('secondes'), len(r.get('c', [])), flush=True)
            await c.close()
        await b.close()
    pathlib.Path('banc').mkdir(exist_ok=True); pathlib.Path('banc/resultat.json').write_text(json.dumps(out, ensure_ascii=False))
asyncio.run(main()); srv.terminate()
