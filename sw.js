// Rede primeiro (atualizações chegam na hora); o cache só entra quando estiver sem internet.
const C='ls3d-v1';
const BASE=['./','index.html','manifest.json','icon-192.png','icon-512.png',
 'https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js',
 'https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/GLTFLoader.js',
 'https://cdn.jsdelivr.net/npm/jszip@3.10.1/dist/jszip.min.js'];
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>Promise.allSettled(BASE.map(u=>c.add(u)))))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(n=>n.startsWith('ls3d-')&&n!==C).map(n=>caches.delete(n)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const q=e.request,u=new URL(q.url);
  if(q.method!=='GET'||(u.origin!==location.origin&&u.hostname!=='cdn.jsdelivr.net'))return;
  e.respondWith((async()=>{const c=await caches.open(C);
    // bibliotecas com versão fixa não mudam: direto do cache
    if(u.hostname==='cdn.jsdelivr.net'){const h=await c.match(q.url);if(h)return h}
    try{const r=await fetch(q);
      if(r.status===200){const old=await c.match(q),tag=r.headers.get('etag');
        if(!old||!tag||old.headers.get('etag')!==tag)e.waitUntil(c.put(q,r.clone()).catch(()=>{}))} // não regrava arquivo igual
      return r}
    catch(err){const h=await c.match(q,{ignoreSearch:q.mode==='navigate'});if(h)return h;throw err}})())});
