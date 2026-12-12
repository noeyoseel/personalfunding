-- db: wishmoa
-- check-table: funding.funding
-- wishmoa 테스트 데이터: funding 서비스 (펀딩 18 · 신고 115 · 정정 이력 6 · 받을 곳 11 · 측정 기록)
-- ID 규칙: 회원 00000000-0000-0000-0001-000000000NNN / 펀딩 ...0002-000000000NNN / 신고 ...0003-(NNN*1000+순번 12자리)
-- 시각 · 날짜는 모두 now() 기준 상대값. 날짜는 한국 시간 기준(Asia/Seoul)
-- 받을 곳 암호문은 로컬 KMS로 만들어야 열리므로 test-data/load.py가 psql 변수(cipher_NNN)로 넘김.
--   load.py 없이 이 파일만 실행하면 아래 대체값이 들어가며(받을 곳 조회는 복호화 실패), 나머지는 정상임
\if :{?cipher_101}
\else
\set cipher_101 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif
\if :{?cipher_102}
\else
\set cipher_102 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif
\if :{?cipher_103}
\else
\set cipher_103 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif
\if :{?cipher_104}
\else
\set cipher_104 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif
\if :{?cipher_106}
\else
\set cipher_106 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif
\if :{?cipher_109}
\else
\set cipher_109 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif
\if :{?cipher_110}
\else
\set cipher_110 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif
\if :{?cipher_111}
\else
\set cipher_111 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif
\if :{?cipher_112}
\else
\set cipher_112 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif
\if :{?cipher_113}
\else
\set cipher_113 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif
\if :{?cipher_114}
\else
\set cipher_114 'v1.UNENCRYPTED.PLACEHOLDER.x'
\endif

TRUNCATE funding.funding, funding.report, funding.report_correction, funding.receiver, funding.activity_log
  RESTART IDENTITY CASCADE;

