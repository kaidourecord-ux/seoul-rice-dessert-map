import json, subprocess, sys, time

QUERIES = [
    ("경기", "베이키베이커리 성남 분당 미금일로"),
    ("경기", "파티시에르우 판교 백현동"),
    ("경기", "천연발효 비건 나정빵집 성남"),
    ("경기", "스위트홈 수원 권선구 금곡로197번길"),
    ("경기", "글래드베이크샵 일산 밤리단길"),
    ("경기", "앨리스케이커리 일산 경의로"),
    ("인천", "지구본 송도 비건 베이커리"),
    ("인천", "하나모 쌀 디저트 송도"),
    ("인천", "바루케이크 송도 커낼워크"),
    ("경기", "에이크 ake 고양 덕양구 향기로"),
    ("부산", "카페머뭄 부산 동래구 충렬대로428번길"),
    ("부산", "미쌤쌀식빵 부산 해운대 센텀중앙로"),
    ("부산", "옐로우썸머 달콤미케이크 부산진구 전포"),
    ("부산", "베이크유 부산 동래 온천천로441번길"),
    ("부산", "어반데이즈 부산 강서구 명지"),
    ("부산", "쌀앓이 부산 사상구 모라로"),
    ("대구", "감프커피 대구 북구 원대로"),
    ("대구", "카페 달가운 대구 중구 달구벌대로405길"),
    ("대구", "옹글스 대구 수성구 수성로 275"),
    ("대구", "벨케이크 대구 수성구 범어로20길"),
    ("대구", "삐약이제과점 대구"),
    ("대전", "이루미 대전 서구 둔산남로175번길"),
    ("대전", "컴포트리드 대전 대덕구 대덕대로1454번길"),
    ("대전", "데아로즈 대전 서구 계룡로407번길"),
    ("천안", "카페 라운디 천안 서북구 월봉7길"),
    ("대전", "마트리케이크 대전 서구 원도안로224번안길"),
    ("전주", "제로위트 베이크샵 전주 덕진구 만성남5길"),
    ("전주", "미과당 전주 완산구 화산천변로"),
    ("전주", "아헤브 전주 덕진구 동가재미1길"),
    ("전주", "코커피 전주 완산구 세내로 532"),
    ("광주", "포슬베이크 광주 광산구 첨단중앙로182번길"),
    ("광주", "코코로나인 광주 동명동"),
    ("춘천", "푼히 춘천 소양고개길"),
    ("춘천", "쉬러와 춘천본점"),
    ("강릉", "베로 강릉 토성로 146"),
    ("춘천", "사계곳간 춘천 석사동"),
    ("제주", "채색 제주 구남동2길"),
    ("제주", "키라라 제주 신설로6길"),
    ("서귀포", "포이포이베이크 서귀포 동홍북로"),
    ("서귀포", "몽중미감 제주 색달로64번길"),
]

out = []
for region, q in QUERIES:
    try:
        r = subprocess.run(["maps", "places", q, "--country", "KR", "--limit", "2"],
                           capture_output=True, text=True, timeout=60)
        data = json.loads(r.stdout)
        places = data.get("data", {}).get("places", [])
        if not data.get("ok"):
            print(f"!! {region} {q} -> {data.get('code')} {data.get('message')}")
    except Exception as e:
        places = []
        print(f"!! {region} {q} -> error {e}")
    out.append({"region": region, "query": q, "places": places})
    for p in places:
        hrs = p.get("hours") or []
        hrs_s = "; ".join(hrs)[:160] if hrs else ""
        print(f"[{region}] {p.get('name')} | {p.get('source')} | {p.get('address')} | "
              f"{p.get('latitude')},{p.get('longitude')} | {p.get('business_status')} | {hrs_s} | {p.get('maps_url')}")
    print("-")
    time.sleep(0.8)

with open("_nat_raw.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("saved", len(out))
