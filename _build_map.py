import json, math

d = json.load(open('_sk2.json', encoding='utf-8'))

MINLAT, MAXLAT = 33.05, 38.72
MINLNG, MAXLNG = 125.55, 129.72
W, H = 600.0, 760.0
LAT0 = (MINLAT + MAXLAT) / 2
PADY = 46.0
KY = (H - 2 * PADY) / (MAXLAT - MINLAT)
KX = KY * math.cos(math.radians(LAT0))
MAPW = (MAXLNG - MINLNG) * KX
PADX = (W - MAPW) / 2


def px(lng):
    return PADX + (lng - MINLNG) * KX


def py(lat):
    return PADY + (MAXLAT - lat) * KY


def ring_area(ring):
    a = 0.0
    for i in range(len(ring) - 1):
        x1, y1 = ring[i]
        x2, y2 = ring[i + 1]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2


def simplify(ring, eps=0.004):
    # Douglas-Peucker in degrees
    def dp(pts):
        if len(pts) < 3:
            return pts
        x1, y1 = pts[0]
        x2, y2 = pts[-1]
        dmax, idx = 0.0, 0
        for i in range(1, len(pts) - 1):
            x0, y0 = pts[i]
            num = abs((y2 - y1) * x0 - (x2 - x1) * y0 + x2 * y1 - y2 * x1)
            den = math.hypot(y2 - y1, x2 - x1) or 1e-9
            dd = num / den
            if dd > dmax:
                dmax, idx = dd, i
        if dmax > eps:
            return dp(pts[:idx + 1])[:-1] + dp(pts[idx:])
        return [pts[0], pts[-1]]

    return dp(ring)


labels = {
    '서울특별시': ('서울', 0, 6),
    '인천광역시': ('인천', -2, -8),
    '경기도': ('경기', 10, 6),
    '강원도': ('강원', 12, 2),
    '충청북도': ('충북', 0, 0),
    '충청남도': ('충남', -10, 2),
    '대전광역시': ('대전', -1, -7),
    '세종특별자치시': ('세종', 6, 6),
    '경상북도': ('경북', 22, 2),
    '대구광역시': ('대구', -2, -7),
    '전라북도': ('전북', -6, 0),
    '광주광역시': ('광주', -8, -2),
    '전라남도': ('전남', -6, 12),
    '경상남도': ('경남', 6, 8),
    '부산광역시': ('부산', 0, 12),
    '울산광역시': ('울산', 0, 10),
    '제주특별자치도': ('제주', 0, 10),
}

paths = []
lab = []
for f in d['features']:
    name = f['properties']['name']
    g = f['geometry']
    polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    kept = []
    for poly in polys:
        outer = poly[0]
        a = ring_area(outer)
        cx = sum(p[0] for p in outer) / len(outer)
        cy = sum(p[1] for p in outer) / len(outer)
        inside = MINLNG - 0.3 <= cx <= MAXLNG + 0.3 and MINLAT - 0.15 <= cy <= MAXLAT + 0.15
        kept.append((a, inside, outer, cx, cy))
    kept.sort(key=lambda t: -t[0])
    # main polygon always; others only if big and inside
    main = kept[0]
    use = [main] + [k for k in kept[1:] if k[0] > 0.035 and k[1]]
    cmds = []
    for a, inside, outer, cx, cy in use:
        ring_pts = outer[:-1] if outer[0] == outer[-1] else outer
        r = simplify(ring_pts, 0.012)
        if len(r) < 4:
            continue
        pts = [(px(x), py(y)) for x, y in r]
        s = "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z"
        cmds.append(s)
    paths.append({"name": name, "d": " ".join(cmds)})
    if name in labels:
        t, dx, dy = labels[name]
        lab.append((t, px(main[3]) + dx, py(main[4]) + dy))

out = {"paths": paths, "labels": lab, "proj": {
    "minLat": MINLAT, "maxLat": MAXLAT, "minLng": MINLNG, "maxLng": MAXLNG,
    "padX": round(PADX, 2), "padY": PADY, "kx": round(KX, 2), "ky": round(KY, 2),
    "w": W, "h": H}}
json.dump(out, open('_map_sk2.json', 'w', encoding='utf-8'), ensure_ascii=False)
print("proj", out['proj'])
for p in paths:
    print(p['name'], len(p['d']))
print("labels", [(t, round(x), round(y)) for t, x, y in lab])
print("total path chars", sum(len(p['d']) for p in paths))
