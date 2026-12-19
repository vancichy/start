// Praca bez internetu: najpierw sieć (żeby od razu dostać nową wersję), po 4 s lub bez sieci – zapisana kopia.
const CACHE = 'przepisy-04942eb063';
const FILES = ['./', './index.html', './manifest.webmanifest', './ikona-180.png', './ikona-192.png', './ikona-512.png'];
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES.map(f => new Request(f, { cache: 'reload' }))))); });
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== location.origin) return;
  const fromCache = () => caches.match(req, { ignoreSearch: true }).then(r => r || caches.match('./index.html'));
  // cache: 'no-cache' – pytaj serwer o nowszą wersję, nie bierz kopii z pamięci przeglądarki (GitHub trzyma ją 10 min)
  const net = fetch(req.mode === 'navigate' ? new Request(req.url, { cache: 'no-cache' }) : new Request(req, { cache: 'no-cache' })).then(r => { if (r.ok) { const c = r.clone(); caches.open(CACHE).then(k => k.put(req, c)); } return r; });
  e.respondWith(new Promise(resolve => {
    const t = setTimeout(() => fromCache().then(r => r && resolve(r)), 4000);
    net.then(r => { clearTimeout(t); resolve(r); }, () => { clearTimeout(t); fromCache().then(resolve); });
  }));
});
