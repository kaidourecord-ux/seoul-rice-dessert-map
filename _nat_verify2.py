import json, subprocess, time

QUERIES = [
    ("경기", "베이키베이커리 성남 분당 미금일로74번길 20"),
    ("경기", "파티시에르우 성남 분당 동판교로52번길"),
    ("경기", "천연발효 비건 나정빵집 성남 백현동"),
    ("경기", "스위트홈 수원 금곡로197번길 18-37"),
    ("대구", "카페 달가운 대구 중구 달구벌대로405길 53"),
    ("대전", "데아로즈 대전 계룡로407번길 27"),
    ("대전", "마트리케이크 대전 원도안로224번안길 27"),
    ("전주", "제로위트 베이크샵 전주 만성남5길 8-5"),
    ("전주", "미과당 전주 화산천변로 19"),
    ("천안", "라운디 천안 쌍용동 월봉7길 36"),
    ("부산", "어반데이즈 부산 명지국제13로가길 18"),
    ("부산", "쌀앓이 부산 사상구 모라로37번길 28"),
    ("서귀포", "포이포이베이크 제주 서귀포 동홍북로 54"),
    ("전주", "코커피 전주 세내로 532"),
    ("광주", "포슬베이크 광주 첨단중앙로182번길 76"),
    ("경기", "앨리스케이커리 고양 일산동구 경의로 459-78"),
]

for region, q in QUERIES:
    places = []
    for attempt in range(3):
        r = subprocess.run(["maps", "places", q, "--country", "KR", "--limit", "2"],
                           capture_output=True, text=True, timeout=60)
        try:
            data = json.loads(r.stdout)
        except Exception:
            data = {}
        if data.get("ok"):
            places = data.get("data", {}).get("places", [])
            break
        time.sleep(3)
    if not places:
        print(f"!! {region} {q} -> FAILED")
    for p in places:
        hrs = p.get("hours") or []
        hrs_s = "; ".join(hrs)[:200] if hrs else ""
        print(f"[{region}] {p.get('name')} | {p.get('source')} | {p.get('address')} | "
              f"{p.get('latitude')},{p.get('longitude')} | {p.get('business_status')} | {hrs_s} | {p.get('maps_url')} | {p.get('website')}")
    print("-")
    time.sleep(1.5)
