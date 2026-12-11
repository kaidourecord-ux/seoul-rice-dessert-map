    /* =========================================================
       두 손가락 지도 이동·확대 (네이버·구글·기본 3모드 공통, 직접 처리)
       ---------------------------------------------------------
       · 한 손가락: 아무것도 막지 않아 브라우저 기본 세로 스크롤이 그대로 동작 (지도는 그대로)
       · 두 손가락: 브라우저 스크롤·전체 확대를 막고(preventDefault), 한 제스처에서
                   ① 중간점이 움직인 만큼 지도를 그 자리에서 이동(pan)
                   ② 두 손가락 사이 거리 변화만큼 확대·축소(pinch)를 함께 처리
       · 부드러움(v25): 확대·축소는 제스처 중에 지도 엔진에 시키지 않고 지도 컨테이너에
                       CSS transform(translate3d + scale)만 걸어 GPU로 그립니다(1px 단위 연속 배율).
                       네이버 지도의 정수 줌 단계에 갇히지 않아 60fps로 미끄러집니다.
                       이동은 지도 엔진의 중심 이동으로 처리해 지도가 화면 밖으로 비지 않습니다.
                       배율이 2배를 넘어서면 지도 엔진의 줌 단계를 한 번만 옮겨 다시 선명하게 합니다.
       · 손을 뗀 순간: transform을 걷어 내고 최종 중심·줌(네이버 정수, Leaflet 0.1)을 한 번만
                       반영한 뒤, 스냅되며 생기는 배율 차이를 170ms 동안 부드럽게 정착시킵니다.
       ========================================================= */
    /* 지도 중심이 머무는 국내 범위 (두 손가락 이동으로 나라 밖으로 나가지 않게) */
    const KR_BOX = { minLat: 33.0, maxLat: 38.9, minLng: 124.5, maxLng: 131.0 };
    function clampLat(v) { return Math.max(KR_BOX.minLat, Math.min(KR_BOX.maxLat, v)); }
    function clampLng(v) { return Math.max(KR_BOX.minLng, Math.min(KR_BOX.maxLng, v)); }
    /* 화면 배율이 이 범위를 벗어나면 지도 엔진의 줌 단계를 한 번 옮깁니다 (s = 화면 배율) */
    const STEP_LO = 0.9;
    const STEP_HI = 1.85;
    const twoFinger = {
      active: false,
      owner: null,        // "naver" | "leaflet"
      el: null,           // transform을 거는 지도 컨테이너
      box: null,          // 제스처 시작 시점의 컨테이너 크기·위치 (변형 전)
      startZoom: 0,       // 시작 시점의 지도 줌 (시야 줌의 기준)
      engZoom: 0,         // 지금 지도 엔진이 그려 둔 줌 (제스처 중 단계적으로 바뀜)
      visZoom: 0,         // 손가락이 가리키는 시야 줌 (연속값)
      minZoom: 6,
      maxZoom: 19,
      startDist: 1,
      startMidX: 0,
      startMidY: 0,       // 시작 중간점 (컨테이너 기준)
      midX: 0,
      midY: 0,            // 마지막 중간점 (컨테이너 기준)
      scale: 1,           // 지금 화면에 걸린 CSS 배율
      anchor: null,       // 시작 중간점 아래에 있던 지도 좌표
      scrollY: 0,
      raf: 0,             // 예약된 requestAnimationFrame id (0 = 없음)
      pending: null       // 다음 프레임에 반영할 마지막 손가락 위치·거리
    };
    /* 손을 뗀 뒤 스냅 배율을 되돌리는 짧은 정착 애니메이션 */
    const settle = { el: null, timer: 0 };

    /* 지금 화면에 떠 있는 지도 엔진 */
    function activeEngine() {
      if (mapMode === "naver" && naverMap) return "naver";
      if (map) return "leaflet";
      return null;
    }

    function engineEl(engine) {
      return document.getElementById(engine === "naver" ? "naverMap" : "map");
    }

    function mapBox(engine) {
      const el = engineEl(engine);
      if (!el) return null;
      const r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return null;
      return {
        left: r.left, top: r.top, w: r.width, h: r.height,
        cx: r.left + r.width / 2, cy: r.top + r.height / 2
      };
    }

    /* 화면에 닿은 두 손가락의 중간점과 사이 거리 */
    function fingerInfo(e) {
      const t = e.touches;
      if (!t || t.length < 2) return null;
      const a = t[0], b = t[1];
      return {
        x: (a.clientX + b.clientX) / 2,
        y: (a.clientY + b.clientY) / 2,
        dist: Math.max(1, Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY))
      };
    }

    /* 지도 컨테이너에 걸어 둔 transform·정착 애니메이션을 걷어 냅니다 */
    function clearGestureTransform(el) {
      const target = el || settle.el;
      clearTimeout(settle.timer);
      settle.timer = 0;
      settle.el = null;
      if (!target) return;
      target.style.transition = "none";
      target.style.transform = "";
      target.style.transformOrigin = "";
      target.style.willChange = "";
    }

    /* 컨테이너 좌표(ox, oy)에 있는 지도 좌표 (지금 엔진 화면 기준) */
    function latLngAtOffset(engine, box, ox, oy) {
      try {
        if (engine === "naver" && naverMap) {
          const proj = naverMap.getProjection();
          const cOff = proj.fromCoordToOffset(naverMap.getCenter());
          return proj.fromOffsetToCoord(
            new naver.maps.Point(cOff.x + (ox - box.w / 2), cOff.y + (oy - box.h / 2)));
        }
        if (map) return map.containerPointToLatLng([ox, oy]);
      } catch (err) {}
      return null;
    }

    /* 지도 중심 표시(검증·상태 저장용) */
    function markView(engine) {
      const el = engineEl(engine);
      let lat = null, lng = null, z = null;
      try {
        if (engine === "naver" && naverMap) {
          const c = naverMap.getCenter();
          lat = c.lat(); lng = c.lng(); z = naverMap.getZoom();
        } else if (map) {
          const c = map.getCenter();
          lat = c.lat; lng = c.lng; z = map.getZoom();
        }
      } catch (err) { return; }
      if (lat == null) return;
      mapView.lat = clampLat(lat);
      mapView.lng = clampLng(lng);
      if (engine !== "naver") mapView.zoom = z;
      if (el) {
        el.dataset.center = mapView.lat.toFixed(5) + "," + mapView.lng.toFixed(5);
        el.dataset.zoom = String(z);
      }
    }

    /* 중간점(clientX, clientY) 아래에 anchor가 오도록 중심을 옮기고, 줌을 맞춥니다.
       반환값: 지도 엔진이 실제로 받아들인 줌 */
    function gestureApply(engine, box, anchor, clientX, clientY, zoom) {
      if (!anchor) return null;
      try {
        if (engine === "naver" && naverMap) {
          /* 네이버 지도는 정수 줌만 받으므로 가장 가까운 정수로 한 번만 적용 */
          const targetZoom = Math.max(6, Math.min(19, Math.round(zoom)));
          if (naverMap.getZoom() !== targetZoom) naverMap.setZoom(targetZoom);
          const proj = naverMap.getProjection();
          const aOff = proj.fromCoordToOffset(anchor);
          const target = new naver.maps.Point(aOff.x - (clientX - box.cx), aOff.y - (clientY - box.cy));
          const ll = proj.fromOffsetToCoord(target);
          naverMap.setCenter(new naver.maps.LatLng(clampLat(ll.lat()), clampLng(ll.lng())));
          markView(engine);
          return targetZoom;
        }
        if (map) {
          /* Leaflet은 zoomSnap 0.1 단계까지 소수 줌을 받습니다 */
          const z = Math.round(Math.max(5, Math.min(19, zoom)) * 10) / 10;
          const size = map.getSize();
          const p = map.project(anchor, z);
          const center = map.unproject(
            p.add([size.x / 2 - (clientX - box.left), size.y / 2 - (clientY - box.top)]), z);
          map.setView([clampLat(center.lat), clampLng(center.lng)], z, { animate: false, reset: false });
          markView(engine);
          return z;
        }
      } catch (err) {}
      return null;
    }

    function startTwoFinger(e) {
      const engine = activeEngine();
      if (!engine) return false;
      const el = engineEl(engine);
      const f = fingerInfo(e);
      if (!el || !f) return false;
      /* 앞선 제스처의 정착 애니메이션이 남아 있으면 먼저 걷어 내고 크기를 잽니다 */
      clearGestureTransform(el);
      const box = mapBox(engine);
      if (!box) return false;
      const baseZoom = engine === "naver" ? naverMap.getZoom() : map.getZoom();
      twoFinger.active = true;
      twoFinger.owner = engine;
      twoFinger.el = el;
      twoFinger.box = box;
      twoFinger.startZoom = baseZoom == null ? 7 : baseZoom;
      twoFinger.engZoom = twoFinger.startZoom;
      twoFinger.visZoom = twoFinger.startZoom;
      twoFinger.minZoom = engine === "naver" ? 6 : 5;
      twoFinger.maxZoom = 19;
      twoFinger.startDist = Math.max(1, f.dist);
      twoFinger.startMidX = f.x - box.left;
      twoFinger.startMidY = f.y - box.top;
      twoFinger.midX = twoFinger.startMidX;
      twoFinger.midY = twoFinger.startMidY;
      twoFinger.scale = 1;
      twoFinger.scrollY = window.scrollY || 0;
      twoFinger.raf = 0;
      twoFinger.pending = null;
      twoFinger.anchor = latLngAtOffset(engine, box, twoFinger.startMidX, twoFinger.startMidY);
      /* 확대·축소를 GPU 레이어에서 그리도록 준비 (컨테이너 왼쪽 위를 기준으로 계산) */
      el.style.transition = "none";
      el.style.transformOrigin = "0 0";
      el.style.willChange = "transform";
      return true;
    }

    /* 한 프레임 반영: 확대·축소는 CSS transform(컨테이너 중심 기준), 이동은 지도 엔진 중심 이동 */
    function applyTwoFingerFrame(f) {
      const box = twoFinger.box, el = twoFinger.el;
      if (!box || !el) return;
      const mx = f.x - box.left;
      const my = f.y - box.top;
      twoFinger.midX = mx;
      twoFinger.midY = my;

      /* 손가락이 가리키는 시야 줌 — 단계 반올림 없이 연속값 (한계 안으로) */
      const rawZoom = twoFinger.startZoom + Math.log2(f.dist / twoFinger.startDist);
      const visZoom = Math.max(twoFinger.minZoom, Math.min(twoFinger.maxZoom, rawZoom));
      twoFinger.visZoom = visZoom;

      /* 화면 배율이 너무 커지거나 작아지면 엔진의 줌 단계를 한 번만 옮겨 선명하게 되돌립니다 */
      let s = Math.pow(2, visZoom - twoFinger.engZoom);
      if (s > STEP_HI || s < STEP_LO) {
        const z = Math.max(twoFinger.minZoom,
          Math.min(twoFinger.maxZoom, twoFinger.engZoom + (s > STEP_HI ? 1 : -1)));
        if (z !== twoFinger.engZoom) {
          twoFinger.engZoom = z;
          s = Math.pow(2, visZoom - twoFinger.engZoom);
        }
      }
      twoFinger.scale = s;

      /* 배율 s는 컨테이너 중심을 기준으로 걸리므로, 그 배율을 되돌린 자리에 anchor를 두면
         화면에서는 손가락 중간점 아래에 정확히 남습니다 */
      const ax = box.w / 2 + (mx - box.w / 2) / s;
      const ay = box.h / 2 + (my - box.h / 2) / s;
      gestureApply(twoFinger.owner, box, twoFinger.anchor, ax + box.left, ay + box.top, twoFinger.engZoom);

      /* 지도 컨테이너를 GPU로 확대·축소 */
      const cx = (box.w / 2).toFixed(1), cy = (box.h / 2).toFixed(1);
      el.style.transform = "translate3d(" + cx + "px," + cy + "px,0) scale(" + s.toFixed(4) +
        ") translate3d(-" + cx + "px,-" + cy + "px,0)";
    }

    /* 제스처를 마치고, 마지막 화면 상태를 지도 엔진에 딱 한 번 반영합니다 */
    function finishTwoFinger() {
      if (!twoFinger.active) return;
      const st = twoFinger;
      st.active = false;
      st.pending = null;
      if (st.raf) { cancelAnimationFrame(st.raf); st.raf = 0; }
      const engine = st.owner, box = st.box, el = st.el;
      st.owner = null;
      if (!engine || !box || !el) return;

      /* 걸어 둔 배율을 걷어 냅니다 (같은 프레임 안에서 다시 걸기 때문에 깜빡이지 않습니다) */
      const s = st.scale || 1;
      el.style.transition = "none";
      el.style.transform = "";

      const visZoom = Math.max(st.minZoom, Math.min(st.maxZoom, st.visZoom || st.startZoom));
      const applied = gestureApply(engine, box, st.anchor, st.midX + box.left, st.midY + box.top, visZoom);
      st.box = null;
      st.el = null;
      st.anchor = null;
      if (applied == null) { clearGestureTransform(el); return; }

      /* 엔진이 받아들인 줌과 화면 배율의 차이만큼을 170ms 동안 부드럽게 정착시킵니다 */
      const r = Math.pow(2, visZoom - applied);
      if (Math.abs(r - 1) > 0.004) {
        const cx = (box.w / 2).toFixed(1), cy = (box.h / 2).toFixed(1);
        el.style.transition = "none";
        el.style.willChange = "transform";
        el.style.transform = "translate3d(" + cx + "px," + cy + "px,0) scale(" + r.toFixed(4) +
          ") translate3d(-" + cx + "px,-" + cy + "px,0)";
        void el.offsetWidth;   /* 방금 건 배율을 먼저 확정한 뒤 */
        el.style.transition = "transform 170ms cubic-bezier(0.22, 0.61, 0.36, 1)";
        el.style.transform = "translate3d(" + cx + "px," + cy + "px,0) scale(1) translate3d(-" + cx + "px,-" + cy + "px,0)";
        settle.el = el;
        clearTimeout(settle.timer);
        settle.timer = setTimeout(() => {
          if (settle.el === el) clearGestureTransform(el);
        }, 220);
      } else {
        clearGestureTransform(el);
      }
    }

    function bindTwoFingerGestures() {
      const vp = document.getElementById("mapViewport");
      if (!vp || vp.dataset.twoFingerBound === "1") return;
      vp.dataset.twoFingerBound = "1";

      /* 두 번째 손가락이 닿는 즉시 브라우저 스크롤을 막습니다 (한 손가락은 그대로 통과) */
      vp.addEventListener("touchstart", e => {
        if (!e.touches || e.touches.length < 2) return;
        e.preventDefault();
        if (!twoFinger.active) startTwoFinger(e);
      }, { passive: false, capture: true });

      vp.addEventListener("touchmove", e => {
        if (!e.touches || e.touches.length < 2) {
          /* 손가락이 하나만 남으면 제스처를 마무리 → 다음 한 손가락은 페이지 스크롤 */
          if (twoFinger.active) finishTwoFinger();
          return;
        }
        e.preventDefault();
        if (!twoFinger.active && !startTwoFinger(e)) return;
        const f = fingerInfo(e);
        if (!f) return;
        /* 손가락 이벤트는 초당 수십 번 오므로 마지막 값만 저장해 두고, 프레임당 한 번만 반영 */
        twoFinger.pending = { x: f.x, y: f.y, dist: f.dist };
        if (!twoFinger.raf) {
          twoFinger.raf = requestAnimationFrame(() => {
            twoFinger.raf = 0;
            const p = twoFinger.pending;
            if (!p || !twoFinger.active) return;
            applyTwoFingerFrame(p);
            /* 두 손가락으로 조작하는 동안 페이지가 같이 스크롤되지 않게 위치 고정 */
            if (Math.abs((window.scrollY || 0) - twoFinger.scrollY) > 1) {
              window.scrollTo(0, twoFinger.scrollY);
            }
          });
        }
      }, { passive: false, capture: true });

      const release = e => {
        if (!e.touches || e.touches.length < 2) finishTwoFinger();
      };
      vp.addEventListener("touchend", release, { passive: true, capture: true });
      vp.addEventListener("touchcancel", release, { passive: true, capture: true });
    }
