/**
 * 🌾 전국 글루텐프리 쌀디저트 지도 — 가게 제보 웹앱 (Google Apps Script)
 *
 * 이 코드는 앱 안에서 보낸 가게 제보를 구글 시트에 저장하고,
 * 저장된 제보 목록을 앱에 돌려주는 역할을 합니다.
 *
 * ── 설치 방법 ─────────────────────────────────────────────
 * 1. 내 구글 스프레드시트(제보함)를 엽니다.
 * 2. 위 메뉴에서 [확장 프로그램] → [Apps Script] 를 누릅니다.
 * 3. 기존 코드를 모두 지우고 이 파일 내용을 그대로 붙여넣은 뒤 저장(Ctrl+S)합니다.
 * 4. 오른쪽 위 [배포] → [새 배포] →
 *      · 유형 선택: 웹 앱
 *      · 설명: 쌀디저트 제보 API
 *      · 다음 사용자로 실행: 나
 *      · 액세스 권한이 있는 사용자: 모든 사용자
 *    → [배포] → 구글 계정 권한 허용(처음 한 번만).
 * 5. 나오는 "웹 앱 URL"(https://script.google.com/macros/s/..../exec)을 복사합니다.
 * 6. 지도 앱 index.html 안의  const SCRIPT_URL = "";  에 그 주소를 넣고 저장합니다.
 *    (제가 대신 넣어 드리니, URL만 알려 주세요.)
 *
 *    ※ 코드를 고친 뒤에는 [배포] → [배포 관리] → 연필(수정) → 버전: 새 버전 → [배포]
 *      를 해야 실제 주소에 반영됩니다.
 *
 * ── 시트 사용법 ───────────────────────────────────────────
 * · 제보가 들어오면 아래 칸에 한 줄씩 쌓입니다.
 *   timestamp | name | district | address | note | lat | lng | status | area | gfLevel
 *             | reportType | updateType | contact | source | placeId
 *   - area(9번째)는 나중에 붙인 칸이라, 비어 있으면 서울로 봅니다.
 *   - gfLevel(10번째)은 새 가게 제보에서 고른 '완전 글루텐프리 / 일부 메뉴만 프리'입니다.
 *   - reportType(11번째)이  update  이면 이미 지도에 있는 가게의 폐업·정보 수정 제보입니다.
 *     (new 이거나 비어 있으면 새 가게 제보)
 *   - updateType(12번째)은 수정 제보 종류입니다.
 *       closed        폐업 / 영업 종료
 *       address_hours 주소 · 영업시간 변경
 *       gf            글루텐프리 범위 다름
 *       etc           기타 정보 수정
 *   - contact(13번째)·source(14번째)는 제보자가 남긴 연락처·출처 링크(선택),
 *     placeId(15번째)는 고친 가게의 앱 내부 id입니다.
 * · status 칸에  hidden  이라고 적으면 그 제보는 앱에 보이지 않습니다.
 *   (장난 글·폐업 가게를 지우지 않고 숨길 때 사용)
 * · 수정 제보를 반영한 뒤에는 status 칸에  done  이라고 적어 두면 구분하기 쉽습니다.
 * · 행을 지워도 되지만, 숨김(hidden)이 더 안전합니다.
 */

/* ===== 설정 ===== */
var SHEET_ID = ""; // 여기에 내 스프레드시트 ID를 넣거나, 시트에서 [확장 프로그램 > Apps Script]로 열어 그대로 쓰세요.
var SHEET_NAME = "제보";
var TIMEZONE = "Asia/Seoul";
var MAX_ROWS = 500;          // 앱에 내려줄 최대 제보 수
var DUPLICATE_MINUTES = 10;  // 같은 가게를 10분 안에 두 번 보내면 한 번만 저장
var HEADER = ["timestamp", "name", "district", "address", "note", "lat", "lng",
              "status", "area", "gfLevel", "reportType", "updateType", "contact", "source", "placeId"];

