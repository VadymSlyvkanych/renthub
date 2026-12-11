// Service worker: caches the app shell so the app opens offline / installs as a PWA.
// Its scope is the whole site ("/"), but it handles ONLY the app page and its files:
// /api/, /admin/, /static/, Swagger etc. always go straight to the server, uncached.
const CACHE = "renthub-shell-v5";
const SHELL = [
  "/",
  "/app/css/styles.css",
  "/app/js/app.js",
  "/app/js/api.js",
  "/app/manifest.webmanifest",
  "/app/icons/icon.svg",
  "/app/icons/icon-192.png",
  "/app/icons/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key)))),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  const isShell =
    event.request.method === "GET" &&
    url.origin === self.location.origin &&
    (url.pathname === "/" || url.pathname.startsWith("/app/"));
  if (!isShell) return; // API and everything else: straight to the network

  // Network first (always fresh code), cache as offline fallback.
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        // Only good answers replace the offline copy (not a 502 during a redeploy).
        if (response.ok) {
          const copy = response.clone();
          caches.open(CACHE).then((cache) => cache.put(event.request, copy));
        }
        return response;
      })
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match("/"))),
  );
});
