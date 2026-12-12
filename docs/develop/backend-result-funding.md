# funding 서비스 백엔드 구현 결과

- 작성: 데브-백 (2026-12-11)
- 기준: docs/develop/dev-plan.md, docs/design/api/funding-api.yaml, docs/design/class/funding.puml
- 범위: funding 서비스 API 30개(주인공 13 · 친구 7 · 내부 10).  
  명세(funding-api.yaml)의 operation은 31개이며, 그중 FUND-080 주인공 몫 채우기(`putOwnerContribution`)는 범위 밖이라 구현하지 않음

## 1. 결과 요약

| 항목 | 결과 |
|------|------|
| 구현 API | 30 / 30 (명세 31개 중 `putOwnerContribution` 제외). 위임 지시문의 "31개 + 제외 1개"와 달리 명세 전체가 31개임 |
| 명세 대조 | 시험이 명세 경로 31개와 구현 경로를 비교해 차이가 owner-contribution 1개뿐임을 확인함 |
| 단위 시험 | 140건 통과 (가짜 포트 주입, 기본 실행) |
| SQL 통합 시험 | 4건 통과 (`pytest -m integration`, 로컬 PostgreSQL, 연속 3회 통과) |
| 계약 분기 대응 | 94 / 94 (test/design-contract/funding, FUND-080 6건 제외) |
| 코드 범위 | app 전체 92% (bootstrap · SQL 어댑터는 통합 시험과 실제 기동으로 확인) |
| 정적 검사 | ruff 통과, mypy 통과(40개 파일), 금지 import 0건, TODO · FIXME · HACK 0건 |
| 마이그레이션 | alembic 0001 적용, 두 번째 실행은 변경 없이 성공 |
| 실제 기동 | run-backend.py로 8082 기동, 실제 PostgreSQL · KMS · SSM(LocalStack) 호출 성공 |

## 2. 구현 API 목록(30개)

| 번호 | 방식 | 경로 | operationId | 서비스 메서드 |
|------|------|------|-------------|---------------|
| 1 | POST | `/api/v1/fundings` | createFunding | FundingService.create_funding |
| 2 | GET | `/api/v1/fundings/{id}` | getOwnerFunding | FundingQueryService.get_owner_funding |
| 3 | PATCH | `/api/v1/fundings/{id}/gift` | updateGift | FundingService.update_gift |
| 4 | GET | `/api/v1/fundings/{id}/burden-estimate` | getBurdenEstimate | FundingService.estimate_burden |
| 5 | PATCH | `/api/v1/fundings/{id}/target` | updateTarget | FundingService.update_target |
| 6 | PUT | `/api/v1/fundings/{id}/receiver` | saveReceiver | ReceiverService.save_receiver |
| 7 | PATCH | `/api/v1/fundings/{id}/rules` | updateRules | FundingService.update_rules |
| 8 | PATCH | `/api/v1/fundings/{id}/deadline` | updateDeadline | FundingService.update_deadline |
| 9 | POST | `/api/v1/fundings/{id}/open` | openFunding | FundingService.open_funding |
| 10 | GET | `/api/v1/fundings/{id}/reports` | listFundingReports | CorrectionService.list_reports |
| 11 | POST | `/api/v1/fundings/{id}/reports/{reportId}/corrections` | createReportCorrection | CorrectionService.create_correction |
| 12 | POST | `/api/v1/fundings/{id}/manual-deposits` | createManualDeposit | CorrectionService.create_manual_deposit |
| 13 | POST | `/api/v1/fundings/{id}/receipt-confirmation` | confirmReceipt | CorrectionService.confirm_receipt |
| 14 | GET | `/api/v1/invitations/{token}` | getInvitationSummary | InvitationService.get_summary |
| 15 | POST | `/api/v1/invitations/{token}/amount-check` | checkContributionAmount | InvitationService.check_amount |
| 16 | GET | `/api/v1/invitations/{token}/receiver` | getInvitationReceiver | ReceiverService.reveal_receiver |
| 17 | POST | `/api/v1/invitations/{token}/reports` | createReport | ParticipationService.create_report |
| 18 | GET | `/api/v1/invitations/{token}/reports/{reportId}` | getMyReport | ParticipationService.get_my_report |
| 19 | PATCH | `/api/v1/invitations/{token}/reports/{reportId}` | updateMyReport | ParticipationService.update_my_report |
| 20 | POST | `/api/v1/invitations/{token}/events` | recordInvitationEvent | InvitationService.record_event |
| 21 | GET | `/internal/v1/fundings/active` | getActiveFunding | FundingQueryService.get_active_funding |
| 22 | GET | `/internal/v1/fundings/invitations/{token}/public-summary` | getPublicSummaryByInviteToken | FundingQueryService.get_public_summary_by_invite_token |
| 23 | GET | `/internal/v1/fundings/{id}/public-summary` | getPublicSummaryByFundingId | FundingQueryService.get_public_summary_by_funding_id |
| 24 | POST | `/internal/v1/fundings/photo-key-status` | getPhotoKeyStatus | FundingQueryService.get_photo_key_status |
| 25 | POST | `/internal/v1/fundings/member-deletions` | deleteMemberFundings | FundingRetentionService.delete_member_fundings |
| 26 | POST | `/internal/v1/fundings/{id}/pause` | pauseFunding | FundingService.pause |
| 27 | POST | `/internal/v1/fundings/{id}/resume` | resumeFunding | FundingService.resume |
| 28 | POST | `/internal/v1/fundings/jobs/close-expired` | closeExpiredFundings | FundingJobService.close_expired |
| 29 | POST | `/internal/v1/fundings/jobs/purge-receivers` | purgeExpiredReceivers | FundingJobService.purge_receivers |
| 30 | POST | `/internal/v1/fundings/jobs/purge-expired` | purgeExpiredFundings | FundingRetentionService.purge_expired |

## 3. 패키지 구조