/* 수정 제보 종류 (앱의 제보 유형 버튼과 같은 값) */
var UPDATE_TYPES = {
  closed: "폐업 / 영업 종료",
  address_hours: "주소 · 영업시간 변경",
  gf: "글루텐프리 범위 다름",
  etc: "기타 정보 수정"
};

/* ===== 웹앱 진입점 ===== */
function doGet(e) {
  var action = (e && e.parameter && e.parameter.action) || "list";
  if (action === "list") return json_({ ok: true, places: readReports_() });
  /* 수정·폐업 제보만 따로 보고 싶을 때: 웹앱 주소 뒤에 ?action=updates */
  if (action === "updates") return json_({ ok: true, updates: readUpdates_() });
  return json_({ ok: false, error: "unknown action" });
}

function doPost(e) {
  try {
    var body = {};
    if (e && e.postData && e.postData.contents) {
      body = JSON.parse(e.postData.contents);
    } else if (e && e.parameter) {
      body = e.parameter;
    }

    var reportType = clean_(body.reportType, 10).toLowerCase() === "update" ? "update" : "new";
    var updateType = reportType === "update" ? clean_(body.updateType, 20) : "";
    var name = clean_(body.name, 80);
    var district = clean_(body.district, 120);
    var address = clean_(body.address, 200);
    var note = clean_(body.note, 500);
    var area = clean_(body.area, 20);
    var gfLabel = clean_(body.gfLabel, 20);
    var contact = clean_(body.contact, 120);
    var source = clean_(body.source, 300);
    var placeId = clean_(body.placeId, 60);

    if (!name) {
      return json_({ ok: false, error: "가게 이름은 꼭 필요해요." });
    }
    if (reportType === "update") {
      if (!updateType || !UPDATE_TYPES[updateType]) {
        return json_({ ok: false, error: "어떤 정보가 바뀌었는지 함께 보내 주세요." });
      }
    } else if (!district) {
      return json_({ ok: false, error: "가게 이름과 동네/주소는 꼭 필요해요." });
    }

    var lock = LockService.getScriptLock();
    lock.waitLock(10000);
    try {
      var sheet = getSheet_();
      if (isDuplicate_(sheet, name, district, reportType, updateType)) {
        return json_({ ok: true, saved: false, duplicate: true });
      }
      /* 좌표는 새 가게를 지도에 올릴 때만 찾습니다(수정 제보는 지도에 새 핀을 만들지 않음). */
      var geo = reportType === "update" ? { lat: "", lng: "" } : geocode_(district + " " + address);
      sheet.appendRow([
        Utilities.formatDate(new Date(), TIMEZONE, "yyyy-MM-dd HH:mm:ss"),
        name,
        district,
        address,
        note,
        geo.lat,
        geo.lng,
        reportType === "update" ? "update" : "shared",
        area,
        gfLabel,
        reportType,
        updateType,
        contact,
        source,
        placeId
      ]);
    } finally {
      lock.releaseLock();
    }

    return json_({ ok: true, saved: true, reportType: reportType });
  } catch (err) {
    return json_({ ok: false, error: String(err) });
  }
}

/* ===== 시트 읽기 / 쓰기 ===== */
function getSheet_() {
  var ss = SHEET_ID ? SpreadsheetApp.openById(SHEET_ID) : SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName(SHEET_NAME) || ss.insertSheet(SHEET_NAME);
  if (sheet.getLastRow() === 0) {
    sheet.appendRow(HEADER);
  } else {
    /* 예전 10칸 시트에도 11~15번째 칸 이름을 한 번 붙여 둡니다. */
    var head = sheet.getRange(1, 1, 1, HEADER.length).getValues()[0];
    for (var c = 0; c < HEADER.length; c++) {
      if (!String(head[c] || "").trim()) sheet.getRange(1, c + 1).setValue(HEADER[c]);
    }
  }
  return sheet;
}

/* 지도에 올릴 새 가게 제보만 돌려줍니다(수정·폐업 제보는 제외). */
function readReports_() {
  var out = readRows_(false);
  out.reverse(); // 최근 제보가 위로 오도록
  return out.slice(0, MAX_ROWS);
}

