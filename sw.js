const C='poemes-v125', F=['./','index.html','manifest.webmanifest','icone.png','garamond.woff2','garamond-italique.woff2'];
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(F)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
/* tableaux et portraits : gardés d'une version à l'autre, pour les voir hors connexion */
const IMG='poemes-img', MAX=400;
const picture=u=>u.hostname==='upload.wikimedia.org'||(u.hostname==='commons.wikimedia.org'&&u.pathname.startsWith('/wiki/Special:FilePath/'));
async function kept(req){const c=await caches.open(IMG),hit=await c.match(req.url);if(hit)return hit;
 let r;try{r=await fetch(req.url,{mode:'cors',credentials:'omit'});}catch(e){r=await fetch(req);}
 if((r.ok||r.type==='opaque')&&new URL(req.url).searchParams.get('width')!=='330'){
  c.put(req.url,r.clone()).then(()=>c.keys()).then(k=>Promise.all(k.slice(0,Math.max(0,k.length-MAX)).map(x=>c.delete(x)))).catch(()=>{});}
 return r;}
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);
 if(e.request.method==='GET'&&picture(u))return e.respondWith(kept(e.request));
 if(e.request.method!=='GET'||u.origin!==location.origin||u.pathname.endsWith('/anglais.txt'))return;
 e.respondWith(fetch(e.request.url,{cache:'no-cache'}).then(r=>{if(r.ok){const k=r.clone();caches.open(C).then(c=>c.put(e.request,k));}return r;}).catch(()=>caches.match(e.request,{ignoreSearch:true})));});