-- 1. 펀딩 ---------------------------------------------------------------------------------------------------------
-- 상태: DRAFT(101 · 115) / OPEN(102 · 109 · 110 · 111 · 112 · 113) / CLOSED_GOAL(103 · 105) /
--       CLOSED_DEADLINE(104 · 108 4건 · 114) / PAUSED(106) / PURGED(120)
-- total_reported · friend_report_count는 신고를 넣은 뒤 4번에서 신고 합으로 채움(여기서는 0)
INSERT INTO funding.funding (
  funding_id, owner_member_id, occasion, owner_nickname, status,
  gift_name, gift_price, gift_shop_url, gift_photo_key, target_amount, expected_friend_count, usual_gift_amount,
  shortfall_rule, surplus_rule, birthday, deadline_at, invite_token, grade,
  total_reported, friend_report_count, created_at, opened_at, closed_at, receipt_confirmed_at, paused_at, status_reason
) VALUES
  -- 101 작성 중(열기 직전, 다섯 항목 모두 채움). 열면 등급 HIGH(18만 원)
  ('00000000-0000-0000-0002-000000000101', '00000000-0000-0000-0001-000000000101', 'BIRTHDAY', '민지', 'DRAFT',
   '무선 이어폰', 180000, 'https://shop.example.com/items/wireless-earbuds', 'wm_photo_gift_101_000000', 180000, 6, 50000,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date + 7, now() + interval '6 days', NULL, NULL,
   0, 0, now() - interval '1 day', NULL, NULL, NULL, NULL, NULL),
  -- 102 진행 중(별명 10자 신고 · 수정 3회 도달 신고 포함)
  ('00000000-0000-0000-0002-000000000102', '00000000-0000-0000-0001-000000000102', 'BIRTHDAY', '서준', 'OPEN',
   '미니 블렌더', 90000, 'https://shop.example.com/items/mini-blender', 'wm_photo_gift_102_000000', 90000, 6, 50000,
   'SWITCH_GIFT', 'OWNER_RETURNS', (now() AT TIME ZONE 'Asia/Seoul')::date + 5, now() + interval '3 days',
   'wmtest-invite-102-open-0000000001', 'NORMAL',
   0, 0, now() - interval '3 days', now() - interval '2 days', NULL, NULL, NULL, NULL),
  -- 103 목표 도달로 끝남(목표 15만 원 = 일반/고액 경계에서 고액, 합계 16만 원 = 남음)
  ('00000000-0000-0000-0002-000000000103', '00000000-0000-0000-0001-000000000103', 'BIRTHDAY', '하은', 'CLOSED_GOAL',
   '공기청정기', 150000, 'https://shop.example.com/items/air-purifier', 'wm_photo_gift_103_000000', 150000, 8, 50000,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date + 3, now() + interval '2 days',
   'wmtest-invite-103-goal-0000000001', 'HIGH',
   0, 0, now() - interval '12 days', now() - interval '10 days', now() - interval '1 day', NULL, NULL, NULL),
  -- 104 마감으로 끝남(목표 12만 원, 모인 7만 5천 원 = 모자람, 기준은 "선물을 바꿔요")
  ('00000000-0000-0000-0002-000000000104', '00000000-0000-0000-0001-000000000104', 'BIRTHDAY', '도현', 'CLOSED_DEADLINE',
   '캠핑 랜턴 세트', 120000, 'https://shop.example.com/items/camping-lantern', NULL, 120000, 6, 50000,
   'SWITCH_GIFT', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date - 1, now() - interval '2 days',
   'wmtest-invite-104-ended-000000001', 'NORMAL',
   0, 0, now() - interval '14 days', now() - interval '12 days', now() - interval '2 days', NULL, NULL, NULL),
  -- 105 끝난 뒤 "다 받았어요"까지 마침(목표와 딱 같음 = EXACT)
  ('00000000-0000-0000-0002-000000000105', '00000000-0000-0000-0001-000000000105', 'BIRTHDAY', '유나', 'CLOSED_GOAL',
   '보온 텀블러', 60000, 'https://shop.example.com/items/tumbler', NULL, 60000, 6, 50000,
   'OWNER_COVERS', 'OWNER_RETURNS', (now() AT TIME ZONE 'Asia/Seoul')::date, now() - interval '1 day',
   'wmtest-invite-105-done-0000000001', 'NORMAL',
   0, 0, now() - interval '11 days', now() - interval '9 days', now() - interval '3 days', now() - interval '2 days',
   NULL, NULL),
  -- 106 운영자가 멈춤(친구 조회는 404, 받을 곳은 숨김)
  ('00000000-0000-0000-0002-000000000106', '00000000-0000-0000-0001-000000000106', 'BIRTHDAY', '지안', 'PAUSED',
   '전기 포트', 100000, NULL, 'wm_photo_gift_106_000000', 100000, 4, NULL,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date + 4, now() + interval '3 days',
   'wmtest-invite-106-paused-00000001', 'NORMAL',
   0, 0, now() - interval '3 days', now() - interval '2 days', NULL, NULL, now() - interval '1 hour',
   'IMPERSONATION_SUSPECTED'),
  -- 108 지난 펀딩 4건: 등급 경계(149,999 일반 / 150,000 고액 / 300,000 고액 / 300,001 프리미엄), 모두 마감으로 끝남
  ('00000000-0000-0000-0002-000000001081', '00000000-0000-0000-0001-000000000108', 'BIRTHDAY', '태오', 'CLOSED_DEADLINE',
   '로봇 청소기', 149999, 'https://shop.example.com/items/robot-cleaner', NULL, 149999, 5, NULL,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date - 19, now() - interval '20 days',
   'wmtest-invite-1081-hist-000000001', 'NORMAL',
   0, 0, now() - interval '30 days', now() - interval '28 days', now() - interval '20 days', NULL, NULL, NULL),
  ('00000000-0000-0000-0002-000000001082', '00000000-0000-0000-0001-000000000108', 'BIRTHDAY', '태오', 'CLOSED_DEADLINE',
   '전동 칫솔 세트', 150000, 'https://shop.example.com/items/toothbrush-set', NULL, 150000, 5, NULL,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date - 39, now() - interval '40 days',
   'wmtest-invite-1082-hist-000000001', 'HIGH',
   0, 0, now() - interval '50 days', now() - interval '48 days', now() - interval '40 days', NULL, NULL, NULL),
  ('00000000-0000-0000-0002-000000001083', '00000000-0000-0000-0001-000000000108', 'BIRTHDAY', '태오', 'CLOSED_DEADLINE',
   '디지털 카메라', 300000, 'https://shop.example.com/items/digital-camera', NULL, 300000, 8, NULL,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date - 59, now() - interval '60 days',
   'wmtest-invite-1083-hist-000000001', 'HIGH',
   0, 0, now() - interval '70 days', now() - interval '68 days', now() - interval '60 days', NULL, NULL, NULL),
  ('00000000-0000-0000-0002-000000001084', '00000000-0000-0000-0001-000000000108', 'BIRTHDAY', '태오', 'CLOSED_DEADLINE',
   '태블릿', 300001, 'https://shop.example.com/items/tablet', NULL, 300001, 8, NULL,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date - 79, now() - interval '80 days',
   'wmtest-invite-1084-hist-000000001', 'PREMIUM',
   0, 0, now() - interval '90 days', now() - interval '88 days', now() - interval '80 days', NULL, NULL, NULL),
  -- 109 최대 경계(목표 100만 원 = 시범 상한, 인원 50명, 신고 50건 = 참여 인원 상한 도달)
  ('00000000-0000-0000-0002-000000000109', '00000000-0000-0000-0001-000000000109', 'BIRTHDAY', '우진', 'OPEN',
   '노트북', 1000000, 'https://shop.example.com/items/laptop', NULL, 1000000, 50, 50000,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date + 21, now() + interval '20 days',
   'wmtest-invite-109-max-00000000001', 'PREMIUM',
   0, 0, now() - interval '8 days', now() - interval '7 days', NULL, NULL, NULL, NULL),
  -- 110 최소 경계(목표 5만 원 · 인원 1명 · 선물 이름 40자 · 주인공 별명 20자), 신고 없음
  ('00000000-0000-0000-0002-000000000110', '00000000-0000-0000-0001-000000000110', 'BIRTHDAY',
   left(repeat('가나다라마', 4), 20), 'OPEN',
   left(repeat('아주긴선물이름', 6), 40), 50000, 'https://shop.example.com/items/min-boundary', NULL, 50000, 1, NULL,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date + 11, now() + interval '10 days',
   'wmtest-invite-110-min-00000000001', 'NORMAL',
   0, 0, now() - interval '2 days', now() - interval '1 day', NULL, NULL, NULL, NULL),
  -- 111 마감 15분 전
  ('00000000-0000-0000-0002-000000000111', '00000000-0000-0000-0001-000000000111', 'BIRTHDAY', '예준', 'OPEN',
   '북 스탠드 세트', 80000, 'https://shop.example.com/items/book-stand', NULL, 80000, 4, 50000,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date + 1, now() + interval '15 minutes',
   'wmtest-invite-111-soon-0000000001', 'NORMAL',
   0, 0, now() - interval '6 days', now() - interval '5 days', NULL, NULL, NULL, NULL),
  -- 112 마감 시각은 지났는데 상태는 아직 OPEN(주기 작업 전). 친구 조회는 "마감"으로 보이고, 작업이 끝내면 CLOSED_DEADLINE
  ('00000000-0000-0000-0002-000000000112', '00000000-0000-0000-0001-000000000112', 'BIRTHDAY', '다온', 'OPEN',
   '핸드 드립 세트', 70000, 'https://shop.example.com/items/hand-drip', NULL, 70000, 3, NULL,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date + 1, now() - interval '1 hour',
   'wmtest-invite-112-late-0000000001', 'NORMAL',
   0, 0, now() - interval '6 days', now() - interval '5 days', NULL, NULL, NULL, NULL),
  -- 113 탈퇴 대기 회원의 진행 중 펀딩(member 서비스 삭제 재요청이 지울 대상)
  ('00000000-0000-0000-0002-000000000113', '00000000-0000-0000-0001-000000000113', 'BIRTHDAY', '탈퇴1', 'OPEN',
   '스마트 워치 밴드', 100000, 'https://shop.example.com/items/watch-band', NULL, 100000, 5, NULL,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date + 4, now() + interval '3 days',
   'wmtest-invite-113-withdrawn-0001', 'NORMAL',
   0, 0, now() - interval '5 days', now() - interval '4 days', NULL, NULL, NULL, NULL),
  -- 114 탈퇴 대기 회원의 끝난 펀딩(삭제 12회 실패)
  ('00000000-0000-0000-0002-000000000114', '00000000-0000-0000-0001-000000000114', 'BIRTHDAY', '탈퇴2', 'CLOSED_DEADLINE',
   '무드 조명', 90000, 'https://shop.example.com/items/mood-light', NULL, 90000, 6, NULL,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date, now() - interval '1 day',
   'wmtest-invite-114-withdrawn-0002', 'NORMAL',
   0, 0, now() - interval '8 days', now() - interval '6 days', now() - interval '1 day', NULL, NULL, NULL),
  -- 115 작성 중 일부(선물 · 목표만). 열기 시도하면 MISSING_ITEMS(RECEIVER · RULES · DEADLINE)
  ('00000000-0000-0000-0002-000000000115', '00000000-0000-0000-0001-000000000115', 'BIRTHDAY', '소율', 'DRAFT',
   '캠핑 의자', 70000, 'https://shop.example.com/items/camping-chair', NULL, 70000, NULL, NULL,
   NULL, NULL, NULL, NULL, NULL, NULL,
   0, 0, now() - interval '2 days', NULL, NULL, NULL, NULL, NULL),
  -- 120 보관 기간이 지나 정리됨(PURGED). 회원 ID · 별명 · 초대 토큰 · 쇼핑몰 주소는 비고 사진 키만 남음
  ('00000000-0000-0000-0002-000000000120', NULL, 'BIRTHDAY', NULL, 'PURGED',
   '정리된 선물', 80000, NULL, 'wm_photo_gift_120_000000', 80000, 5, NULL,
   'OWNER_COVERS', 'SPEND_ON_GIFT', (now() AT TIME ZONE 'Asia/Seoul')::date - 399, now() - interval '400 days',
   NULL, 'NORMAL',
   0, 0, now() - interval '430 days', now() - interval '420 days', now() - interval '400 days', NULL, NULL, NULL);

