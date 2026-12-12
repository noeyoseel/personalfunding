# 백엔드 구현 결과: member · share (Phase 2 / Step 1)

- 작성일: 2026-12-11
- 담당: 데브-백
- 기준: HighLevel 14.1(스프린트 1 ~ 4), docs/design/api/*.yaml, docs/design/class/*.puml, docs/design/database/*.md,
  test/design-contract/{member,share}/*.spec.ts
- 범위: member 3개, share 8개 API. funding · frontend는 다른 담당 작업이라 건드리지 않음

## 1. 요약

| 서비스 | API 수 | 테스트 | 린트 · 타입 | 마이그레이션 |
|--------|-------|--------|------------|-------------|
| member | 3 (카카오 로그인, 회원 탈퇴, 삭제 재요청 주기 작업) | 104 통과 (DB 연결 시). DB 없이는 100 통과 · 4 건너뜀 | ruff · mypy 통과 | 0001, 2회 실행 확인 |
| share | 8 (문구 2, 공유 기록 1, 미리보기 1, 사진 1, 카드 2, 사진 정리 1) | 128 통과 (DB 연결 시). DB 없이는 123 통과 · 5 건너뜀 | ruff · mypy 통과 | 0001, 2회 실행 확인 |

- 구조: Layered Architecture + DIP. 포트는 application, 구현은 infrastructure, 조립은 bootstrap에서만 함
- 데이터 접근: ORM 없이 psycopg 3 + 명시적 SQL. Alembic은 마이그레이션 실행용으로만 사용(앱 코드에 SQLAlchemy 없음)
- DIP 검사: application · domain의 금지 import, presentation의 infrastructure · bootstrap import, TODO · FIXME · HACK ·
  MOCK_ · SAMPLE_ · FAKE_ 검색 결과 모두 0건

## 2. 행위 계약(it) 분기와 테스트 대조

### 2.1 member (it 18개)

| 계약 파일 | it | 대응 테스트 파일 | 결과 |
|-----------|----|------------------|------|
| 카카오로그인.spec.ts | 10 | test_auth_service.py, test_presentation.py, test_kakao_oauth_gateway.py | 10 모두 대응 |
| 회원탈퇴.spec.ts | 4 | test_withdrawal_service.py, test_presentation.py | 4 모두 대응 (트랜잭션 실패 추가 분기 포함) |
| 탈퇴삭제재요청.spec.ts | 4 | test_deletion_retry_service.py, test_presentation.py | 4 모두 대응 |

### 2.2 share (it 34개)

| 계약 파일 | it | 대응 테스트 | 결과 |
|-----------|----|-------------|------|
| 공유기록저장.spec.ts | 3 | test_presentation.py(공유 기록 호출) + test_message_event_preview_services.py(허용 값 · 거절 · 기록 필드) | 3 모두 대응 |
| 마무리카드저장.spec.ts | 10 | test_photo_and_closing_card_services.py(카드 저장 시나리오) + test_presentation.py(오류 매핑) | 10 모두 대응 |
| 마무리카드조회.spec.ts | 4 | test_photo_and_closing_card_services.py(get_by_invitation) + test_presentation.py(헤더 · 404) | 4 모두 대응 |
| 사진올리기.spec.ts | 6 | test_presentation.py(422 · 413 · 415 · 201) + test_photo_and_closing_card_services.py + test_pillow_image_processor.py | 6 모두 대응 |
| 사진정리.spec.ts | 7 | test_cleanup_service.py(정리 시나리오) + test_domain_rules.py(선별 규칙) | 7 모두 대응 |
| 초대미리보기응답.spec.ts | 4 | test_message_event_preview_services.py(미리보기 시나리오) + test_presentation.py(HTML · 이스케이프 · 기본 카드) | 4 모두 대응 |

- 계약에 없는 추가 분기도 시험함: 초대 토큰 경로 인코딩, 키 500개 단위 나눔, CDN 무효화 실패 시 작업 지속,
  카드 사진 교체 · 제거 시 이전 사진 연결 해제, 내부 토큰이 빈 값일 때 전부 거절

## 3. 실제 기동 확인 결과

기동 방법: `run-backend.py {서비스} --config-dir .`, 로컬 PostgreSQL · LocalStack 사용. 확인 뒤 `--stop`으로 중지함.

### 3.1 member (8081)

| 호출 | 결과 |
|------|------|
| GET /health | 200 UP, no-store |
| 로그인 본문 오류 | 422 VALIDATION_FAILED |
| 허용 목록에 없는 redirectUri | 400 INVALID_REDIRECT_URI |
| DELETE /members/me, 헤더 없음 | 401 UNAUTHORIZED |
| DELETE /members/me, 없는 회원 | 204 (멱등) |
| 삭제 재요청 작업, 토큰 없음 | 401 INTERNAL_TOKEN_INVALID |
| 삭제 대기 1건 + funding 중지 상태에서 작업 호출 | `{"succeeded":0,"failed":1,"remaining":1}`, DB attempt_count=1 확인 |

### 3.2 share (8083)

| 호출 | 결과 |
|------|------|
| 초대 문구 · 인사 문구 조회 | 200, 파일 설정(config/content.json) 내용 반환, 문구마다 고정 한 줄 포함 |
| 헤더 없이 조회 | 401 UNAUTHORIZED |
| 공유 기록 정상 · 허용 밖 값 | 202 (DB에 share_sent 1줄) · 422 INVALID_SHARE_EVENT |
| 미리보기, funding 중지 | 200, 기본 카드, `X-Robots-Tag: noindex, nofollow` |
| 사진 올리기 (EXIF 제작사 정보를 넣은 2000x1000 JPEG) | 201, 1280x640으로 축소. LocalStack S3에서 받아 보니 EXIF 0건, 제작사 문자열 없음 |
| 사진 올리기, 선언 형식 PDF · 내용이 텍스트 | 415 UNSUPPORTED_MEDIA_TYPE · 422 UNSUPPORTED_PHOTO |
| 카드 저장, funding 중지 | 503 FUNDING_UNAVAILABLE |
| 정리 작업, 토큰 없음 · funding 중지 | 401 · 200 `skipped:true` (아무것도 지우지 않음) |
| funding 대역(임시 스크립트, 8082) 가동 후 카드 저장 | 200, 문구 · extraLine("모인 만큼에 맞는 선물로 바꿨어요") · surveyUrl 반환 |
| 다른 회원이 같은 펀딩에 카드 저장 | 403 FORBIDDEN |
| 초대 토큰으로 카드 조회 | 200, `X-Robots-Tag: noindex`. DB에는 토큰 원문 없이 해시만 저장 |
| 미리보기, funding 대역 가동 | og:title=선물 이름 |
| 정리 작업, 대역이 "펀딩 없음 · 참조 없음" 응답 | 1차: 카드 1건 삭제, 사진은 24시간 유예로 유지. 사진 업로드 시각을 30시간 전으로 바꾼 뒤 2차: 사진 1장 삭제, S3 객체도 404 |

- 확인용 데이터(사진 · 카드 · 측정 기록 행, S3 객체)는 확인 뒤 삭제함. funding 대역은 임시 스크립트이며 종료함

## 4. 검증하지 못한 항목

| 항목 | 이유 | 다음 확인 시점 |
|------|------|---------------|
| 카카오 로그인 정상 흐름 · 실제 연결 끊기 | 카카오 키 미설정(EXT-01). 실제 카카오 API를 부르지 않음. 어댑터는 가짜 HTTP 응답으로만 시험 | 키 발급 뒤 |
| member ↔ funding, share ↔ funding 실제 연동 | funding 구현이 같은 시기에 진행 중. share는 임시 대역으로만 확인, member는 funding 중지 상태 동작만 확인 | funding 완료 뒤 통합 시험(Phase 3) |
| SSM Parameter Store 문구 읽기(운영 경로) | 자격 증명 없음. 가짜 클라이언트로 캐시 동작만 시험 | AWS 구축 뒤 |
| CloudFront 무효화 · 실제 S3 · KMS | 자격 증명 없음. 로컬은 LocalStack S3 사용, CDN은 기록만 하는 대체 구현 | AWS 구축 뒤 |
| 실제 아이폰 HEIC 사진 | 시험은 pillow-heif로 만든 HEIC만 사용 | 실제 기기 사진으로 확인 필요 |
| Gateway의 JWT 검증 · 요청 횟수 제한 · 본문 크기 제한 | Gateway는 서비스 범위 밖. 서비스는 `X-Member-Id` 헤더를 신뢰함 | 물리 설계 · 배포 단계 |
| 사진 처리 10초 제한의 실제 중단 | 제한 시간이 지나면 요청은 실패 처리되지만 작업 스레드는 스스로 끝날 때까지 돎(Pillow는 강제 중단 불가). 화소 수 상한 4천만으로 함께 방어 | 부하 시험 때 |

## 5. 설계와 다르게 한 부분 (조용히 고치지 않고 기록함)

| # | 내용 | 이유 | 영향 |
|---|------|------|------|
| 1 | member DeletionRetryService에 UnitOfWorkPort 추가 | 대기 행 잠금(FOR UPDATE SKIP LOCKED)을 처리 끝까지 유지해야 함. 클래스 설계서에는 없음 | 클래스 설계서 member.puml 갱신 필요 |
| 2 | share PhotoCleanupService에 UnitOfWorkPort 추가 | 위와 같은 이유(사진 행 잠금) | share.puml 갱신 필요 |
| 3 | `member/.run/member.run.xml`의 DELETION_ALERT_THRESHOLD 10 → 12 | 설계값이 12 | 없음 |
| 4 | `share/.run/share.run.xml`의 PHOTO_MAX_LONG_EDGE 2048 → 1280 | 설계서와 DB 제약(width · height 1280 이하)이 1280 | 2048이면 저장 시 제약 위반 |
| 5 | share 정리 묶음 크기는 설정값(CLEANUP_BATCH_SIZE=100) 사용. 설계 문구는 500건 | 하드코딩 금지, 설정값을 따름 | 운영 값은 배포 때 정함 |
| 6 | 설정 추가(기본값 있음): DB_POOL_MIN_SIZE · MAX_SIZE · TIMEOUT_SECONDS, PHOTO_MAX_PIXELS(4천만), PHOTO_PROCESS_WORKERS(2) | 연결 풀 상한, 화소 수 방어, 동시 처리 건수가 필요 | .run 파일에는 넣지 않음(기본값 사용) |
| 7 | 문구 설정 구현을 APP_ENV로 선택: local · ci · test는 파일, 그 밖은 SSM | 운영 설정은 SSM, 로컬은 SSM 없이 동작해야 함 | 환경 이름 규칙 공유 필요 |
| 8 | 사진 저장소(S3) 실패는 StorageError로 올라가 500으로 응답 | API 설계서에 저장소 실패 응답 코드가 없음 | 필요하면 503 추가 검토 |
| 9 | 마이그레이션에 권한(GRANT) 미포함 | 설계서상 운영 계정 생성 뒤 인프라 코드가 실행. 로컬은 서비스 계정이 스키마 소유자 | 인프라 코드에 포함 필요 |
| 10 | 카드 조회에서 인사 문구가 설정에서 사라졌으면 404로 처리 | 빈 문구 카드를 보이는 것보다 카드 영역을 숨기는 것이 안전 | 문구 ID는 삭제하지 말고 추가만 해야 함 |
| 11 | share 마무리 카드 응답은 항상 surveyUrl 포함 | 설계서 ClosingCardResponse 필수 필드 | 없음 |
| 12 | 접근 로그와 로그 필터가 초대 토큰(경로)과 내부 토큰 값을 가림 | NFR-11, 초대 토큰은 링크를 아는 누구나 쓸 수 있는 값 | 없음 |

## 6. 확인이 필요한 항목

| # | 항목 | 현재 상태 |
|---|------|----------|
| 1 | share/config/content.json의 surveyUrl | 자리표시 주소(`https://forms.example.com/wishmoa-friend-survey`). 실제 설문지 주소 필요 |
| 2 | 초대 · 인사 문구 문안 | 프로토타입 시안 문구를 그대로 옮김. 서비스 기획자 최종 확인 필요(고마워 3개, 초대 3개 + 대신 알리기 1개) |
| 3 | 미리보기 기본 이미지 | `defaults/og-default.png`가 사진 저장소(CDN)에 올라가 있어야 함. 로컬 LocalStack에는 아직 없음 |
| 4 | funding 내부 API 계약 | share는 `public-summary`(펀딩 ID · 초대 토큰 두 경로)와 `photo-key-status`를 funding-api.yaml대로 호출. funding 구현이 같은 응답을 주는지 통합 시험 필요 |
| 5 | 클래스 설계서 갱신 | 5절 1 · 2번(UnitOfWorkPort 추가) 반영 여부 |
| 6 | 공유 기록은 펀딩 소유 확인을 하지 않음(설계대로) | 남용 방지는 Gateway 요청 횟수 제한에 의존 |

## 7. 산출물 위치

| 구분 | 경로 |
|------|------|
| member 코드 · 테스트 | member/app, member/tests, member/alembic |
| share 코드 · 테스트 | share/app, share/tests, share/alembic, share/config/content.json |
| 의존성 변경 | member/pyproject.toml(alembic extra), share/pyproject.toml(pillow-heif, python-multipart, alembic extra) |
| 이 문서 | docs/develop/backend-result-member-share.md |
