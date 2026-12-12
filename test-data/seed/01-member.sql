-- db: wishmoa
-- check-table: member.member
-- wishmoa 테스트 데이터: member 서비스 (회원 13명 + 탈퇴 대기 2건)
-- 모든 값은 가상임. 카카오 회원 번호는 'test-kakao-NNNN' 형식의 가짜 값이며 실제 카카오 계정과 무관함
-- 회원 ID 규칙: 00000000-0000-0000-0001-000000000NNN (NNN은 test-data.md 1장 계정 번호)
-- 시각은 모두 now() 기준 상대값이라 적재할 때마다 "방금 만든 데이터"처럼 맞춰짐
TRUNCATE member.member, member.pending_deletion;

INSERT INTO member.member (member_id, kakao_member_no, nickname, joined_at, last_login_at) VALUES
  -- 101 시연 계정: 펀딩 작성 중(모든 항목을 채운 상태). F1 ~ F7을 이 계정 하나로 돌림
  ('00000000-0000-0000-0001-000000000101', 'test-kakao-0101', '민지',     now() - interval '60 days', now() - interval '1 hour'),
  -- 102 진행 중 펀딩(친구 8명 신고)
  ('00000000-0000-0000-0001-000000000102', 'test-kakao-0102', '서준',     now() - interval '45 days', now() - interval '2 hours'),
  -- 103 목표 도달로 끝남(정정 기간 안, 신고 25건 = 3페이지)
  ('00000000-0000-0000-0001-000000000103', 'test-kakao-0103', '하은',     now() - interval '50 days', now() - interval '3 hours'),
  -- 104 마감 시각이 지나 끝남(목표 미달, 정정 기간 안)
  ('00000000-0000-0000-0001-000000000104', 'test-kakao-0104', '도현',     now() - interval '40 days', now() - interval '4 hours'),
  -- 105 끝난 뒤 "다 받았어요" 확인까지 마침
  ('00000000-0000-0000-0001-000000000105', 'test-kakao-0105', '유나',     now() - interval '35 days', now() - interval '5 hours'),
  -- 106 운영자가 멈춘 펀딩
  ('00000000-0000-0000-0001-000000000106', 'test-kakao-0106', '지안',     now() - interval '30 days', now() - interval '6 hours'),
  -- 107 빈 상태 계정(펀딩 없음, 사진 올리기만 해 봄)
  ('00000000-0000-0000-0001-000000000107', 'test-kakao-0107', '빈계정',   now() - interval '3 days',  now() - interval '30 minutes'),
  -- 108 지난 펀딩 4건(등급 경계 149,999 · 150,000 · 300,000 · 300,001원)
  ('00000000-0000-0000-0001-000000000108', 'test-kakao-0108', '태오',     now() - interval '200 days', now() - interval '7 hours'),
  -- 109 최대 경계(목표 100만 원, 친구 50명 = 인원 상한)
  ('00000000-0000-0000-0001-000000000109', 'test-kakao-0109', '우진',     now() - interval '20 days', now() - interval '8 hours'),
  -- 110 최소 경계(목표 5만 원, 1명, 선물 이름 40자, 별명 20자), 신고 없음
  ('00000000-0000-0000-0001-000000000110', 'test-kakao-0110', '세린',     now() - interval '10 days', now() - interval '9 hours'),
  -- 111 마감 15분 전
  ('00000000-0000-0000-0001-000000000111', 'test-kakao-0111', '예준',     now() - interval '25 days', now() - interval '10 hours'),
  -- 112 마감 시각은 지났지만 아직 주기 작업이 끝내지 않은 펀딩(TC-22 입력)
  ('00000000-0000-0000-0001-000000000112', 'test-kakao-0112', '다온',     now() - interval '25 days', now() - interval '11 hours'),
  -- 115 작성 중 일부만 채움(선물 · 목표만, 받을 곳 · 기준 · 마감 없음)
  ('00000000-0000-0000-0001-000000000115', 'test-kakao-0115', '소율',     now() - interval '5 days',  now() - interval '12 hours');

-- 탈퇴 대기: 회원 행은 이미 지워졌고 funding 데이터 삭제만 남은 상태(개인정보 없음)
INSERT INTO member.pending_deletion (member_id, requested_at, attempt_count, last_failed_at) VALUES
  -- 113 방금 탈퇴(아직 한 번도 재시도 안 함)
  ('00000000-0000-0000-0001-000000000113', now() - interval '10 minutes', 0, NULL),
  -- 114 삭제 실패 12회(지연 알림 기준 DELETION_ALERT_THRESHOLD 12에 닿음)
  ('00000000-0000-0000-0001-000000000114', now() - interval '3 days', 12, now() - interval '1 hour');