-- 2. 받을 곳(암호문은 load.py가 로컬 KMS로 만든 값) -------------------------------------------------------------------
-- 종류: 송금 링크(101 · 103 · 106 · 110 ~ 113) / 계좌(102 · 104 · 109 · 114). 평문은 load.py RECEIVERS 표에 있음
-- 가림값은 평문과 같아야 함: 링크 "연결됨", 계좌 "은행이름 ****끝4자리"
INSERT INTO funding.receiver (funding_id, receiver_type, cipher_text, masked_value, visibility, delete_due_at) VALUES
  ('00000000-0000-0000-0002-000000000101', 'TRANSFER_LINK', :'cipher_101', '연결됨', 'VISIBLE', NULL),
  ('00000000-0000-0000-0002-000000000102', 'BANK_ACCOUNT',  :'cipher_102', '신한 ****0102', 'VISIBLE', NULL),
  -- 끝난 펀딩: 종료 + 7일에 지워짐(삭제 기한 안)
  ('00000000-0000-0000-0002-000000000103', 'TRANSFER_LINK', :'cipher_103', '연결됨', 'VISIBLE', now() + interval '6 days'),
  ('00000000-0000-0000-0002-000000000104', 'BANK_ACCOUNT',  :'cipher_104', '국민 ****0104', 'VISIBLE', now() + interval '5 days'),
  -- 멈춘 펀딩: 받을 곳 숨김 + 삭제 기한
  ('00000000-0000-0000-0002-000000000106', 'TRANSFER_LINK', :'cipher_106', '연결됨', 'HIDDEN', now() + interval '7 days'),
  ('00000000-0000-0000-0002-000000000109', 'BANK_ACCOUNT',  :'cipher_109', '카카오뱅크 ****0109', 'VISIBLE', NULL),
  ('00000000-0000-0000-0002-000000000110', 'TRANSFER_LINK', :'cipher_110', '연결됨', 'VISIBLE', NULL),
  ('00000000-0000-0000-0002-000000000111', 'TRANSFER_LINK', :'cipher_111', '연결됨', 'VISIBLE', NULL),
  ('00000000-0000-0000-0002-000000000112', 'BANK_ACCOUNT',  :'cipher_112', '농협 ****0112', 'VISIBLE', NULL),
  ('00000000-0000-0000-0002-000000000113', 'TRANSFER_LINK', :'cipher_113', '연결됨', 'VISIBLE', NULL),
  -- 삭제 기한이 이미 지난 받을 곳(주기 작업 purge-receivers가 지울 대상, TC-26)
  ('00000000-0000-0000-0002-000000000114', 'BANK_ACCOUNT',  :'cipher_114', '우리 ****0114', 'VISIBLE', now() - interval '1 hour');

