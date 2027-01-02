/* Offline support. V is stamped with the commit on every deploy, so each version of the app is cached whole and never mixed with another. */
const V = 'fe-dev', SHELL = ['./', 'index.html', 'app.css', 'engine.js', 'analysis.js', 'ui.js', 'coach.js', 'ask.js', 'app.js', 'player.js', 'whatif.js', 'reader.js', 'more.js', 'live.js', 'fpl.js', 'main.js', 'worker.js', 'manifest.webmanifest', 'icon-192.png', 'icon-180.png'], DATA = 'fe-data', OCR = 'fe-ocr-7';
self.addEventListener('install', e => e.waitUntil(caches.open(V).then(c => c.addAll(SHELL.map(u => new Request(u, { cache: 'reload' })))).then(() => caches.open(DATA)).then(c => Promise.all(['data.json', 'hist.json', 'past.json', 'live.json'].map(f => c.add(new Request(f, { cache: 'no-cache' })).catch(() => { })))).then(() => skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x.startsWith('fe-') && x !== V && x !== DATA && x !== OCR).map(x => caches.delete(x)))).then(() => clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url); if (e.request.method !== 'GET' || u.pathname.includes('/api/')) return;
  /* forecasts: newest first, last good copy when offline */
  if (/\/(data|hist|past|live|my-team)\.json$/.test(u.pathname) && u.origin === location.origin) return e.respondWith(fetch(e.request, { cache: 'no-cache' }).then(r => { if (r.ok) { const c = r.clone(); e.waitUntil(caches.open(DATA).then(k => k.put(e.request, c))); } return r; }).catch(() => caches.match(e.request).then(r => r || Response.error())));
  /* the screenshot reader is large and never changes between versions, so it is fetched once, on first use, and kept */
  if (u.origin === location.origin && u.pathname.includes('/ocr/')) return e.respondWith(caches.open(OCR).then(c => c.match(e.request).then(h => h || fetch(e.request).then(r => { if (r.ok) e.waitUntil(c.put(e.request, r.clone())); return r; }))));
  if (u.origin === location.origin) return e.respondWith(caches.open(V).then(c => c.match(e.request, { ignoreSearch: true })).then(h => h || fetch(e.request)));
  if (/fonts\.(googleapis|gstatic)\.com$/.test(u.hostname)) e.respondWith(caches.match(e.request).then(h => h || fetch(e.request).then(r => { const c = r.clone(); e.waitUntil(caches.open(DATA).then(k => k.put(e.request, c))); return r; })));
});
