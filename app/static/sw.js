/* فَطِن service worker: caches the whole app so it works fully offline. */
const CACHE = "fatin-v7";
const ASSETS = [
  "./", "index.html", "style.css", "manifest.webmanifest",
  "js/rules.js", "js/classifier.js", "js/scorer.js", "js/app.js", "js/theme.js",
  "fonts/fonts.css", "fonts/plex-arabic-400-arabic.woff2", "fonts/plex-arabic-400-latin.woff2", "fonts/plex-arabic-500-arabic.woff2",
  "fonts/plex-arabic-500-latin.woff2", "fonts/plex-arabic-600-arabic.woff2", "fonts/plex-arabic-600-latin.woff2", "fonts/plex-arabic-700-arabic.woff2", "fonts/plex-arabic-700-latin.woff2",
  "rules/fatin_rules.json", "model/fatin_model.json", "demo/demo_messages.json",
  "icons/icon.svg", "icons/icon-192.png", "icons/icon-512.png",
];
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
// Cache-first: the app never needs the network after the first visit.
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  e.respondWith(
    caches.match(e.request, { ignoreSearch: true }).then((hit) => hit || fetch(e.request).then((res) => {
      const copy = res.clone();
      caches.open(CACHE).then((c) => c.put(e.request, copy));
      return res;
    }))
  );
});