-- 3. 신고 -----------------------------------------------------------------------------------------------------------
-- 별명은 가상임. 실제 인물과 무관함
-- 102: 8건(진행 중). 순번 2 = 수정 3회 도달(처음 3,000원 → 5,000원), 순번 8 = 별명 10자 경계
INSERT INTO funding.report (report_id, funding_id, nickname, amount, original_amount, kind, status, reported_at,
                            corrected_at, edit_count, first_amount)
SELECT ('00000000-0000-0000-0003-' || lpad((102000 + i)::text, 12, '0'))::uuid,
       '00000000-0000-0000-0002-000000000102',
       CASE i WHEN 8 THEN left(repeat('가나다라', 3), 10)
              ELSE (ARRAY['윤서','지호','수아','도윤','하린','예준','서윤'])[i] END,
       (ARRAY[10000, 5000, 10000, 15000, 5000, 10000, 5000, 10000])[i],
       NULL, 'FRIEND', 'ACTIVE',
       now() - interval '2 days' + i * interval '4 hours', NULL,
       CASE i WHEN 2 THEN 3 ELSE 0 END,
       CASE i WHEN 2 THEN 3000 ELSE (ARRAY[10000, 5000, 10000, 15000, 5000, 10000, 5000, 10000])[i] END
FROM generate_series(1, 8) AS i;