```text
funding/
  alembic.ini
  alembic/env.py, alembic/versions/0001_create_funding_schema.py
  app/
    bootstrap.py                  # 설정 로딩 · 구현체 생성 · 서비스 조립(여기서만 구현체 생성)
    domain/                       # 표준 라이브러리만 사용
      model.py  funding_rules.py  participation_rules.py  receiver_rules.py
    application/
      models.py  ports.py  support.py  funding_services.py
      funding_service.py  funding_query_service.py  invitation_service.py  participation_service.py
      correction_service.py  receiver_service.py  funding_job_service.py  funding_retention_service.py
    infrastructure/
      settings.py  logging_setup.py  system_clock.py  secure_token_generator.py  hmac_edit_token_signer.py
      key_management_cipher.py  config_store_policy_config.py  sql_unit_of_work.py
      sql_funding_repository.py  sql_report_repository.py  sql_receiver_repository.py
      sql_activity_log_repository.py
    presentation/
      api.py  errors.py  security.py  funding_api.py  invitation_api.py  internal_api.py
  tests/
    fakes.py  conftest.py  contract_index.py
    test_domain_rules.py  test_funding_write_api.py  test_owner_read_correction_api.py
    test_invitation_api.py  test_participation_api.py  test_internal_api.py
    test_infrastructure_units.py  test_health.py  test_sql_integration.py
```

- 스켈레톤의 `application/services.py`는 서비스별 파일로 나누며 삭제함  
- `application/support.py`(공통 변환 · 주소 · 기록 도구), `application/funding_services.py`(서비스 묶음),  
  `infrastructure/sql_unit_of_work.py`의 `translate_db_errors`는 package-structure.md에 없는 보조 파일 · 도구임  

## 4. 시험 구성과 실행 결과

| 파일 | 건수 | 내용 |
|------|------|------|
| test_domain_rules.py | 21 | 등급 경계, 부담액 반올림, 마감 경계(한국 시간), 개설 한도, 금액 확인, 가림값 |
| test_funding_write_api.py | 30 | 만들기 · 선물 · 목표 · 기준 · 마감 · 받을 곳 · 열기 |
| test_owner_read_correction_api.py | 19 | 주인공 화면, 정정, 입금 더하기, 다 받았어요 |
| test_invitation_api.py | 13 | 친구 요약(금지 필드 없음), 금액 확인, 받을 곳 공개, 이벤트 |
| test_participation_api.py | 26 | 신고, 멱등 재전송, 목표 도달 종료, 커밋 실패 503, 내 신고 보기 · 고치기 |
| test_internal_api.py | 19 | 내부 토큰, 공개 요약, 사진 키, 탈퇴 삭제, 멈춤 · 되돌리기, 주기 작업 |
| test_infrastructure_units.py | 7 | 수정 토큰, 로그 가림, 봉투 암호화 왕복 · 변조, 정책 읽기 · 캐시 · 대체값 |
| test_health.py | 5 | 헬스체크, 401, 422 입력 비노출, 500 내부 비노출, 명세 경로 대조 |
| test_sql_integration.py | 4 | 실제 PostgreSQL 전 흐름, 동시 신고 20건 + 목표 도달 경쟁, 유일 제약, 배치 SQL |

실행 명령(funding 폴더에서):  
- `.venv/Scripts/python.exe -m pytest tests` (기본 140건, 통합 제외)  
- `DB_DSN=... DB_SCHEMA=funding .venv/Scripts/python.exe -m pytest tests -m integration` (4건)  
- `.venv/Scripts/python.exe -m tests.contract_index` (계약 대응 누락 검사, 누락이 있으면 종료 코드 1)  

## 5. 계약 분기 대응표(94개)

시험 docstring의 `계약: 파일이름#번호` 표시를 `tests/contract_index.py`가 읽어 만든 표임. 번호는 각 spec 파일 안의 `it` 순서임.  
시험 이름은 `test_` 접두 없이 표시하며 파일은 4장의 이름으로 찾음.  