/* 폐업·정보 수정 제보만 따로 돌려줍니다(?action=updates). */
function readUpdates_() {
  var out = readRows_(true);
  out.reverse();
  return out.slice(0, MAX_ROWS);
}

function readRows_(onlyUpdates) {
  var sheet = getSheet_();
  var last = sheet.getLastRow();
  if (last < 2) return [];

  var values = sheet.getRange(2, 1, last - 1, HEADER.length).getValues();
  var out = [];
  for (var i = 0; i < values.length; i++) {
    var r = values[i];
    var status = String(r[7] || "").trim().toLowerCase();
    var reportType = String(r[10] || "").trim().toLowerCase();
    if (status === "hidden" || status === "done") continue;
    if (onlyUpdates) {
      if (reportType !== "update") continue;
    } else if (reportType === "update") {
      continue; // 수정 제보는 가게 목록에 올리지 않습니다.
    }
    var name = clean_(r[1], 80);
    if (!name) continue;
    out.push({
      id: "s" + (i + 2),
      name: name,
      district: clean_(r[2], 120),
      address: clean_(r[3], 200),
      note: clean_(r[4], 500),
      lat: number_(r[5]),
      lng: number_(r[6]),
      area: clean_(r[8], 20) || "서울",
      gfLabel: clean_(r[9], 20),
      gfLevel: gfLevel_(r[9]),
      reportType: reportType || "new",
      updateType: clean_(r[11], 20),
      contact: clean_(r[12], 120),
      source: clean_(r[13], 300),
      placeId: clean_(r[14], 60),
      ts: String(r[0] || "")
    });
  }
  return out;
}

function isDuplicate_(sheet, name, district, reportType, updateType) {
  var last = sheet.getLastRow();
  if (last < 2) return false;
  var start = Math.max(2, last - 40);
  var count = last - start + 1;
  var values = sheet.getRange(start, 1, count, 3).getValues();
  var types = sheet.getRange(start, 11, count, 1).getValues();
  var kinds = sheet.getRange(start, 12, count, 1).getValues();
  var limit = new Date().getTime() - DUPLICATE_MINUTES * 60 * 1000;
  var key = (name + "|" + district).replace(/\s+/g, " ").trim();
  for (var i = 0; i < values.length; i++) {
    var key2 = (String(values[i][1]) + "|" + String(values[i][2])).replace(/\s+/g, " ").trim();
    var t = values[i][0];
    var when = t instanceof Date ? t.getTime() : new Date(String(t)).getTime();
    if (key2 !== key || !when || when <= limit) continue;
    var rt = String(types[i][0] || "").trim().toLowerCase() === "update" ? "update" : "new";
    var ut = String(kinds[i][0] || "").trim();
    if (rt === reportType && (reportType !== "update" || ut === updateType)) return true;
  }
  return false;
}

/* ===== 도움 함수 ===== */
function gfLevel_(label) {
  var s = String(label == null ? "" : label).trim();
  if (s === "완전 글루텐프리") return "full";
  if (s === "일부 메뉴만 프리") return "partial";
  if (s === "잘 모름 / 확인 필요") return "unknown";
  return "";
}
function geocode_(query) {
  try {
    var res = Maps.newGeocoder().setRegion("kr").geocode(query);
    if (res && res.results && res.results.length) {
      var loc = res.results[0].geometry.location;
      return { lat: loc.lat, lng: loc.lng };
    }
  } catch (err) {
    // 좌표를 못 찾아도 제보 저장은 그대로 진행합니다.
  }
  return { lat: "", lng: "" };
}

function clean_(value, maxLength) {
  var s = String(value == null ? "" : value).replace(/[\r\n\t]+/g, " ").trim();
  if (maxLength && s.length > maxLength) s = s.substring(0, maxLength);
  return s;
}

function number_(value) {
  var n = Number(value);
  return isFinite(n) && value !== "" && value != null ? n : "";
}

function json_(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}
