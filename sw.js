const version = "clarity-BUILD_ID";
const shell = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./icon-192.png",
  "./icon-512.png",
  "./app.js",
  "./app.css", "./art-A.webp",
];
self.addEventListener("install", (e) =>
  e.waitUntil(caches.open(version).then((c) => c.addAll(shell)).then(() => self.skipWaiting())),
);
self.addEventListener("activate", (e) =>
  e.waitUntil(
    Promise.all([
      self.clients.claim(),
      caches
        .keys()
        .then((keys) =>
          Promise.all(
            keys
              .filter((k) => k.startsWith("clarity-") && k !== version)
              .map((k) => caches.delete(k)),
          ),
        ),
    ]),
  ),
);
self.addEventListener("fetch", (e) => {
  if (
    e.request.method === "GET" &&
    shell.some(
      (p) =>
        new URL(p, self.registration.scope).href ===
        e.request.url.split("#")[0],
    )
  )
    e.respondWith(
      caches
        .open(version)
        .then(async (c) => { try { return await fetch(e.request, {cache: "no-store"}); } catch { return (await c.match(e.request)) || Response.error(); } }),
    );
});
self.addEventListener("push", (e) =>
  e.waitUntil(
    self.registration.showNotification("Clarity", {
      body: "Nowa aktualizacja w centrum powiadomień.",
      icon: "./icon-192.png",
      tag: "clarity-inbox",
    }),
  ),
);
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil(self.clients.openWindow("./"));
});