-- 103: 25건(목록 3페이지: 페이지 크기 10 x 2 + 1 이상). 친구 22 + 주인공 몫 1 + 입금 더하기 2
--   친구 순번 3 = 수정 1회(3,000 → 5,000) / 5 = 주인공이 금액 바로잡음(8,000 → 10,000) / 7 · 11 = 확인 안 됨
INSERT INTO funding.report (report_id, funding_id, nickname, amount, original_amount, kind, status, reported_at,
                            corrected_at, edit_count, first_amount)
SELECT ('00000000-0000-0000-0003-' || lpad((103000 + i)::text, 12, '0'))::uuid,
       '00000000-0000-0000-0002-000000000103',
       (ARRAY['윤서','지호','수아','도윤','하린','예준','서윤','주원','다은','시우','아린','건우','유나','현우','소율',
              '민재','채원','지안','태오','나연','은호','세린'])[i],
       CASE i % 3 WHEN 2 THEN 10000 ELSE 5000 END,
       CASE i WHEN 5 THEN 8000 ELSE NULL END,
       'FRIEND',
       CASE WHEN i IN (7, 11) THEN 'UNCONFIRMED' ELSE 'ACTIVE' END,
       now() - interval '10 days' + i * interval '8 hours',
       CASE WHEN i IN (5, 7, 11) THEN now() - interval '12 hours' ELSE NULL END,
       CASE i WHEN 3 THEN 1 ELSE 0 END,
       CASE i WHEN 3 THEN 3000 ELSE CASE i % 3 WHEN 2 THEN 10000 ELSE 5000 END END