| 계약 | it 제목(앞부분) | 시험 |
|------|-----------------|------|
| 공개요약조회#1 | 없음 · 작성 중 · 정리됨 시 404 FUNDING_NOT… | public_summary_by_token_not_found |
| 공개요약조회#2 | 멈춤 시 상태 PAUSED만 담고 선물 정보는 비운 200 … | public_summary_paused_has_status_only |
| 공개요약조회#3 | 진행 중 · 종료 시 공개 요약(선물 이름 · 사진 키 · … | public_summary_open_and_closed |
| 공개요약조회#4 | 없음 · 작성 중 · 정리됨 시 404 FUNDING_NOT… | public_summary_by_funding_id |
| 공개요약조회#5 | 있음 시 1과 같은 규칙의 공개 요약과 200 반환 | public_summary_by_funding_id |
| 공개요약조회#6 | 펀딩 ID 목록이 있음 옵션 활성화 시 사진 키별 결과와 펀… | photo_key_status |
| 다받았어요#1 | 주인공 아님 시 404 FUNDING_NOT_FOUND 반환 | receipt_not_owner |
| 다받았어요#2 | 이미 확인함(두 번 누름) 시 기존 확인 결과와 200 반환 | receipt_confirmed_twice_is_idempotent |
| 다받았어요#3 | 종료 전 시 409 FUNDING_NOT_CLOSED 반환 | receipt_before_close_is_409 |
| 다받았어요#4 | 정정 기간 끝남 시 409 CORRECTION_CLOSED … | receipt_after_correction_period_is_409 |
| 다받았어요#5 | 확인 가능 시 받을 곳 삭제와 receiverDeleted … | receipt_confirmed_deletes_receiver |
| 마감일괄종료#1 | 종료된 펀딩 있음 옵션 활성화 시 마감 지난 펀딩을 종료하고… | close_expired_closes_past_deadline |
| 마감일괄종료#2 | 종료된 펀딩마다 측정 기록 반복 시나리오 시 시드한 마감 지… | close_expired_counts_all_with_small_batches |
| 받을곳저장#1 | 주인공 아님 · 작성 중 아님 시 404 FUNDING_NO… | receiver_not_owner_or_not_draft |
| 받을곳저장#2 | 작성 중 펀딩의 주인공 시 받을 곳 검증을 거쳐 200 또는… | receiver_draft_owner_gets_validation_then_ok |
| 받을곳저장#3 | 형식 오류 또는 직접 확인 없음 시 422 INVALID_L… | receiver_format_errors |
| 받을곳저장#4 | 통과 시 종류 · 가림값과 200 반환 (no-store) | receiver_saved_encrypted_with_mask |
| 받을곳조회#1 | 없음 · 작성 중 · 멈춤 · 정리됨(구분하지 않음) 시 4… | receiver_unavailable |
| 받을곳조회#2 | 종료 · 마감 시각 지남 시 받을 곳 값 없이 409 FUN… | receiver_closed_has_no_value |
| 받을곳조회#3 | 인원 상한 도달 시 409 PARTICIPANT_LIMIT … | receiver_participant_limit |
| 받을곳조회#4 | 공개 가능 시 받을 곳 평문 · 안내 코드와 200 반환 (… | receiver_revealed_link_and_account |
| 보관기한정리#1 | 삭제된 펀딩마다 측정 기록 반복 시나리오 시 삭제 건수 de… | purge_receivers_deletes_due_ones |
| 보관기한정리#2 | 대상 있음 옵션 활성화 시 신고 기록 삭제 · 펀딩 PURG… | purge_expired_clears_personal_values |
| 보냈어요신고#1 | 펀딩 없음 · 작성 중 · 멈춤 · 정리됨 시 404 FUN… | report_unavailable_funding |
| 보냈어요신고#2 | 종료 · 마감 시각 지남 시 같은 신고 ID 조회를 거쳐 2… | report_after_close_checks_same_id_first |
| 보냈어요신고#3 | 같은 신고 ID가 종료 전에 이미 저장됨(재전송) 시 기존 … | report_resend_after_close_keeps_saved_result |
| 보냈어요신고#4 | 새 신고 시 저장하지 않고 409 FUNDING_CLOSED… | report_new_after_close_is_409_and_not_saved |
| 보냈어요신고#5 | 진행 중 + 마감 전 시 같은 신고 ID 조회를 거쳐 200… | report_open_funding_checks_existing_then_creates |
| 보냈어요신고#6 | 같은 신고 ID 있음(두 번 누름 · 재전송) 시 합계를 두… | report_same_id_twice_returns_same_token_without_double_count |
| 보냈어요신고#7 | 새 신고 시 신고 검증을 거쳐 201 · 409 · 422 … | report_new_goes_through_validation |
| 보냈어요신고#8 | 검증 실패 시 422 NICKNAME_REQUIRED · I… | report_validation_failures |
| 보냈어요신고#9 | 통과 시 신고 저장 · 합계 갱신 후 커밋 결과에 따라 20… | report_saved_and_total_updated |
| 보냈어요신고#10 | 목표 도달 옵션 활성화 시 펀딩 종료와 closed true… | report_reaching_goal_closes_funding |
| 보냈어요신고#11 | 커밋 실패 시 503 SAVE_FAILED 반환 | report_commit_failure_is_503_and_rolled_back |
| 보냈어요신고#12 | 커밋 성공 시 신고 ID · 수정 토큰 · 축하 인원 · 종… | report_success_body_no_store |
| 선물정보저장#1 | 진행 중 펀딩 있음 · 1년 안에 이미 엶 시 409 상태 … | create_blocked_by_active_or_yearly_limit |
| 선물정보저장#2 | 작성 중 초안 있음(다시 들어옴) 시 기존 초안과 200 반환 | create_returns_existing_draft_with_200 |
| 선물정보저장#3 | 새 초안 시 DRAFT 펀딩 생성과 201 반환 | create_new_draft_with_201 |
| 선물정보저장#4 | 없음 · 주인공 아님 시 404 FUNDING_NOT_FOU… | gift_not_found_for_unknown_or_other_owner |
| 선물정보저장#5 | DRAFT 아님(연 뒤) 시 409 FUNDING_ALREA… | gift_after_open_is_409 |
| 선물정보저장#6 | 사진 키 · 쇼핑몰 주소 모두 없음 시 422 GIFT_SO… | gift_requires_photo_or_url |
| 선물정보저장#7 | 통과 시 선물 정보와 목표 금액 기본값(= 선물 가격) 20… | gift_saved_with_default_target |
| 선물정보저장#8 | 주인공이 목표 · 인원을 넣으면 1인당 원래 값 · 표시값 … | burden_estimate_returns_raw_display_and_guide |
| 선물정보저장#9 | 주인공 아님 · DRAFT 아님 시 404 FUNDING_N… | target_not_owner_or_not_draft |
| 선물정보저장#10 | 범위 위반 시 422 TARGET_OUT_OF_RANGE 반환 | target_out_of_range |
| 선물정보저장#11 | 통과 시 목표 금액 · 한도와 200 반환 | target_saved_with_limits |
| 신고수정#1 | 토큰 불일치 시 403 EDIT_TOKEN_MISMATCH … | get_my_report_token_mismatch |
| 신고수정#2 | 신고 없음 · 볼 수 없는 펀딩(없음 · 작성 중 · 멈춤 … | get_my_report_not_found_or_unavailable |
| 신고수정#3 | 내 신고 시 별명 · 금액 · 수정 가능 여부와 200 반환… | get_my_report_ok |
| 신고수정#4 | 토큰 불일치 시 403 EDIT_TOKEN_MISMATCH … | update_my_report_token_mismatch |
| 신고수정#5 | 토큰 일치 시 펀딩 행 잠금 후 200 · 404 · 409… | update_my_report_branches |
| 신고수정#6 | 신고 없음 · 볼 수 없는 펀딩 시 404 REPORT_NO… | update_my_report_not_found_or_unavailable |
| 신고수정#7 | 종료 · 마감 시각 지남 시 409 FUNDING_CLOSE… | update_my_report_after_close_is_409 |
| 신고수정#8 | 수정 횟수 상한 도달 시 409 EDIT_LIMIT_REAC… | update_my_report_edit_limit |
| 신고수정#9 | 진행 중 시 새 값 검증을 거쳐 200 또는 422 반환 | update_my_report_validates_new_values |
| 신고수정#10 | 검증 실패 시 422 NICKNAME_REQUIRED 또는 … | update_my_report_validation_codes |
| 신고수정#11 | 통과 시 신고 변경 · 합계 재계산 후 신고 ID · 종료 … | update_my_report_recalculates_total |
| 신고수정#12 | 목표 도달 옵션 활성화 시 펀딩 종료와 closed true… | update_my_report_reaching_goal_closes |
| 정정#1 | 없음 · 주인공 아님 시 404 FUNDING_NOT_FOU… | report_list_not_found |
| 정정#2 | 종료 전 시 409 FUNDING_NOT_CLOSED 반환 | report_list_requires_closed |
| 정정#3 | 종료됨 시 종류별 신고 목록 · 합계 · 모인 % · 정정 … | report_list_ok |
| 정정#4 | 없음 · 주인공 아님 · 신고 없음 시 404 FUNDING… | correction_not_found |
| 정정#5 | 종료 전 · 정정 기간 끝남 · "다 받았어요" 뒤 시 40… | correction_blocked_when_not_closed_expired_or_confirmed |
| 정정#6 | 정정 가능 시 바뀐 신고 · 합계 · 모인 % · 기준과 2… | correction_amount_fix_and_unconfirmed |
| 정정#7 | 없음 · 주인공 아님 시 404 FUNDING_NOT_FOU… | manual_deposit_not_found |
| 정정#8 | 종료 전 · 정정 기간 끝남 · "다 받았어요" 뒤 시 40… | manual_deposit_blocked |
| 정정#9 | 정정 가능 시 종류 MANUAL 신고 추가와 합계 · 모인 … | manual_deposit_created |
| 주인공화면조회#1 | 회원 ID로 조회하면 이동 대상(fundingId · sta… | active_funding_route |
| 주인공화면조회#2 | 없음 · 주인공 아님 시 404 FUNDING_NOT_FOU… | owner_view_not_found_for_unknown_or_other |
| 주인공화면조회#3 | 주인공 시 주인공용 화면 값과 200 반환 (no-store) | owner_view_fields_and_uncapped_percent |
| 처리기준마감저장#1 | 주인공 아님 · 작성 중 아님 시 404 FUNDING_NO… | rules_and_deadline_not_owner_or_not_draft |
| 처리기준마감저장#2 | 통과 시 두 기준 값과 200 반환 | rules_saved |
| 처리기준마감저장#3 | 생일이 지남 · 30일 넘게 남음 · 마감이 지금보다 앞 ·… | deadline_rule_violations |
| 처리기준마감저장#4 | 통과 시 생일 날짜 · 마감 시각(UTC)과 200 반환 | deadline_saved_in_utc |
| 친구용요약조회#1 | 없음 · 작성 중 · 멈춤 · 정리됨 시 404 FUNDIN… | summary_unavailable_for_missing_draft_paused_purged |
| 친구용요약조회#2 | 진행 중 · 종료 시 친구용 요약(목표 · 가격 · % 없음… | summary_has_no_target_price_or_percent |
| 친구용요약조회#3 | 진행 중 아님 시 409 FUNDING_CLOSED 반환 | amount_check_requires_open |
| 친구용요약조회#4 | 금액이 공개 범위 밖(1원 미만 · 공통 상한 초과) 시 4… | amount_check_range |
| 친구용요약조회#5 | 진행 중 시 확인 필요 여부 한 비트만 담아 200 반환 (… | amount_check_returns_single_bit |
| 친구용요약조회#6 | 펀딩 있음 옵션 활성화 시 측정 기록 후 202 반환 (없는… | event_always_202_even_for_unknown_funding |
| 탈퇴삭제#1 | 펀딩 없음(이미 삭제됨 · 만든 적 없음) 시 빈 목록 · … | member_deletion_without_fundings_is_empty |
| 탈퇴삭제#2 | 펀딩 있음 시 받을 곳 · 신고 · 펀딩 삭제 후 삭제한 펀… | member_deletion_removes_everything |
| 펀딩멈춤#1 | 없음 시 404 FUNDING_NOT_FOUND 반환 | pause_unknown_is_404 |
| 펀딩멈춤#2 | 이미 멈춤 시 기존 결과(PAUSED)와 200 반환 | pause_twice_is_idempotent |
| 펀딩멈춤#3 | 진행 중 아님(작성 중 · 종료 · 정리됨) 시 409 FU… | pause_requires_open |
| 펀딩멈춤#4 | 진행 중 시 상태 PAUSED 전환 · 받을 곳 숨김과 20… | pause_hides_receiver_and_records_reason_only |
| 펀딩멈춤#5 | 되돌릴 수 없음(멈춤 아님 · 마감 지남) 시 409 FUN… | resume_blocked |
| 펀딩멈춤#6 | 되돌릴 수 있음 시 상태 OPEN 복귀와 200 반환 | resume_restores_open_and_receiver |
| 펀딩열기#1 | 주인공 아님 시 404 FUNDING_NOT_FOUND 반환 | open_not_owner_is_404 |
| 펀딩열기#2 | 이미 진행 중(열기를 두 번 누름) 시 기존 열기 결과와 2… | open_twice_returns_existing_result |
| 펀딩열기#3 | 작성 중 시 받을 곳 · 다섯 가지 내용 재검사와 개설 한도… | open_runs_recheck_and_limit |
| 펀딩열기#4 | 빠진 항목 있음 · 목표 범위 위반 시 422 MISSING… | open_missing_items_and_target_range |
| 펀딩열기#5 | 진행 중 펀딩 있음 · 1년 안에 이미 엶 · 마감 시각 지… | open_blocked_states_are_409 |
| 펀딩열기#6 | 열 수 있음 시 상태 OPEN · 초대 토큰 · 등급과 20… | open_success_sets_token_grade_and_log |

