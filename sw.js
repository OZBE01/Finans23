// Finans23 Service Worker — çevrimdışı açılış için uygulama kabuğunu önbelleğe alır.
// Strateji: önce ağ (her zaman en güncel sürüm), ağ yoksa önbellek.
const CACHE = 'finans23-v18';
const ASSETS = ['./', './index.html', './manifest.json', './icon.svg', './apple-touch-icon.png', './icon-192.png', './icon-512.png', './icon-maskable-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  // GitHub API ve dış kaynaklar asla önbelleğe alınmaz.
  if (e.request.method !== 'GET' || url.origin !== self.location.origin) return;
  // Sorgu parametreli istekler (ör. prices.json?t=…) her seferinde farklı adres olur; önbelleğe yazılmaz, yoksa önbellek sınırsız büyür.
  if (url.search) { e.respondWith(fetch(e.request).catch(() => caches.match(e.request, { ignoreSearch: true }))); return; }
  // cache:'no-cache' → tarayıcının 10 dakikalık HTTP önbelleğini atla; GitHub'a yüklenen yeni sürüm ilk açılışta gelsin.
  e.respondWith(
    fetch(e.request, { cache: 'no-cache' })
      .then(res => {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(e.request, copy));
        return res;
      })
      .catch(() => caches.match(e.request).then(m => m || caches.match('./index.html')))
  );
});
