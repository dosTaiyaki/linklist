// linklist のオフライン対応 Service Worker。
// ページとフィードJSONはネットワーク優先（失敗時はキャッシュ）、
// 静的アセットはキャッシュ優先で裏側で更新する。
const CACHE_NAME = "linklist-v1";
const CORE_ASSETS = [
  "./",
  "./index.html",
  "./legacy.html",
  "./css/style.css",
  "./js/script.js",
  "./assets/images/avatar_200.jpg",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(CORE_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  const isDocument =
    request.mode === "navigate" ||
    url.pathname.endsWith(".html") ||
    url.pathname.endsWith("/");
  const isData = url.pathname.includes("/data/");

  if (isDocument || isData) {
    // ネットワーク優先：新しい内容を取りに行き、失敗したらキャッシュを返す
    event.respondWith(
      fetch(request)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          return res;
        })
        .catch(() => caches.match(request, { ignoreSearch: true }))
    );
    return;
  }

  // 静的アセット：キャッシュを即返し、裏側で新しいものに更新する
  event.respondWith(
    caches.match(request, { ignoreSearch: true }).then((cached) => {
      const network = fetch(request)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          return res;
        })
        .catch(() => cached);
      return cached || network;
    })
  );
});