## 6. 실제 실행 검증(증거)

실행: `run-backend.py funding`(8082), 환경변수 INTERNAL_TOKEN · EDIT_TOKEN_SECRET은 셸에서만 시험용 값으로 지정함(파일에 쓰지 않음).  
정책값은 LocalStack SSM, 받을 곳 암호화는 LocalStack KMS, 저장은 로컬 PostgreSQL(docker compose)을 사용함.  

| 호출 | 헤더 | 결과 |
|------|------|------|
| GET /health | 없음 | 200 `{"status":"UP"}`, cache-control no-store |
| POST /api/v1/fundings | X-Member-Id | 201 DRAFT, 같은 요청 재호출 200(기존 초안) |
| PATCH gift · target · rules · deadline, PUT receiver | X-Member-Id | 모두 200, 주인공 화면에 가림값 `신한 ****5678` |
| POST /api/v1/fundings/{id}/open | X-Member-Id | 200 OPEN, 초대 토큰 32자, 등급 NORMAL |
| GET /api/v1/invitations/{token} | 없음 | 200, x-robots-tag noindex, cache-control no-store, 목표 · 가격 · % 필드 없음 |
| GET /api/v1/invitations/{token}/receiver | 없음 | 200, KMS 복호화한 계좌 평문과 안내 코드 |
| POST /api/v1/invitations/{token}/reports | 없음 | 201, 주인공 화면에 합계 30000 · 30% · 응원자 1명 |
| GET /internal/v1/fundings/active | 토큰 없음 / X-Internal-Token | 401 INTERNAL_TOKEN_INVALID / 200 |
| POST /internal/v1/fundings/member-deletions | X-Internal-Token | 200, 시험으로 만든 펀딩 삭제(DB 0건 확인) |

