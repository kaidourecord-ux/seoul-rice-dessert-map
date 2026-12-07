/* 전국 글루텐프리 쌀디저트 지도 — Service Worker
   - index.html 등 앱 화면: 네트워크 우선(최신 반영) → 실패 시 캐시
   - places.json: 항상 네트워크에서 새로 받아오고, 성공할 때마다 캐시에 저장
     (앱을 열 때마다 최신 가게 목록이 자동 반영됩니다)
   - 그 밖의 정적 파일: 캐시 우선
   - 옵션을 바꿨을 때는 CACHE 이름의 버전을 올려 주세요. */
const CACHE = "rice-map-v7";
const SHELL = [
  "./",
  "./index.html",
  "./manifest.json",
  "./icon-192.png",
  "./icon-512.png",
  "./icon-512-maskable.png",
  "./apple-touch-icon.png",
  "./vendor/leaflet/leaflet.css",
  "./vendor/leaflet/leaflet.js",
  "./vendor/leaflet/markercluster/leaflet.markercluster.js",
  "./vendor/leaflet/markercluster/MarkerCluster.css",
  "./vendor/naver/MarkerClustering.js"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE)
      .then(cache => cache.addAll(SHELL.map(u => new Request(u, { cache: "reload" }))))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // Apps Script 등 외부 요청은 그대로 둡니다.

  // 앱 화면(HTML): 네트워크 우선
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then(res => {
          const copy = res.clone();
          caches.open(CACHE).then(c => c.put("./index.html", copy)).catch(() => {});
          return res;
        })
        .catch(() => caches.match("./index.html").then(r => r || caches.match("./")))
    );
    return;
  }

  // 가게 목록: network-first (열 때마다 최신)
  if (url.pathname.endsWith("/places.json")) {
    event.respondWith(
      fetch(req)
        .then(res => {
          const copy = res.clone();
          caches.open(CACHE).then(c => c.put(req, copy)).catch(() => {});
          return res;
        })
        .catch(() => caches.match(req))
    );
    return;
  }

  // 정적 파일: 캐시 우선, 없으면 받아서 저장
  event.respondWith(
    caches.match(req).then(hit => {
      if (hit) return hit;
      return fetch(req).then(res => {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(req, copy)).catch(() => {});
        return res;
      });
    })
  );
});
