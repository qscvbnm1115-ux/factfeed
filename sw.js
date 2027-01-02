// App shell works offline; the news file is always fetched fresh, with the last copy as fallback.
const CACHE = "factfeed-v3";
const SHELL = ["./", "index.html", "manifest.json", "icon.svg", "icon-192.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  const key = url.pathname.includes("/data/") ? url.pathname : e.request;   // one saved copy per data file, whatever ?time is added
  // network first for everything, so new versions and new news show up right away
  e.respondWith(fetch(e.request, e.request.mode === "navigate" ? {cache: "no-cache"} : {}).then(r => {
    if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(key, copy)); }
    return r;
  }).catch(() => caches.match(key)));
});