FROM generate_series(1, 22) AS i;
INSERT INTO funding.report (report_id, funding_id, nickname, amount, original_amount, kind, status, reported_at,
                            corrected_at, edit_count, first_amount) VALUES
  ('00000000-0000-0000-0003-000000103023', '00000000-0000-0000-0002-000000000103', '하은',     10000, NULL, 'OWNER_SHARE', 'ACTIVE',
   now() - interval '9 days', NULL, 0, NULL),
  ('00000000-0000-0000-0003-000000103024', '00000000-0000-0000-0002-000000000103', '현금전달', 15000, NULL, 'MANUAL', 'ACTIVE',
   now() - interval '20 hours', NULL, 0, NULL),
  ('00000000-0000-0000-0003-000000103025', '00000000-0000-0000-0002-000000000103', '계좌입금', 5000,  NULL, 'MANUAL', 'ACTIVE',
   now() - interval '18 hours', NULL, 0, NULL);

-- 104: 10건 (10,000 x 5 + 5,000 x 5 = 75,000, 목표 12만 원에 모자람)
INSERT INTO funding.report (report_id, funding_id, nickname, amount, kind, status, reported_at, edit_count, first_amount)
SELECT ('00000000-0000-0000-0003-' || lpad((104000 + i)::text, 12, '0'))::uuid,
       '00000000-0000-0000-0002-000000000104',
       (ARRAY['윤서','지호','수아','도윤','하린','예준','서윤','주원','다은','시우'])[i],
       CASE WHEN i % 2 = 1 THEN 10000 ELSE 5000 END,
       'FRIEND', 'ACTIVE', now() - interval '12 days' + i * interval '1 day', 0,
       CASE WHEN i % 2 = 1 THEN 10000 ELSE 5000 END
FROM generate_series(1, 10) AS i;

-- 105: 6건 x 10,000 = 60,000 (목표와 딱 같음)
INSERT INTO funding.report (report_id, funding_id, nickname, amount, kind, status, reported_at, edit_count, first_amount)
SELECT ('00000000-0000-0000-0003-' || lpad((105000 + i)::text, 12, '0'))::uuid,
       '00000000-0000-0000-0002-000000000105',
       (ARRAY['윤서','지호','수아','도윤','하린','예준'])[i],
       10000, 'FRIEND', 'ACTIVE', now() - interval '9 days' + i * interval '1 day', 0, 10000
FROM generate_series(1, 6) AS i;

-- 106: 3건 (10,000 + 20,000 + 10,000)
INSERT INTO funding.report (report_id, funding_id, nickname, amount, kind, status, reported_at, edit_count, first_amount)
SELECT ('00000000-0000-0000-0003-' || lpad((106000 + i)::text, 12, '0'))::uuid,
       '00000000-0000-0000-0002-000000000106',
       (ARRAY['윤서','지호','수아'])[i],
       (ARRAY[10000, 20000, 10000])[i], 'FRIEND', 'ACTIVE', now() - interval '2 days' + i * interval '3 hours', 0,
       (ARRAY[10000, 20000, 10000])[i]
FROM generate_series(1, 3) AS i;

-- 108: 지난 펀딩 4건에 신고 1건씩(10,000). 신고 ID = 000000010811 ~ 010841
INSERT INTO funding.report (report_id, funding_id, nickname, amount, kind, status, reported_at, edit_count, first_amount)
SELECT ('00000000-0000-0000-0003-' || lpad((f.n * 10 + 1)::text, 12, '0'))::uuid,
       f.id, '윤서', 10000, 'FRIEND', 'ACTIVE', f.opened_at + interval '1 day', 0, 10000
FROM (SELECT funding_id AS id, opened_at, right(funding_id::text, 4)::int AS n
        FROM funding.funding
       WHERE owner_member_id = '00000000-0000-0000-0001-000000000108') AS f;

-- 109: 50건 x 10,000 = 500,000 (참여 인원 상한 50명 도달, 목표의 50%)
INSERT INTO funding.report (report_id, funding_id, nickname, amount, kind, status, reported_at, edit_count, first_amount)
SELECT ('00000000-0000-0000-0003-' || lpad((109000 + i)::text, 12, '0'))::uuid,
       '00000000-0000-0000-0002-000000000109',
       '친구' || i, 10000, 'FRIEND', 'ACTIVE', now() - interval '7 days' + i * interval '3 hours', 0, 10000