- 기동 로그에서 Traceback · Logging error 0건. 수정 전에는 로그 가림 필터가 uvicorn 접근 로그와 충돌해  
  Logging error가 났으며, 인자 구조를 유지하도록 고치고 시험을 추가한 뒤 재확인함  
- 서비스는 `run-backend.py --stop funding`으로 중지함  

## 6.1 마이그레이션

- `alembic upgrade head`를 두 번 실행해 첫 실행은 0001 적용, 두 번째 실행은 변경 없이 성공함  
- 테이블 5개(funding · report · report_correction · receiver · activity_log)와 alembic_version 생성을 확인함  
- DDL은 docs/design/database/funding-schema.md를 `op.execute` 문장으로 옮김. 아래 두 가지가 다름  
  - `CREATE SCHEMA` 문은 뺌. 서비스 계정에 데이터베이스 생성 권한이 없어 실패하므로 스키마는 DevOps 선행 조건임  
  - `report.first_amount` 컬럼 설명에서 "친구용 모인 % 계산 전용" 문구를 D-04에 맞게 바꿈(설명 문구만 변경)  
- alembic · SQLAlchemy는 `pip install -e .[migration]` 선택 설치이며 앱 코드는 SQLAlchemy를 쓰지 않음  

## 7. 미검증 · 부분 검증 외부 연동

| 연동 | 상태 |
|------|------|
| EXT-03 KMS | LocalStack에서 실제 호출 성공. 실제 AWS KMS · 키 정책 · 암호화 문맥 권한은 미검증 |
| EXT-06 SSM | LocalStack 호출 성공. 시드 6개 값만 확인, 나머지 7개는 대체값. 실제 AWS 미검증 |
| EXT-08 PostgreSQL | 로컬 docker compose만. RDS 접속 · 풀 크기 · 장애 복구 미검증 |
| EXT-04 S3 · EXT-05 CloudFront | funding은 주소 접두(PHOTO_BASE_URL)로 사진 주소만 만듦. 호출 없음 |
| EXT-07 Secrets Manager | 사용하지 않음(비밀값은 환경변수 주입). 연동 미검증 |
| EXT-09 Gateway(인가자 · 요청 횟수 제한) | 미검증. X-Member-Id는 Gateway가 검증해 붙이는 값이라는 가정으로 UUID 형식만 확인함 |
| 부하 · 장시간 동시성 | 스레드 10개 동시 신고 시험만 수행. 부하 시험 미실시 |

## 8. 설계 대비 차이 · 남은 이슈 · 확인 필요

설계를 고치지 않고 구현을 설계에 맞췄으며, 설계 문서와 어긋나거나 비어 있던 곳은 아래와 같이 처리함.  

1. 정책값 7개가 설정 저장소에 없음(LocalStack 시드는 6개뿐)  
   - 없는 키: active_funding_limit, birthday_interval_days, birthday_max_days, participant_limit, correction_days,  
     receiver_delete_days, report_retention_days  
   - 처리: 환경변수 `POLICY_DEFAULT_*`로 바꿀 수 있는 대체값(1 · 365 · 30 · 50 · 7 · 7 · 365)을 씀  
   - 요청: docker/localstack/init/01-seed.sh에 7개 시드 추가(funding 밖 파일이라 직접 고치지 않음),  
     보관 기간(report_retention_days)은 설계에 "1년 이내"뿐이라 담당자 확정 필요  
2. 루트 `.env.example`에 새 환경변수 등록 요청(funding 밖 파일이라 직접 고치지 않음)  
   - `POLICY_DEFAULT_ACTIVE_FUNDING_LIMIT`, `POLICY_DEFAULT_BIRTHDAY_INTERVAL_DAYS`,  
     `POLICY_DEFAULT_BIRTHDAY_MAX_DAYS`, `POLICY_DEFAULT_PARTICIPANT_LIMIT`, `POLICY_DEFAULT_CORRECTION_DAYS`,  
     `POLICY_DEFAULT_RECEIVER_DELETE_DAYS`, `POLICY_DEFAULT_REPORT_RETENTION_DAYS`  
   - `DB_POOL_MIN_SIZE`, `DB_POOL_MAX_SIZE`, `DB_POOL_TIMEOUT_SECONDS`(모두 선택, 코드에 기본값 있음)  
3. 송금 링크 허용 도메인 목록이 설계에 없음. 지금은 https 형식 + 공백 없음 + 2048자 이하만 검사함  
   - 허용 도메인 목록이 확정되면 `receiver_rules.validate_receiver`와 설정으로 추가 필요  
4. 받을 곳 저장 시퀀스의 200 응답 설명에 yaml에 없는 `deleted:false`가 있음. yaml(type · maskedValue)을 따름  
5. API 명세에 없는 오류 코드 `INTERNAL_ERROR`(500)를 예기치 못한 오류용으로 둠. 명세 보강 필요  
6. 오류 응답 `message`는 개발 확인용 한국어 문구이며 화면은 `code`로 문구를 고르는 전제임  
7. 운영자 되돌리기 때 받을 곳이 이미 삭제 기한으로 지워졌다면 펀딩만 OPEN이 되고 받을 곳이 없음  
   (친구는 FUNDING_CLOSED를 받음). 되돌리기 전 받을 곳 재입력 절차나 되돌리기 거절 조건을 설계에서 정해야 함  
