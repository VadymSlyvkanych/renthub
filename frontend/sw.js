// Service worker: caches the app shell so the app opens offline / installs as a PWA.
// API responses are never cached: bookings and availability must always be live.
const CACHE = "renthub-shell-v1";
const SHELL = [
  "/app/",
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
  const isShell = event.request.method === "GET" && url.origin === self.location.origin && url.pathname.startsWith("/app/");
  if (!isShell) return; // API and everything else: straight to the network

  // Network first (always fresh code), cache as offline fallback.
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        const copy = response.clone();
        caches.open(CACHE).then((cache) => cache.put(event.request, copy));
        return response;
      })
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match("/app/"))),
  );
});