FROM generate_series(1, 50) AS i;

-- 111 · 112 · 113 · 114
INSERT INTO funding.report (report_id, funding_id, nickname, amount, kind, status, reported_at, edit_count, first_amount) VALUES
  ('00000000-0000-0000-0003-000000111001', '00000000-0000-0000-0002-000000000111', '윤서', 10000, 'FRIEND', 'ACTIVE', now() - interval '4 days', 0, 10000),
  ('00000000-0000-0000-0003-000000111002', '00000000-0000-0000-0002-000000000111', '지호', 20000, 'FRIEND', 'ACTIVE', now() - interval '3 days', 0, 20000),
  ('00000000-0000-0000-0003-000000112001', '00000000-0000-0000-0002-000000000112', '윤서', 10000, 'FRIEND', 'ACTIVE', now() - interval '4 days', 0, 10000),
  ('00000000-0000-0000-0003-000000112002', '00000000-0000-0000-0002-000000000112', '지호', 10000, 'FRIEND', 'ACTIVE', now() - interval '3 days', 0, 10000),
  ('00000000-0000-0000-0003-000000113001', '00000000-0000-0000-0002-000000000113', '윤서', 10000, 'FRIEND', 'ACTIVE', now() - interval '3 days', 0, 10000),
  ('00000000-0000-0000-0003-000000113002', '00000000-0000-0000-0002-000000000113', '지호', 10000, 'FRIEND', 'ACTIVE', now() - interval '2 days', 0, 10000),
  ('00000000-0000-0000-0003-000000114001', '00000000-0000-0000-0002-000000000114', '윤서', 10000, 'FRIEND', 'ACTIVE', now() - interval '5 days', 0, 10000),
  ('00000000-0000-0000-0003-000000114002', '00000000-0000-0000-0002-000000000114', '지호', 10000, 'FRIEND', 'ACTIVE', now() - interval '4 days', 0, 10000),
  ('00000000-0000-0000-0003-000000114003', '00000000-0000-0000-0002-000000000114', '수아', 10000, 'FRIEND', 'ACTIVE', now() - interval '3 days', 0, 10000);

-- 3-1. 정정 이력(103). 종류 4가지를 모두 넣음
INSERT INTO funding.report_correction (report_id, kind, previous_amount, new_amount, recorded_at) VALUES
  ('00000000-0000-0000-0003-000000103003', 'FRIEND_EDIT', 3000,  5000,  now() - interval '9 days'),
  ('00000000-0000-0000-0003-000000103005', 'AMOUNT_FIX',  8000,  10000, now() - interval '12 hours'),
  ('00000000-0000-0000-0003-000000103007', 'UNCONFIRMED', 5000,  NULL,  now() - interval '12 hours'),
  ('00000000-0000-0000-0003-000000103011', 'UNCONFIRMED', 10000, NULL,  now() - interval '12 hours'),
  ('00000000-0000-0000-0003-000000103024', 'MANUAL_ADD',  NULL,  15000, now() - interval '20 hours'),
  ('00000000-0000-0000-0003-000000103025', 'MANUAL_ADD',  NULL,  5000,  now() - interval '18 hours');

-- 4. 합계 맞춤: 신고 합(확인 안 됨 제외)과 친구 신고 건수로 펀딩의 합계 컬럼을 채움 ------------------------------------------
-- 기대값: 102 = 70,000 / 8 · 103 = 160,000 / 22 · 104 = 75,000 / 10 · 105 = 60,000 / 6 · 106 = 40,000 / 3
--        108 각 10,000 / 1 · 109 = 500,000 / 50 · 111 = 30,000 / 2 · 112 = 20,000 / 2 · 113 = 20,000 / 2 · 114 = 30,000 / 3
UPDATE funding.funding f SET
  total_reported = COALESCE((SELECT sum(r.amount) FROM funding.report r
                              WHERE r.funding_id = f.funding_id AND r.status = 'ACTIVE'), 0),
  friend_report_count = (SELECT count(*) FROM funding.report r
                          WHERE r.funding_id = f.funding_id AND r.kind = 'FRIEND');