8. 마지막 생일 펀딩 개설일은 회원의 펀딩 행에서 계산함. 정리(PURGED)되면 회원 ID가 비워져 한도 기록이 사라지나  
   보관 기간(365일)과 개설 간격(365일)이 같아 현재는 영향이 없음. 두 값을 바꾸면 다시 검토 필요  
9. 수정 토큰은 신고 ID의 HMAC이라 비밀값(EDIT_TOKEN_SECRET)을 바꾸면 이미 나눠 준 토큰이 모두 무효가 됨  
10. 측정 기록(activity_log)은 funding_app에 DELETE 권한이 없어 통합 시험이 만든 기록 행이 남음(로컬 DB 한정)  
11. 받을 곳 조회에도 인원 상한(PARTICIPANT_LIMIT 409) 판단이 있음. 계약 spec 기준으로 반영했으며 yaml 설명 보강 필요  
12. 위임 지시문은 "API 31개 + 제외 1개"였으나 명세 전체가 31개라 구현은 30개임. 지시문의 개수가 다른 기준인지 확인 필요  

## 9. 완료 기준 대비

- 30개 API 구현 및 시험: 충족(단위 140 + 통합 4 통과)  
- 계약 분기 대응: 충족(94 / 94)  
- 마이그레이션 두 번 실행: 충족  
- 실제 기동 후 호출 2건 이상: 충족(6장)  
- 미충족 · 미확인: 7장 목록(실제 AWS 연동, Gateway 연계, 부하)  

## 10. 송금 링크 허용 호스트 · 설문 임시 주소 비움 (2026-12-12, 담당자 결정 ③ · ④)

- 근거: 결정 ④(toss.me 서비스 종료 확인, `docs/develop/test/verify-po-2-M03-사실확인_20261212.md`),  
  결정 ③(실제 주소가 생기기 전까지 임시 설문 주소 숨김). 8장 3번(허용 도메인 목록 없음)은 이 절로 해소  
- 규칙(`funding/app/domain/receiver_rules.py`)  
  - `ALLOWED_TRANSFER_LINK_HOSTS = ("qr.kakaopay.com",)`  
  - 검사 순서: 형식(INVALID_LINK) → 허용 호스트(UNSUPPORTED_LINK_HOST) → 직접 확인(SELF_CHECK_REQUIRED)  
  - 형식: 공백 없음 · 2048자 이하 · https · 호스트 있음 · 포트가 숫자(아니면 INVALID_LINK)  
  - 호스트: 대소문자 무시 정확 일치. 사용자정보(`a@`)나 포트 표시(`:443` 포함)가 있으면 거절  
  - 대문자 호스트(`QR.KAKAOPAY.COM`)는 같은 주소로 보고 허용, 입력값은 그대로 저장  
- 오류 코드: `UNSUPPORTED_LINK_HOST` 422 등록(`funding/app/application/models.py`),  
  message "카카오페이 송금 링크만 쓸 수 있어요. 계좌번호로 등록해 주세요"  
- 시험 추가: 단위 5개 함수(사례 22개), API 3개 함수(사례 7개). 기존 시험의 링크 예시를 qr.kakaopay.com으로 바꿈  
- 시드: `test-data/load.py` RECEIVERS 송금 링크 6개를 `https://qr.kakaopay.com/wishmoa-demo-NNN`으로 바꿈(가상 경로).  
  옵션 없이 다시 적재, 행 수 적재 전후 같음(receiver 11 · funding 18 · report 115 등).  
  복호화해 새 규칙으로 검사, 6개 모두 통과  
- share: `share/config/content.json` surveyUrl을 `""`로 비움. 마무리 카드 저장 · 조회 응답이 200 + `surveyUrl: ""`임을  
  API 시험으로 확인, 실제 설정 파일 값이 `""`인지 확인하는 시험으로 바꿈  
- 실행 결과: funding `270 passed, 3 skipped, 4 deselected`, share `127 passed, 5 skipped`.  
  ruff는 바꾼 파일 기준 오류 0(기존 E501 `run_api.py` · `support.py`는 그대로), mypy 오류 0  
- 미실행: SQL 통합 시험 4개(DB_DSN · DB_SCHEMA 환경변수 없음으로 건너뜀, 받을 곳은 계좌만 써서 영향 없음)  
- 남은 일(다른 담당)  
  - 화면: UNSUPPORTED_LINK_HOST 안내 문구, surveyUrl `""`일 때 설문 링크 숨김(지금은 빈 href로 그려짐)  
  - e2e(`e2e/tests/scenarios.spec.ts`), 계약 시험(`test/design-contract/funding/받을곳저장.spec.ts`)의 링크 예시가  
    허용 호스트가 아니라 실제 서버 대상 실행 때 422가 남  
  - share-api.yaml surveyUrl 예시가 아직 forms.example.com(설계 문서, 아키 담당)  

## 11. 내 펀딩 기록 조회 API `GET /api/v1/fundings` (2026-12-12, 담당자 결정 D-09)

- 근거: `docs/develop/verify-fix-spec_20261212.md` S-1 · 2.3, `dev-plan.md` D-09. DB 변경 없음  
- 동작(`listMyFundings`)  
  - 인증: 주인공 토큰(Gateway가 `X-Member-Id` 전달). 없거나 UUID가 아니면 401 `UNAUTHORIZED`  
  - 조건: `owner_member_id = 회원 ID`, 작성 중(DRAFT) · 정리됨(PURGED) 제외, 최근 만든 순(`created_at DESC`).  
    기존 색인 `idx_funding_member_created (owner_member_id, created_at DESC)` 조건과 같음  
  - 상태: 주인공 화면과 같이 마감이 지난 진행 중은 `CLOSED_DEADLINE`으로 보임.  
    이때 주기 작업이 아직 닫지 않아 `closed_at`이 비어 있으면 `closedAt`에 마감 시각을 넣음(`funding_rules.history_closed_at`)  
  - 0건이면 `{"items": []}`(200). 페이지 나눔 없음. `Cache-Control: no-store`. 측정 기록 · 로그 남기지 않음  
  - 금액 · 받을 곳 · 초대 주소 필드 없음  
