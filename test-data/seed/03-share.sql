-- db: wishmoa
-- check-table: share.photo
-- wishmoa 테스트 데이터: share 서비스 (사진 9 · 마무리 카드 3 · 측정 기록)
-- 회원 ID · 펀딩 ID는 01-member.sql · 02-funding.sql의 고정값을 그대로 씀(서로 외래 키는 없고 값만 같음)
-- 사진 파일은 DB 행만으로는 생기지 않음: load.py가 로컬 LocalStack S3에 자리표시 이미지를 올림(없어도 DB 조회는 동작)
TRUNCATE share.closing_card, share.photo, share.activity_log RESTART IDENTITY CASCADE;

-- 1. 사진 ---------------------------------------------------------------------------------------------------------
-- 선물 사진(GIFT): funding.gift_photo_key가 이 키를 가리킴. 카드에 연결되기 전이라 funding_id는 비어 있음
-- 구매 인증 사진(PURCHASE): 마무리 카드에 연결된 사진(funding_id · linked_at 쌍으로 채워짐)
INSERT INTO share.photo (photo_key, storage_path, owner_member_id, purpose, width, height, byte_size, uploaded_at,
                         funding_id, linked_at) VALUES
  ('wm_photo_gift_101_000000', 'photos/wm_photo_gift_101_000000.jpg', '00000000-0000-0000-0001-000000000101', 'GIFT',
   800, 800, 30000, now() - interval '1 day', NULL, NULL),
  ('wm_photo_gift_102_000000', 'photos/wm_photo_gift_102_000000.jpg', '00000000-0000-0000-0001-000000000102', 'GIFT',
   800, 800, 30000, now() - interval '3 days', NULL, NULL),
  ('wm_photo_gift_103_000000', 'photos/wm_photo_gift_103_000000.jpg', '00000000-0000-0000-0001-000000000103', 'GIFT',
   800, 800, 30000, now() - interval '12 days', NULL, NULL),
  ('wm_photo_gift_106_000000', 'photos/wm_photo_gift_106_000000.jpg', '00000000-0000-0000-0001-000000000106', 'GIFT',
   800, 800, 30000, now() - interval '3 days', NULL, NULL),
  ('wm_photo_card_103_000000', 'photos/wm_photo_card_103_000000.jpg', '00000000-0000-0000-0001-000000000103', 'PURCHASE',
   800, 800, 30000, now() - interval '20 hours', '00000000-0000-0000-0002-000000000103', now() - interval '20 hours'),
  ('wm_photo_card_105_000000', 'photos/wm_photo_card_105_000000.jpg', '00000000-0000-0000-0001-000000000105', 'PURCHASE',
   800, 800, 30000, now() - interval '2 days', '00000000-0000-0000-0002-000000000105', now() - interval '2 days'),
  -- 정리 대상: 정리된(PURGED) 펀딩 120이 가리키던 사진. 올린 회원은 이미 없음(TC-34 사진 정리)
  ('wm_photo_gift_120_000000', 'photos/wm_photo_gift_120_000000.jpg', '00000000-0000-0000-0001-000000000999', 'GIFT',
   800, 800, 30000, now() - interval '430 days', NULL, NULL),
  -- 정리 대상: 어느 펀딩도 쓰지 않고 24시간 유예가 지난 사진(30시간 전 올림)
  ('wm_photo_stale_107_00000', 'photos/wm_photo_stale_107_00000.jpg', '00000000-0000-0000-0001-000000000107', 'PURCHASE',
   800, 800, 30000, now() - interval '30 hours', NULL, NULL),
  -- 유예 안: 1시간 전에 올린 사진(정리하면 안 됨)
  ('wm_photo_fresh_107_0000x', 'photos/wm_photo_fresh_107_0000x.jpg', '00000000-0000-0000-0001-000000000107', 'GIFT',
   800, 800, 30000, now() - interval '1 hour', NULL, NULL);

-- 2. 마무리 카드(펀딩 1개당 1장, 끝난 펀딩만). 초대 토큰은 원문 없이 SHA-256 16진 해시만 저장
-- 103: 사진 있음 / 104: 모자람 + "선물 바꿈" 안내 한 줄(has_extra_line) / 105: 사진 있음, 다 받았어요 뒤
INSERT INTO share.closing_card (funding_id, owner_member_id, phrase_id, has_extra_line, photo_key, invite_token_hash,
                                saved_at) VALUES
  ('00000000-0000-0000-0002-000000000103', '00000000-0000-0000-0001-000000000103', 'THX-01', FALSE,
   'wm_photo_card_103_000000',
   encode(sha256(convert_to('wmtest-invite-103-goal-0000000001', 'UTF8')), 'hex'), now() - interval '20 hours'),
  ('00000000-0000-0000-0002-000000000104', '00000000-0000-0000-0001-000000000104', 'THX-03', TRUE,
   NULL,
   encode(sha256(convert_to('wmtest-invite-104-ended-000000001', 'UTF8')), 'hex'), now() - interval '1 day'),
  ('00000000-0000-0000-0002-000000000105', '00000000-0000-0000-0001-000000000105', 'THX-02', FALSE,
   'wm_photo_card_105_000000',
   encode(sha256(convert_to('wmtest-invite-105-done-0000000001', 'UTF8')), 'hex'), now() - interval '2 days');

-- 3. 측정 기록(회원 ID · 이름 · 연락처 · 계좌번호 · 링크 없음). share_sent: step=공유 종류, choice=통로
INSERT INTO share.activity_log (event_name, occurred_at, funding_id, step, choice, amount) VALUES
  ('share_sent', now() - interval '2 days',   '00000000-0000-0000-0002-000000000102', 'INVITE',          'KAKAO',        NULL),
  ('share_sent', now() - interval '2 days',   '00000000-0000-0000-0002-000000000102', 'INVITE',          'LINK_COPY',    NULL),
  ('share_sent', now() - interval '47 hours', '00000000-0000-0000-0002-000000000102', 'INVITE_DELEGATE', 'KAKAO',        NULL),
  ('share_sent', now() - interval '10 days',  '00000000-0000-0000-0002-000000000103', 'INVITE',          'KAKAO',        NULL),
  ('share_sent', now() - interval '12 days',  '00000000-0000-0000-0002-000000000104', 'INVITE',          'SMS',          NULL),
  ('share_sent', now() - interval '7 days',   '00000000-0000-0000-0002-000000000109', 'INVITE',          'NATIVE_SHARE', NULL),
  ('share_sent', now() - interval '19 hours', '00000000-0000-0000-0002-000000000103', 'CLOSING_CARD',    'KAKAO',        NULL),
  ('closing_card_saved', now() - interval '20 hours', '00000000-0000-0000-0002-000000000103', 'with_photo', 'THX-01', NULL),
  ('closing_card_saved', now() - interval '1 day',    '00000000-0000-0000-0002-000000000104', 'no_photo',   'THX-03', NULL),
  ('closing_card_saved', now() - interval '2 days',   '00000000-0000-0000-0002-000000000105', 'with_photo', 'THX-02', NULL);