-- 5. 측정 기록(NFR-21: 이름 · 연락처 · 계좌 · 링크 · 토큰 없음, 금액은 비율만) ----------------------------------------------
-- 5-1. 작성 단계 이벤트
INSERT INTO funding.activity_log (event_name, occurred_at, funding_id, step, choice, amount)
SELECT e.name, f.created_at + e.offset_min * interval '1 minute', f.funding_id, NULL, NULL, NULL
FROM funding.funding f
JOIN (VALUES ('FUNDING_DRAFT_CREATED', 0), ('GIFT_SAVED', 3), ('TARGET_SAVED', 6)) AS e(name, offset_min) ON TRUE
WHERE f.status <> 'PURGED' AND (e.name = 'FUNDING_DRAFT_CREATED' OR f.gift_name IS NOT NULL);
INSERT INTO funding.activity_log (event_name, occurred_at, funding_id)
SELECT 'RULES_SAVED', f.created_at + interval '9 minutes', f.funding_id FROM funding.funding f
 WHERE f.status <> 'PURGED' AND f.shortfall_rule IS NOT NULL;
INSERT INTO funding.activity_log (event_name, occurred_at, funding_id)
SELECT 'DEADLINE_SAVED', f.created_at + interval '12 minutes', f.funding_id FROM funding.funding f
 WHERE f.status <> 'PURGED' AND f.deadline_at IS NOT NULL;
INSERT INTO funding.activity_log (event_name, occurred_at, funding_id)
SELECT 'RECEIVER_SAVED', f.created_at + interval '15 minutes', f.funding_id
  FROM funding.funding f JOIN funding.receiver r USING (funding_id);
INSERT INTO funding.activity_log (event_name, occurred_at, funding_id)
SELECT 'FUNDING_OPENED', f.opened_at, f.funding_id FROM funding.funding f
 WHERE f.status <> 'PURGED' AND f.opened_at IS NOT NULL;
-- 5-2. 친구 이벤트: 신고마다 초대 화면 3회 열람 + 신고 1건(금액은 1인 부담 원래 값 대비 비율)
INSERT INTO funding.activity_log (event_name, occurred_at, funding_id, step)
SELECT 'INVITATION_VIEWED', r.reported_at - g * interval '10 minutes', r.funding_id, 'invitation'
FROM funding.report r CROSS JOIN generate_series(1, 3) AS g WHERE r.kind = 'FRIEND';
INSERT INTO funding.activity_log (event_name, occurred_at, funding_id, amount)
SELECT 'REPORT_CREATED', r.reported_at, r.funding_id,
       round(r.first_amount::numeric / (f.target_amount / f.expected_friend_count), 4)
FROM funding.report r JOIN funding.funding f USING (funding_id) WHERE r.kind = 'FRIEND';
-- 5-3. 종료 · 확인 이벤트(종료 시점 모인 비율)
INSERT INTO funding.activity_log (event_name, occurred_at, funding_id, step, amount)
SELECT 'FUNDING_CLOSED', f.closed_at, f.funding_id,
       CASE f.status WHEN 'CLOSED_GOAL' THEN 'goal' ELSE 'deadline' END,
       round(f.total_reported::numeric / f.target_amount, 4)
FROM funding.funding f WHERE f.status IN ('CLOSED_GOAL', 'CLOSED_DEADLINE') AND f.owner_member_id IS NOT NULL;
INSERT INTO funding.activity_log (event_name, occurred_at, funding_id)
SELECT 'RECEIPT_CONFIRMED', f.receipt_confirmed_at, f.funding_id FROM funding.funding f
 WHERE f.receipt_confirmed_at IS NOT NULL;
INSERT INTO funding.activity_log (event_name, occurred_at, funding_id)
SELECT 'FUNDING_PAUSED', f.paused_at, f.funding_id FROM funding.funding f WHERE f.status = 'PAUSED';