- 응답 모양(200, `MyFundingListResponse`)  
  - `items[]`: `fundingId`(string), `status`(OPEN · PAUSED · CLOSED_GOAL · CLOSED_DEADLINE),  
    `giftName`(string, null 가능), `deadlineAt` · `closedAt` · `receiptConfirmedAt`(ISO 8601 UTC, null 가능)  
  - 시각 값은 소수 초가 붙을 수 있음(예: `...57.238845Z`)  
  - 예시: 로컬 시드 DB에서 회원 108로 조회한 실제 결과의 첫 항목(전체 4건, 최근 만든 순)

```json
{
  "items": [
    {
      "fundingId": "00000000-0000-0000-0002-000000001081",
      "status": "CLOSED_DEADLINE",
      "giftName": "로봇 청소기",
      "deadlineAt": "2026-11-22T09:21:57.238845Z",
      "closedAt": "2026-11-22T09:21:57.238845Z",
      "receiptConfirmedAt": null
    }
  ]
}
```

- 바뀐 코드: `app/presentation/funding_api.py`(경로), `app/application/funding_query_service.py`(`list_my_fundings`),  
  `app/application/models.py`(`MyFundingItem` · `MyFundingListResponse`), `app/application/ports.py` ·  
  `app/infrastructure/sql_funding_repository.py`(`find_history_by_member`), `app/domain/funding_rules.py`(`history_closed_at`)  
- 시험: `tests/test_my_funding_history.py` 9개(단위 3 · API 6: 본인 것만 · 남의 것 안 나옴 · 401 · 빈 목록 · 마감 지남 반영 ·  
  기록 없음), `tests/test_sql_integration.py`에 실제 DB 1개 추가. `test_health.py` 경로 대조는 명세 반영 전인  
  이 경로 1개만 구현에 더 있어도 통과하게 하고 구현 경로 수를 31로 바꿈(아키가 yaml에 넣으면 차이 0)  
- 로컬 Gateway(`tools/local-gateway`): 코드 변경 없이 이미 통과함(`/api/v1/fundings` 정확 일치, 모든 메서드 → funding,  
  인증 필요). 시험 3개 추가(경로 분배 · GET 전달과 `X-Member-Id` · 토큰 없으면 401). 명세 경로 수 시험은 30 · 31 모두 허용  
- 실행 결과: funding `279 passed, 3 skipped, 5 deselected`, 통합(로컬 postgres, `-m integration`) `5 passed`,  
  local-gateway `91 passed`. ruff 바꾼 파일 오류 0, mypy 오류 0  
- 남은 일(다른 담당): `funding-api.yaml` · 시퀀스 · 클래스 반영(아키), 화면 `HistoryPage`(데브-프론트),  
  AWS API Gateway 구축 때 이 경로 `GET` 등록, 계약 시험(`test/design-contract`) 추가  

## 12. 송금 링크 검사 보강 (2026-12-12, e2etest-3 M-1)

- M-1: `https://qr.kakaopay.com:/x`처럼 포트 자리가 빈 콜론 주소가 200으로 저장되던 문제 수정.  
  호스트 부분(netloc)에 `:`가 있으면 포트 유무와 관계없이 422 `UNSUPPORTED_LINK_HOST`  
- 함께 찾아 고침: 전각 `＠` · `：`가 든 주소는 주소 해석 단계에서 ValueError가 나 500이 될 수 있었음.  
  422 `INVALID_LINK`(형식 오류)로 바꾸고 저장하지 않음  
- 고정(코드 변경 없이 이미 거절되던 것을 시험으로 묶음): 역슬래시(`qr.kakaopay.com\evil`), 전각 점(`。` · `．`)은  
  422 `UNSUPPORTED_LINK_HOST`  
- 시험: 사례 14개 추가(단위 9 · API 5). 추가 직후 6개 실패(빈 콜론 3 · 전각 해석 오류 3) → 수정 뒤 통과  
- 실행 결과: funding `293 passed, 3 skipped, 5 deselected`. ruff 바꾼 파일 오류 0, mypy 오류 0  

## 13. D-14 개인정보 보관 공백 수정 (2026-12-12, 담당자 결정 D-14 · G1 ~ G3)

- 근거: `docs/legal/약관처리방침_근거_20261212.md` 5장 G1 ~ G3, 설계 반영본 `docs/design/database/funding-schema.md`(아키)  
- G1 작성 중 펀딩: 마지막 수정 시각(`updated_at`) 뒤 `draft_retention_days`(대체값 30일)가 지나면 펀딩 행을 통째로 삭제.  
  받을 곳 · 신고는 연쇄 삭제. `updated_at`은 만들기 · 선물 · 목표 · 기준 · 마감 · 받을 곳 저장 · 열기 때 지금으로 바꿈  
- G2 멈춘 펀딩: 보관 기간 시작점을 `GREATEST(deadline_at, paused_at)`로 보고 `report_retention_days`가 지나면  
  끝난 펀딩과 같이 정리(도메인 `funding_rules.retention_started_at`, SQL `find_purgeable_for_update`가 같은 규칙)  
- G3 정리 뒤 남는 칸: 생일 · 선물 이름 · 사진 키 · 쇼핑몰 주소 · 회원 ID · 이름 · 초대 토큰 · 평소 선물값은 NULL.  
  선물 가격 · 목표 금액 · 모인 합계 · 참여 수 · 예상 인원 · 등급 · 처리 기준은 남김. 시각 7개(created · updated ·  
  opened · deadline · closed · receipt_confirmed · paused)는 한국 시간 그 달 1일 0시로 낮춤(`funding_rules.month_floor`).  
  신고는 별명만 NULL, 금액은 남기고 신고 · 정정 시각도 그 달 1일로 낮춤. 정정 이력은 삭제  
- 주기 작업: 같은 `POST /internal/v1/fundings/jobs/purge-expired` 안에서 ① 작성 중 삭제 ② 종료 · 멈춤 정리를  
  각각 배치 크기 단위 트랜잭션으로 실행. 응답에 `deletedDraftCount` 추가(`purgedCount` 유지).  
  측정 기록 `DRAFTS_EXPIRED_DELETED`는 펀딩 ID 없이 배치별 건수만 남김  
