// Lets the app open without a connection. Only the app itself is stored here,
// never incidents or anything else from the server.

const CACHE = "erds-responder";
const FILES = [
    "./", "app.js", "style.css", "manifest.webmanifest",
    "icons/logo.svg", "icons/siren.svg", "icons/location.svg",
    "icons/navigate.svg", "icons/phone.svg",
    "icons/icon-192.png", "icons/icon-512.png"
];

self.addEventListener("install", event => {
    event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(FILES)));
    self.skipWaiting();
});

self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));

self.addEventListener("fetch", event => {
    const url = new URL(event.request.url);

    if (event.request.method !== "GET" || !url.href.startsWith(self.registration.scope)) {
        return;
    }

    // The newest version when online, the stored one otherwise
    event.respondWith((async () => {
        const cache = await caches.open(CACHE);

        try {
            const response = await fetch(event.request);

            if (response.ok) {
                await cache.put(event.request, response.clone());
            }

            return response;
        } catch (error) {
            const stored = await cache.match(event.request, { ignoreSearch: true });

            if (stored) {
                return stored;
            }

            throw error;
        }
    })());
});
