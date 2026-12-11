# 앱 아이콘 교체 기록 — 2026-12-11

화연님이 승인한 `shots/icons/option-3-edited-v4.png`(쌀 번 + 지도 핀 + 벼 이삭, 크림 바탕, 1254×1254)로
PWA 아이콘 5종을 다시 만들어 교체·배포했습니다.

## 만든 파일

| 파일 | 크기 | 처리 |
|---|---|---|
| `icon-192.png` | 192×192 | 시안 전체 LANCZOS, 둥근 모서리 반경 18.75%(=96/512, 기존과 동일) |
| `icon-512.png` | 512×512 | 위와 같음 |
| `icon-512-maskable.png` | 512×512 | 배경 크림(#F9F1E9) 확장, 내용 높이 76%(389px, 위아래 여백 61px)로 안전 영역 확보, 붙인 그림 가장자리 18px 페더 |
| `apple-touch-icon.png` | 180×180 | 투명 없는 정사각(모서리는 iOS가 깎음) |
| `favicon.png` | 64×64 | 시안 전체, 둥근 모서리 |

재생성: `python3 tools/make_icons.py` (work/rice-map 에서 실행)
확인용 이미지: `shots/icons/preview-maskable-20261211.png`(마스킹 전·원·스퀘어), `shots/icons/preview-app-icons-20261211.png`(실제 크기 512·512 maskable·192·180·64)

## 캐시 갱신

- `manifest.json` icons `src` → `./icon-192.png?v=20261211` 등 3종
- `index.html` → `manifest.json?v=20261211`, `icon-192.png?v=20261211`, `favicon.png?v=20261211`(이전에는 `favicon.png`를 참조하지 않아 브라우저 기본 favicon 요청만 있었음), `apple-touch-icon.png?v=20261211`(`sizes` 속성 추가)
- `sw.js` → `CACHE = "rice-map-v20"`, SHELL 목록도 같은 `?v=` 주소로 교체

## 라이브 검증 (2026-12-11 14:3x KST)

- 아이콘 5종·`manifest.json`·`sw.js`·`index.html` 모두 `HTTP 200`, 내려받은 파일 md5가 로컬과 동일
- 라이브 접속 시 `<link>` 4개가 새 주소(`?v=20261211`)를 가리킴
- 서비스워커: 기존 `rice-map-v17` 캐시를 쓰던 브라우저가 한 번 새로고침 후 **`rice-map-v20` 활성화 + 이전 캐시 삭제**, 새 아이콘 5종이 precache에 들어감
- 화면 회귀 없음: 76곳 목록·지도·상세 카드 정상

## 남은 점

- 안드로이드 홈 화면에 이미 설치된 PWA 아이콘은 런처가 캐시하므로 즉시 바뀌지 않을 수 있습니다(재설치 또는 런처 새로고침 후 반영).
- iOS 홈 화면 아이콘도 한동안 이전 이미지가 남을 수 있습니다.
- `manifest.json` `theme_color`(#556b48 그린)와 `background_color`(#faf6ee)는 이번에 바꾸지 않았습니다. 아이콘 바탕이 크림(#F9F1E9)이라 시작 화면 색과 거의 같습니다.