- 사진 삭제 연결(확인 결과): share 사진 정리(`PhotoCleanupService` → `cleanup_rules.select_targets`)는 5분마다 사진 키를  
  funding `photo-key-status`로 묻고 `referenced=False` + 유예 시간 지난 선물 사진을 지움. 작성 중 펀딩이 삭제되면 행이 없어,  
  정리된 펀딩은 PURGED + 사진 키 NULL이라 둘 다 `referenced=False`가 됨 → share 코드 수정 없이 지워짐.  
  funding 쪽 응답은 시험으로 확인, share 정리 작업과 이어서 실제로 지워지는지는 돌려 보지 않음

### 바꾼 파일

- 도메인: `app/domain/model.py`(`Funding.updated_at`, `Gift.name` NULL 허용, `PolicyLimits.draft_retention_days`),  
  `app/domain/funding_rules.py`(`month_floor` · `retention_started_at` 추가, `purge_funding` 확장,  
  `validate_gift` NULL 안전)  
- 응용: `funding_retention_service.py`(`purge_expired` 2단계, `_delete_stale_drafts`), `ports.py`  
  (`find_stale_draft_ids` 추가, `find_purgeable_for_update(cutoff, limit)`,  
  `delete_by_funding` → `anonymize_by_funding_ids`),  
  `funding_service.py` · `receiver_service.py`(작성 중 저장 때 `updated_at`), `models.py`(`deleted_draft_count`,  
  `EventName.DRAFTS_EXPIRED_DELETED`), `funding_query_service.py` · `invitation_service.py`(이름 없는 선물 타입 좁히기)  
- 인프라: `sql_funding_repository.py`(`updated_at` 칸, 멈춤 포함 정리 조회, `find_stale_draft_ids`),  
  `sql_report_repository.py`(`anonymize_by_funding_ids`), `settings.py`(`POLICY_DEFAULT_DRAFT_RETENTION_DAYS`, 기본 30),  
  `config_store_policy_config.py`(설정 저장소 키 `draft_retention_days`, 정책 14개)  
- 마이그레이션: `alembic/versions/0003_retention_gaps_d14.py`(아래)  
- 시험: `tests/test_retention_d14.py`(새 파일), `tests/test_infrastructure_units.py` · `tests/test_sql_integration.py`에 추가,  
  `tests/test_internal_api.py`(기존 보관기한정리#2를 D-14 기준으로 고침: 응답 두 칸, 사진 키 NULL, 신고는 별명만 비움),  
  `tests/fakes.py`, `tests/data/expected/purge-expired-fundings-response.json`(`deletedDraftCount` 추가)

### Alembic 0003

- `funding.updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`(기존 행은 `created_at`으로 채움)  
- 색인 `idx_funding_draft_updated (updated_at) WHERE status = 'DRAFT'`,  
  `idx_funding_paused_purge ((GREATEST(deadline_at, paused_at))) WHERE status = 'PAUSED'`  
- `report.nickname` NULL 허용, `ck_report_nickname` = `nickname IS NULL OR char_length(nickname) BETWEEN 1 AND 10`  
- 되돌리기: 별명이 빈 신고 삭제 → 제약 · NOT NULL 복원 → 색인 · 칸 삭제. 로컬에서 `upgrade head` → `downgrade 0002` →  
  `upgrade head` → `upgrade head`(변경 없음) 순서로 실행해 모두 성공  
- 앱 계정 `report_correction` DELETE 권한은 DevOps 절차라 포함하지 않음(로컬은 앱 계정이 표 소유자라 확인 불가)

### 시험 결과

- 새 시험 16개: 단위 · API 15개(`test_retention_d14.py` 14개 + 정책 대체값 1개), 실제 DB 통합 1개  
  - G1: 29일 남음 · 30일 지나 받을 곳과 함께 삭제(사진 키 참조 없음 확인) · 진행 중 · 종료는 대상 아님 · 기간은 정책값 ·  
    작성 중 저장 5종과 만들기가 `updated_at` 갱신  
  - G2: 멈춤이 마감보다 늦은 경우 · 이른 경우 각각 기간 전 · 후, 둘 다 기간 안이면 남김  
  - G3: 시각 그 달 1일(한국 시간 경계 포함), 생일 · 선물 이름 · 사진 키 없음, 금액 · 등급 남음, 신고 별명만 NULL, 정정 이력 삭제  
- 수정 전 실행: 단위 15개 실패(새 시험 14개 + 고친 기존 시험 1개), 통과 1개(`test_paused_funding_before_retention_is_kept`,  
  기존 동작을 지키는 시험), 통합 1개 실패  
- 수정 뒤: funding `308 passed, 3 skipped, 6 deselected`(이전 293 → 308), 통합(`-m integration`, 로컬 postgres)  
  `6 passed` 연속 3회. ruff 바꾼 파일 오류 0 · 형식 맞음, mypy 오류 0  
- 통합 시험은 시험 행만 2001 ~ 2002년으로 옮기고 시계도 그때로 맞춰 다른 시험 자료를 건드리지 않음(정리된 행은 끝에서 직접 삭제).  
  실행 뒤 신고 115건 그대로, 2003년 이전 행 0건. 시험 자료가 바뀌지 않아 `load.py`는 돌리지 않음

### 남은 점

- 정리하면 상태가 PURGED로 바뀌어 정리 직전 상태(목표 도달 종료 · 마감 종료 · 멈춤)는 따로 남지 않음.  
  종료 시각 · 멈춘 시각 칸이 있는지로 종료 / 멈춤만 나눌 수 있음. "상태를 통계로 남김"을 이 수준으로 볼지 담당자 확인 필요  
- 작성 중 펀딩 삭제 · 정리 사실은 화면 · 알림으로 알리지 않음(설계 범위 밖)  
- `seed/02-funding.sql`은 `updated_at`을 넣지 않아 적재 시각이 기본값으로 들어감. 0003 적용 뒤 `load.py` 재적재는 실행하지 않음  
- 측정 기록 `FUNDING_PURGED`에는 여전히 펀딩 ID가 남음(G4, 이번 범위 밖)  
- share 정리 작업과 이어서 사진 파일이 실제로 지워지는 것, 운영 계정 권한은 확인하지 않음
