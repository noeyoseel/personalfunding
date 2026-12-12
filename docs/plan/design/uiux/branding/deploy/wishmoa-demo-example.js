/* wishmoa 시연용 예시 펀딩 한 건 (2026-12-11)
   랜딩 첫 화면 미리보기와 프로토타입 예시 초대(?demo=invite, 시연 흐름)가 함께 씀. 일반 펀딩 계산에는 쓰지 않음.
   - 예시: 민지 님 · 무선 이어폰 · 목표 180,000원 · 함께할 친구 6명
   - 생일: 오늘(한국 시간)부터 12일 뒤. 마감: 생일 전날 23:59 (한국 시간)
   - D-day: 마감까지 남은 시간을 하루 단위로 올림 (프로토타입 화면과 같은 식)
   - 추천 금액: FR-14 규칙(한 사람 몫의 1/4 · 1/2 · 1배, 1만 원 단위 반올림, 최소 1만 원)으로 계산 */
(function () {
  var DAY = 86400000, KST = 9 * 3600000, DAYS = ['일', '월', '화', '수', '목', '금', '토'];
  var EX = { host: '민지', giftName: '무선 이어폰', price: 180000, target: 180000, people: 6, bdayInDays: 12, picked: 30000 };

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  // 한국 시간 기준 날짜를 UTC 필드로 다룸 (기기 시간대와 상관없이 같은 값)
  function kstToday() { var k = new Date(Date.now() + KST); return Date.UTC(k.getUTCFullYear(), k.getUTCMonth(), k.getUTCDate()); }
  function iso(ms) { var d = new Date(ms); return d.getUTCFullYear() + '-' + pad(d.getUTCMonth() + 1) + '-' + pad(d.getUTCDate()); }

  var bday = kstToday() + EX.bdayInDays * DAY;
  var deadlineDay = bday - DAY;
  var deadlineMs = deadlineDay + (23 * 60 + 59) * 60000 - KST;   // 실제 마감 시각
  var dd = new Date(deadlineDay);

  function recos() {
    var per = EX.target / EX.people, out = [];
    [0.25, 0.5, 1].forEach(function (k) { var v = Math.max(10000, Math.round(per * k / 10000) * 10000); if (out.indexOf(v) < 0) out.push(v); });
    return out.sort(function (a, b) { return a - b; });
  }

  window.WM_DEMO = {
    example: EX,
    bdayISO: iso(bday),
    deadlineInput: iso(deadlineDay) + 'T23:59',          // 프로토타입 마감 입력칸 값
    deadlineMs: deadlineMs,
    deadlineLabel: (dd.getUTCMonth() + 1) + '월 ' + dd.getUTCDate() + '일 (' + DAYS[dd.getUTCDay()] + ') 23:59',
    dday: function () { var n = Math.ceil((deadlineMs - Date.now()) / DAY); return n <= 0 ? '오늘 마감' : '마감까지 D-' + n; },
    recos: recos(),
    man: function (n) { return (n / 10000).toLocaleString('ko-KR', { maximumFractionDigits: 1 }) + '만 원'; }
  };
})();
