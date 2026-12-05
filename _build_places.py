import json, collections

src = json.load(open('places.json', encoding='utf-8'))
seoul = src['places']
for p in seoul:
    p['area'] = '서울'

new = [
  {
    "id": "cafebokku", "name": "카페보꾸 서현점", "area": "경기·인천",
    "district": "성남 분당 서현", "region": "", "type": "케이크",
    "lat": 37.38569, "lng": 127.12829,
    "address": "경기 성남시 분당구 서현로237번길 5 1층",
    "hours": "화~일 11:00 - 20:00 (월 휴무)",
    "gfNote": "디저트와 키쉬를 쌀가루로 직접 만드는 쌀 디저트 카페 (일부 품목은 매장 확인)",
    "menu": "무화과 바스크치즈케이크, 두바이 휘낭시에, 쌀 마들렌·에그타르트, 키쉬",
    "naver": "", "kakao": "http://place.map.kakao.com/851653957",
    "google": "https://maps.google.com/?cid=7282839062689416701"
  },
  {
    "id": "patissierewoo", "name": "파티시에르우", "area": "경기·인천",
    "district": "성남 판교 백현", "region": "", "type": "케이크",
    "lat": 37.38648, "lng": 127.11377,
    "address": "경기 성남시 분당구 동판교로52번길 24 1층",
    "hours": "월·화 12:00 - 17:00 / 목~일 11:00 - 19:00 (수 휴무)",
    "gfNote": "케이크 시트를 100% 국내산 쌀가루로 만드는 글루텐프리 케이크",
    "menu": "쌀 쁘띠케이크(바스크치즈·말차·딸기), 쌀 휘낭시에, 레몬 마들렌",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=13032118709113132762"
  },
  {
    "id": "gladbakeshop", "name": "글래드베이크샵", "area": "경기·인천",
    "district": "고양 일산 밤리단길", "region": "", "type": "케이크",
    "lat": 37.67289, "lng": 126.77455,
    "address": "경기 고양시 일산동구 일산로463번길 34 1층",
    "hours": "12:00 - 20:00 (화 휴무)",
    "gfNote": "제철 과일과 쌀가루로 만드는 글루텐프리 쌀케이크 (동물성 생크림 100%)",
    "menu": "제철과일 쌀케이크, 단호박·밤 바스크치즈, 마틸다 초코 쌀케이크",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=1874084494045932899"
  },
  {
    "id": "ake", "name": "에이크 (ake)", "area": "경기·인천",
    "district": "고양 덕양", "region": "", "type": "케이크",
    "lat": 37.59494, "lng": 126.89218,
    "address": "경기 고양시 덕양구 향기로 56 스카이타워 1층 103호",
    "hours": "10:00 - 19:00 (화 휴무 · 픽업 시간은 예약 시 확인)",
    "gfNote": "국산 100% 쌀가루로 만드는 주문제작 쌀케이크·쌀디저트 전문",
    "menu": "주문제작 글루텐프리 쌀케이크, 쌀 디저트",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=2123803837098113296"
  },
  {
    "id": "jigubon", "name": "지구본 비건베이커리 송도", "area": "경기·인천",
    "district": "인천 송도", "region": "", "type": "쌀빵",
    "lat": 37.38134, "lng": 126.66408,
    "address": "인천 연수구 송도과학로 56 BT센터 1층 105호",
    "hours": "월~목 08:30 - 19:00 / 금~일 10:30 - 21:00",
    "gfNote": "비건·글루텐프리 베이커리 (쌀 마들렌·두부 쌀베이글 등)",
    "menu": "비건 쌀 마들렌, 두부로 만든 쌀베이글, 비건 까눌레, 마론 쌀케이크",
    "naver": "", "kakao": "http://place.map.kakao.com/955789312",
    "google": "https://maps.google.com/?cid=12921819410804314892"
  },
  {
    "id": "cafemeomum", "name": "카페머뭄", "area": "부산·경남",
    "district": "부산 동래 온천천", "region": "", "type": "구움과자",
    "lat": 35.19346, "lng": 129.10356,
    "address": "부산 동래구 충렬대로428번길 74 1층",
    "hours": "화~토 10:30 - 16:00 (일·월 휴무 · 빵 소진 시 조기 마감)",
    "gfNote": "디저트를 100% 쌀가루·아몬드가루로 만드는 쌀 디저트 카페",
    "menu": "쌀 소금빵, 쌀 휘낭시에, 쌀 에그타르트, 쌀 마들렌",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=5606603400924302291"
  },
  {
    "id": "missemrice", "name": "미쌤쌀빵", "area": "부산·경남",
    "district": "부산 해운대 센텀", "region": "", "type": "쌀빵",
    "lat": 35.17676, "lng": 129.12359,
    "address": "부산 해운대구 센텀중앙로 145 1상가 106호",
    "hours": "매일 10:00 - 20:00",
    "gfNote": "비건·글루텐프리 쌀식빵·쌀베이커리 전문 (SBS 생활의 달인 소개)",
    "menu": "비건 글루텐프리 쌀식빵, 쌀소금빵, 쌀카스테라, 쌀쿠키",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=7449080800752083985"
  },
  {
    "id": "yellowsummer", "name": "옐로우썸머 (달콤미케이크)", "area": "부산·경남",
    "district": "부산 전포", "region": "", "type": "케이크",
    "lat": 35.15585, "lng": 129.06605,
    "address": "부산 부산진구 전포대로216번길 7 1층",
    "hours": "매일 11:00 - 19:00 (케이크 픽업 전문)",
    "gfNote": "100% 우리쌀로 만드는 글루텐프리 케이크 주문제작",
    "menu": "쌀 홀케이크, 쌀 도시락·한입 케이크, 레터링 쌀케이크",
    "naver": "", "kakao": "http://place.map.kakao.com/589368758",
    "google": "https://maps.google.com/?cid=2320950296814083767"
  },
  {
    "id": "bakeu", "name": "베이크유", "area": "부산·경남",
    "district": "부산 동래 온천천", "region": "", "type": "케이크",
    "lat": 35.19240, "lng": 129.10169,
    "address": "부산 동래구 온천천로441번길 16-1 1층",
    "hours": "토·일 11:30 - 19:00 (평일 휴무 · 방문 전 확인)",
    "gfNote": "조각 케이크 전부를 글루텐프리 쌀케이크로 내는 케이크 전문점",
    "menu": "글루텐프리 조각 케이크 6종, 쌀케이크 홀 주문, 휘낭시에·마들렌",
    "naver": "", "kakao": "http://place.map.kakao.com/713707195",
    "google": "https://maps.google.com/?cid=2776950139772533544"
  },
  {
    "id": "ssongtti", "name": "쏭띠앤브레드", "area": "부산·경남",
    "district": "창원 의창", "region": "", "type": "쌀빵",
    "lat": 35.26127, "lng": 128.63907,
    "address": "경남 창원시 의창구 하남천서길21번길 8-2 상가 1층",
    "hours": "화~토 11:00 - 19:00 (일·월 휴무 · 빵 소진 시 마감)",
    "gfNote": "밀가루 대신 쌀가루로 굽는 비건·쌀빵 베이커리",
    "menu": "쌀모닝빵, 쌀바게트, 두부 브라우니, 비건 생크림 케이크",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=2647521693419858631"
  },
  {
    "id": "gampcoffee", "name": "감프커피 본점", "area": "대구·경북",
    "district": "대구 북구 북구청역", "region": "", "type": "케이크",
    "lat": 35.88592, "lng": 128.58188,
    "address": "대구 북구 원대로 93 (1~2층)",
    "hours": "월~금 09:00 - 22:00 / 토 12:00 - 22:00 (방문 전 확인)",
    "gfNote": "쌀가루로 만드는 쌀케이크·쌀쿠키·찹쌀 브라우니 카페",
    "menu": "쌀케이크, 쌀쿠키, 찹쌀 브라우니, 쌀 마들렌",
    "naver": "", "kakao": "http://place.map.kakao.com/152657538",
    "google": "https://maps.google.com/?cid=17953259068990959403"
  },
  {
    "id": "belcake", "name": "벨케이크", "area": "대구·경북",
    "district": "대구 수성 범어", "region": "", "type": "케이크",
    "lat": 35.85787, "lng": 128.63968,
    "address": "대구 수성구 범어로20길 68 1층",
    "hours": "11:00 - 19:00 (일 휴무 · 예약 위주로 시간 변동)",
    "gfNote": "밀가루 대신 쌀로 만드는 쌀케이크 전문점",
    "menu": "쌀 케이크 1~3호 주문, 레몬커스터드 쌀시트, 미니 케이크",
    "naver": "", "kakao": "http://place.map.kakao.com/1028081954",
    "google": "https://maps.google.com/?cid=5507903072381656284"
  },
  {
    "id": "ppiyak", "name": "삐약이제과점", "area": "대구·경북",
    "district": "대구 달서", "region": "", "type": "구움과자",
    "lat": 35.81567, "lng": 128.52578,
    "address": "대구 달서구 진천로16길 26 근린생활시설 118호",
    "hours": "화~금 10:00 - 16:30 (토·일·월 휴무)",
    "gfNote": "글루텐프리 디저트만 만드는 제과점 (인스타 라인업 확인)",
    "menu": "쌀 구움과자, 글루텐프리 케이크",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=16558976568645100201"
  },
  {
    "id": "dalgaun", "name": "카페 달가운", "area": "대구·경북",
    "district": "대구 중구 동산", "region": "", "type": "케이크",
    "lat": 35.86711, "lng": 128.58330,
    "address": "대구 중구 달구벌대로405길 53 1층",
    "hours": "매일 09:30 - 19:00",
    "gfNote": "글루텐프리 쌀케이크와 비건 디저트를 내는 카페",
    "menu": "쌀케이크, 수제 디저트",
    "naver": "", "kakao": "http://place.map.kakao.com/858533053",
    "google": "https://maps.google.com/?cid=7682070602663388043"
  },
  {
    "id": "irumi", "name": "이루미", "area": "대전·충청",
    "district": "대전 서구 둔산", "region": "", "type": "구움과자",
    "lat": 36.35049, "lng": 127.39692,
    "address": "대전 서구 둔산남로175번길 23 1층",
    "hours": "월~토 11:00 - 19:00 (일 휴무)",
    "gfNote": "국내산 쌀로 만드는 쌀베이커리 (대부분 메뉴 글루텐프리)",
    "menu": "쌀 에그타르트, 쑥·모카 케이크, 쌀 휘낭시에, 크럼블 푸딩",
    "naver": "", "kakao": "http://place.map.kakao.com/1667652634",
    "google": "https://maps.google.com/?cid=14251747894449706327"
  },
  {
    "id": "comfortlead", "name": "컴포트리드", "area": "대전·충청",
    "district": "대전 대덕 목상", "region": "", "type": "구움과자",
    "lat": 36.44753, "lng": 127.41129,
    "address": "대전 대덕구 대덕대로1454번길 19-18 1층",
    "hours": "월~토 11:00 - 21:00 (일 휴무)",
    "gfNote": "100% 국내산 쌀가루·아몬드가루로 매일 굽는 글루텐프리 쌀 디저트 전문점",
    "menu": "빅토리아 쌀케이크, 쌀 마들렌·휘낭시에·까눌레, 바나나 카라멜 쌀타르트",
    "naver": "", "kakao": "http://place.map.kakao.com/1505129934",
    "google": "https://maps.google.com/?cid=16847274321537863801"
  },
  {
    "id": "dearroz", "name": "데아로즈", "area": "대전·충청",
    "district": "대전 서구 갈마", "region": "", "type": "케이크",
    "lat": 36.35174, "lng": 127.37231,
    "address": "대전 서구 계룡로407번길 27",
    "hours": "화~일 11:00 - 21:00 (월 휴무)",
    "gfNote": "'쌀'이라는 이름의 글루텐프리 디저트 전문 카페",
    "menu": "떠먹는 치즈케이크, 쌀 휘낭시에, 쌀 케이크",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=12507060299616912649"
  },
  {
    "id": "roundi", "name": "카페 라운디", "area": "대전·충청",
    "district": "천안 쌍용", "region": "", "type": "케이크",
    "lat": 36.79010, "lng": 127.11593,
    "address": "충남 천안시 서북구 월봉7길 36 1층",
    "hours": "화~일 12:00 - 22:00 (월 휴무)",
    "gfNote": "글루텐프리·노버터 쌀케이크와 쌀쿠키를 내는 카페",
    "menu": "순백·흑임자 쌀케이크, 밤치즈케이크, 쌀쿠키, 라운디 쌀라떼",
    "naver": "", "kakao": "http://place.map.kakao.com/1064646969",
    "google": "https://maps.google.com/?cid=5052777846579312103"
  },
  {
    "id": "zerowheat", "name": "제로위트 베이크샵 전주혁신도시점", "area": "광주·전라",
    "district": "전주 혁신도시", "region": "", "type": "케이크",
    "lat": 35.84066, "lng": 127.07286,
    "address": "전북 전주시 덕진구 만성남5길 8-5",
    "hours": "12:00 - 19:00 (휴무일은 인스타 확인)",
    "gfNote": "쌀가루로 만드는 글루텐프리 케이크·쿠키·모찌",
    "menu": "딸기 생크림 쌀케이크, 흑임자 바스크치즈, 쌀스콘, 생초코 모찌",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=10926701222589634971"
  },
  {
    "id": "migwadang", "name": "미과당", "area": "광주·전라",
    "district": "전주 완산", "region": "", "type": "케이크",
    "lat": 35.82075, "lng": 127.11597,
    "address": "전북 전주시 완산구 화산천변로 19",
    "hours": "화~토 12:00 - 20:30 / 일 12:00 - 17:30 (월 휴무)",
    "gfNote": "국내산 쌀로 만드는 쌀케이크 전문점 (케이크 전 제품 글루텐프리)",
    "menu": "순우유·흑임자인절미 쌀케이크, 바스크치즈, 쌀 휘낭시에",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=7718474209057175035"
  },
  {
    "id": "ahev", "name": "아헤브", "area": "광주·전라",
    "district": "전주 인후", "region": "", "type": "케이크",
    "lat": 35.83258, "lng": 127.16392,
    "address": "전북 전주시 덕진구 동가재미1길 24",
    "hours": "매일 12:00 - 18:00 (방문 전 확인)",
    "gfNote": "쌀케이크 시트에 발효버터·동물성 생크림을 쓰는 글루텐프리 쌀케이크",
    "menu": "딸기·생과일 쌀케이크, 홀케이크 주문(3일 전 예약)",
    "naver": "", "kakao": "http://place.map.kakao.com/1437509804",
    "google": "https://maps.google.com/?cid=8710542941609920965"
  },
  {
    "id": "cocoronine", "name": "코코로나인", "area": "광주·전라",
    "district": "광주 동명동", "region": "", "type": "케이크",
    "lat": 35.14773, "lng": 126.92562,
    "address": "광주 동구 장동로 36",
    "hours": "화~일 11:00 - 22:00 (월 휴무)",
    "gfNote": "노밀가루·글루텐프리 쌀가루 케이크 전문",
    "menu": "황치즈 쌀 시루케이크, 치즈케이크 테린느, 쌀 롤케이크",
    "naver": "", "kakao": "http://place.map.kakao.com/161552912",
    "google": "https://maps.google.com/?cid=6527311009099968941"
  },
  {
    "id": "punhi", "name": "푼히", "area": "강원·제주",
    "district": "춘천 소양", "region": "", "type": "케이크",
    "lat": 37.88403, "lng": 127.72541,
    "address": "강원 춘천시 소양고개길 20 1층",
    "hours": "월·화·금·토·일 11:00 - 18:30 (수·목 휴무)",
    "gfNote": "쌀가루·아몬드가루로 만드는 글루텐프리 쌀케이크 전문",
    "menu": "레몬 쌀케이크, 호지밤 쌀케이크, 제주말차 쌀케이크, 피낭시에",
    "naver": "", "kakao": "http://place.map.kakao.com/779786429",
    "google": "https://maps.google.com/?cid=9462612459942839151"
  },
  {
    "id": "swiruhwa", "name": "쉬러와 쌀케이크", "area": "강원·제주",
    "district": "춘천 신북", "region": "", "type": "케이크",
    "lat": 37.95192, "lng": 127.73084,
    "address": "강원 춘천시 신북읍 지내고탄로 246",
    "hours": "매일 11:00 - 19:00",
    "gfNote": "습식 쌀가루로 만드는 글루텐프리 쌀케이크",
    "menu": "춘천 소양강 쌀케이크, 발로나 초코 쌀케이크, 쌀 티라미수, 단호박 찹쌀 타르트",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=18313028321338519555"
  },
  {
    "id": "belo", "name": "베로", "area": "강원·제주",
    "district": "강릉", "region": "", "type": "케이크",
    "lat": 37.75485, "lng": 128.89274,
    "address": "강원 강릉시 토성로 146 1층",
    "hours": "매일 11:00 - 20:00",
    "gfNote": "쌀 시트로 만드는 쌀케이크·쌀 롤케이크 카페",
    "menu": "순우유·딸기 쌀케이크, 쌀 롤케이크, 바스크치즈케이크",
    "naver": "", "kakao": "",
    "google": "https://maps.google.com/?cid=12844987337167580666"
  },
  {
    "id": "chaeksaek", "name": "채색", "area": "강원·제주",
    "district": "제주 이도동", "region": "", "type": "케이크",
    "lat": 33.48935, "lng": 126.53628,
    "address": "제주 제주시 구남동2길 15-4",
    "hours": "매일 12:00 - 22:00",
    "gfNote": "글루텐프리 쌀케이크·쌀 휘낭시에를 내는 카페",
    "menu": "보늬밤·고구마·딸기 쌀케이크, 쌀 휘낭시에, 조각 모둠 케이크",
    "naver": "", "kakao": "http://place.map.kakao.com/1897849539",
    "google": "https://maps.google.com/?cid=8513261531475497192"
  },
  {
    "id": "kirara", "name": "키라라", "area": "강원·제주",
    "district": "제주 아라동", "region": "", "type": "케이크",
    "lat": 33.49351, "lng": 126.54266,
    "address": "제주 제주시 신설로6길 8 1층",
    "hours": "매일 10:00 - 20:00 (수 휴무)",
    "gfNote": "글루텐프리 쌀케이크·쌀 휘낭시에·쌀 마들렌",
    "menu": "단호박·쑥·얼그레이 쌀갸또, 딸기 쌀케이크, 쌀 휘낭시에",
    "naver": "", "kakao": "http://place.map.kakao.com/1359393217",
    "google": "https://maps.google.com/?cid=8704654018937386162"
  },
]

allp = seoul + new
out = {
  "title": "전국 글루텐프리 쌀디저트 지도",
  "updated": "2026-12-05",
  "notice": "사용자 제보로 함께 채우는 지도예요. 방문 전 실제 영업 여부와 100% 글루텐프리 여부는 꼭 직접 확인해 주세요!",
  "places": allp
}
json.dump(out, open('places.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
c = collections.Counter(p['area'] for p in allp)
print(len(allp), dict(c))
print('dup ids:', [k for k, v in collections.Counter(p['id'] for p in allp).items() if v > 1])
