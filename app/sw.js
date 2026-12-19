/* Service worker: the app works offline except the YouTube songs. Voice audio is cached after first play. */
const VERSION = "pine-v3";
const SHELL = ["./", "index.html", "app.js", "manifest.webmanifest", "assets/hiss.mp3", "icons/icon-192.png", "icons/icon-512.png"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (url.origin !== location.origin || e.request.method !== "GET") return;   // YouTube is never cached
  const fresh = /\/(show\.json|manifest\.json|app\.js|index\.html|sw\.js)?$/.test(url.pathname) || url.pathname.endsWith("/");
  if (fresh) {   // network first, so edits show up at once
    e.respondWith(fetch(e.request, { cache: "no-cache" }).then((r) => { const c = r.clone(); caches.open(VERSION).then((x) => x.put(e.request, c)); return r; }).catch(() => caches.match(e.request)));
  } else if (url.pathname.includes("/audio/") || url.pathname.includes("/assets/") || url.pathname.includes("/icons/")) {
    e.respondWith(caches.match(e.request).then((hit) => hit || fetch(e.request).then((r) => {
      if (r.ok && r.status === 200) { const c = r.clone(); caches.open(VERSION).then((x) => x.put(e.request, c)); }
      return r;
    })));
  }
});
