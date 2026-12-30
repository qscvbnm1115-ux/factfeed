// App shell works offline; the news file is always fetched fresh, with the last copy as fallback.
const CACHE = "factfeed-v2";
const SHELL = ["./", "index.html", "manifest.json", "icon.svg", "icon-192.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  // network first for everything, so new versions and new news show up right away
  e.respondWith(fetch(e.request).then(r => {
    if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(url.pathname.endsWith("feed.json") ? "data/feed.json" : e.request, copy)); }
    return r;
  }).catch(() => caches.match(url.pathname.endsWith("feed.json") ? "data/feed.json" : e.request)));
});
