// primero la red (para recibir mejoras y precios); sin conexión, la última copia
const CACHE='atlas-v1';
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(CACHE).then(c=>c.addAll(['./','index.html','manifest.webmanifest','icon-180.png'])))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET'||new URL(e.request.url).origin!==location.origin)return;
  e.respondWith(fetch(e.request.url,{cache:'no-cache'}).then(r=>{if(r.ok){const copy=r.clone();caches.open(CACHE).then(c=>c.put(e.request,copy))}return r}).catch(()=>caches.match(e.request,{ignoreSearch:true})));
});
// avisos: solo cuando hay un informe nuevo
self.addEventListener('push',e=>{let m={};try{m=e.data.json()}catch(x){}
  e.waitUntil(self.registration.showNotification('A.T.L.A.S.',{body:String(m.body||'Informe listo'),icon:'icon-192.png',tag:'informe'}))});
self.addEventListener('notificationclick',e=>{e.notification.close();
  e.waitUntil(self.clients.matchAll({type:'window',includeUncontrolled:true}).then(l=>{if(l[0]){l[0].postMessage('asesores');return l[0].focus()}return self.clients.openWindow('./#asesores')}))});
