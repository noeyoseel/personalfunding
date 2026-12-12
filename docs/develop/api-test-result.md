# API 테스트 결과

## 테스트 환경
- 테스트 일시: 2026-12-12 12:40 (QA 가디언, npd Phase 3 / Step 3)  
- 백킹서비스: docker compose 로컬(PostgreSQL 18, LocalStack 4.9). 외부 연동 키 없음(카카오는 대역, AWS는 LocalStack)  
- 백엔드: `python tools/run-local.py start`(member 8081 · funding 8082 · share 8083 + 로컬 프록시 8080 + 카카오 대역 8090)  
- 공개 API는 프록시 8080 경유(로그인으로 받은 JWT 사용), 내부 API(`/internal`)는 서비스 포트에 `X-Internal-Token`으로 직접 호출  
- 시험 전 `python test-data/load.py`로 초기화 · 적재(시드 보강 없음, 기존 시드로 모두 시험 가능). 시험 뒤에도 다시 적재함  
- 반복 호출을 위해 프록시 횟수 제한은 끄고(`GATEWAY_RATE_LIMIT_ENABLED=false`) 시험, 횟수 제한(429)은 켠 상태에서 따로 시험  
- 호출 방식: 모든 호출은 `curl`(시험 실행 스크립트가 curl을 실행). 비밀값은 변수(`$TOKEN` · `$INTERNAL_TOKEN` · `$EDIT_TOKEN`)로 표기  
- 판정 기준: 상태코드가 명세와 같고, 2xx 본문이 명세 스키마(필수 필드 · 형식 · 열거값)와 맞고, 오류 본문의 `code`가 명세 목록에 있을 것.  
  친구용 응답에는 가격 · 목표 금액 · 남은 금액 · 모인 %(`price` · `targetAmount` · `progressPercent` · `totalReported` 등)가 없을 것(D-04)  
- 대상: API 41개(명세 42개 중 범위 제외 `putOwnerContribution`(FUND-080) 1개 제외), 실행 서비스 `/openapi.json` 경로 41개와 일치  

## 요약
- 대상 API: 41개 / 시험 케이스: 360건 (정상 · 오류 · 경계값 · 권한 · 동시성 · 횟수 제한)  
- API 단위: PASS 35개 · FAIL 6개 (API PASS율 85%)  
- 케이스 단위: PASS 352건 · FAIL 8건  
- API 단위 PASS는 그 API의 모든 케이스가 통과한 경우만 셈. 각 API의 정상(2xx) 응답은 41개 모두 확인됨  
- FAIL 원인은 2건: F-01 숫자 형식 검사가 느슨함(서비스 코드, funding) / F-02 로컬 프록시 동시 접속 시 간헐적 연결 거부(시험용 도구)  

## API 목록 - member (8081)
| ID | 엔드포인트 | 메서드 | 설명 | 결과 | 대표 상태코드 | 케이스(FAIL) |
|----|-----------|--------|------|------|----------|------|
| API-001 | /api/v1/members/auth/kakao | POST | 카카오 로그인·자체 토큰  | PASS | 200 | 12(0) |
| API-002 | /api/v1/members/me | DELETE | 회원 탈퇴 | PASS | 204 | 5(0) |
| API-003 | /internal/v1/members/jobs/deletion-retry | POST | 삭제 대기 펀딩 데이터 삭 | PASS | 200 | 4(0) |

## API 목록 - funding (8082)
| ID | 엔드포인트 | 메서드 | 설명 | 결과 | 대표 상태코드 | 케이스(FAIL) |
|----|-----------|--------|------|------|----------|------|
| API-004 | /api/v1/fundings | POST | 펀딩 초안 만들기 | PASS | 201 | 14(0) |
| API-005 | /api/v1/fundings/{fundingId} | GET | 주인공 펀딩 화면 조회 | PASS | 200 | 14(0) |
| API-006 | /api/v1/fundings/{fundingId}/gift | PATCH | 선물 정보 저장 | FAIL | 200 | 18(1) |
| API-007 | /api/v1/fundings/{fundingId}/burden-estimate | GET | 1인당 예상 부담액 계산 | PASS | 200 | 11(0) |
| API-008 | /api/v1/fundings/{fundingId}/target | PATCH | 목표 금액 저장 | FAIL | 200 | 15(1) |
| API-009 | /api/v1/fundings/{fundingId}/receiver | PUT | 받을 곳 저장 (송금 앱  | PASS | 200 | 18(0) |
| API-010 | /api/v1/fundings/{fundingId}/rules | PATCH | 모자랄 때 · 남을 때 처 | PASS | 200 | 6(0) |
| API-011 | /api/v1/fundings/{fundingId}/deadline | PATCH | 생일 날짜 · 마감 시각  | PASS | 200 | 10(0) |
| API-012 | /api/v1/fundings/{fundingId}/open | POST | 펀딩 열기 | PASS | 200 | 8(0) |
| API-013 | /api/v1/fundings/{fundingId}/reports | GET | 이름별 신고 목록 조회 ( | PASS | 200 | 6(0) |
| API-014 | /api/v1/fundings/{fundingId}/reports/{reportId}/corrections | POST | 신고 금액 바로잡기 · 확 | PASS | 200 | 11(0) |
| API-015 | /api/v1/fundings/{fundingId}/manual-deposits | POST | 신고 없이 들어온 입금 더 | FAIL | 201 | 12(1) |
| API-016 | /api/v1/fundings/{fundingId}/receipt-confirmation | POST | 다 받았어요 확인 · 받을 | PASS | 200 | 6(0) |
| API-017 | /api/v1/invitations/{inviteToken} | GET | 친구용 초대 요약 조회 | FAIL | 200 | 16(1) |
| API-018 | /api/v1/invitations/{inviteToken}/amount-check | POST | 보탤 금액 확인 | FAIL | 200 | 16(2) |
| API-019 | /api/v1/invitations/{inviteToken}/receiver | GET | 송금 앱으로 보내기용 받을 | PASS | 200 | 7(0) |
| API-020 | /api/v1/invitations/{inviteToken}/reports | POST | 보냈어요 신고 | FAIL | 201 | 29(2) |
| API-021 | /api/v1/invitations/{inviteToken}/reports/{reportId} | GET | 내 신고 조회 | PASS | 200 | 7(0) |
| API-022 | /api/v1/invitations/{inviteToken}/reports/{reportId} | PATCH | 종료 전 내 신고 수정 | PASS | 200 | 13(0) |
| API-023 | /api/v1/invitations/{inviteToken}/events | POST | 친구 화면 이벤트 기록 | PASS | 202 | 4(0) |
| API-024 | /internal/v1/fundings/active | GET | 로그인 직후 이동 대상 펀 | PASS | 200 | 8(0) |
| API-025 | /internal/v1/fundings/invitations/{inviteToken}/public-summary | GET | 초대 토큰으로 공개 요약  | PASS | 200 | 3(0) |
| API-026 | /internal/v1/fundings/{fundingId}/public-summary | GET | 펀딩 ID로 공개 요약 조 | PASS | 200 | 4(0) |
| API-027 | /internal/v1/fundings/photo-key-status | POST | 사진 키 참조 상태 · 펀 | PASS | 200 | 5(0) |
| API-028 | /internal/v1/fundings/member-deletions | POST | 탈퇴 회원 펀딩 데이터 삭 | PASS | 200 | 5(0) |
| API-029 | /internal/v1/fundings/{fundingId}/pause | POST | 신고 받은 펀딩 멈추기 ( | PASS | 200 | 8(0) |
| API-030 | /internal/v1/fundings/{fundingId}/resume | POST | 잘못 멈춘 펀딩 되돌리기  | PASS | 200 | 5(0) |
| API-031 | /internal/v1/fundings/jobs/close-expired | POST | 마감 시각 지난 펀딩 일괄 | PASS | 200 | 3(0) |
| API-032 | /internal/v1/fundings/jobs/purge-receivers | POST | 삭제 기한 지난 받을 곳  | PASS | 200 | 3(0) |
| API-033 | /internal/v1/fundings/jobs/purge-expired | POST | 보관 기간 지난 펀딩 정리 | PASS | 200 | 3(0) |

## API 목록 - share (8083)
| ID | 엔드포인트 | 메서드 | 설명 | 결과 | 대표 상태코드 | 케이스(FAIL) |
|----|-----------|--------|------|------|----------|------|
| API-034 | /api/v1/share/invite-messages | GET | 초대 문구 목록 조회 | PASS | 200 | 5(0) |
| API-035 | /api/v1/share/closing-card-phrases | GET | 마무리 카드 인사 문구 목 | PASS | 200 | 2(0) |
| API-036 | /api/v1/share/events | POST | 공유 기록 저장 | PASS | 202 | 7(0) |
| API-037 | /api/v1/share/previews/{inviteToken} | GET | 초대 링크 미리보기 메타  | PASS | 200 | 4(0) |
| API-038 | /api/v1/share/photos | POST | 사진 올리기 | PASS | 201 | 10(0) |
| API-039 | /api/v1/share/fundings/{fundingId}/closing-card | PUT | 마무리 카드 저장(만들기· | PASS | 200 | 13(0) |
| API-040 | /api/v1/share/invitations/{inviteToken}/closing-card | GET | 초대 링크 화면의 마무리  | PASS | 200 | 6(0) |
| API-041 | /internal/v1/share/jobs/photo-cleanup | POST | 사진·마무리 카드 정리(주 | PASS | 200 | 4(0) |

## 요청 fixture
- 요청: `{service}/tests/data/request/*.json`(시험 때 실제로 `-d @파일`로 사용), 기대 응답 구조:  
  `{service}/tests/data/expected/*-response.json`  
- 사진 업로드 시료: `share/tests/data/sample-photo.jpg`(400x300 JPEG)  
- 날짜가 든 fixture(`update-deadline.json`)는 시험일 기준 값이므로 재사용 시 날짜를 갱신해야 함  
- 신고 ID 등 매번 달라지는 값은 시험 실행 스크립트가 새로 만들어 사용함(fixture는 형식 예시)  

## 테스트 상세
표의 판정이 FAIL인 케이스는 `## 실패 상세`에 재현 명령이 있음. 케이스 이름 뒤 `(참고)`는 명세가 허용 범위를 정하지 않아 관찰만 한 항목임  

### API-001: POST /api/v1/members/auth/kakao
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 로그인(102) | 200 | 200 | PASS |
| 새 회원 가입 로그인(9001) | 200 | 200 | PASS |
| code 누락 | 422 | 422 | PASS |
| redirectUri 누락 | 422 | 422 | PASS |
| redirectUri 형식 아님 | 400/422 | 400 | PASS |
| 허용 밖 redirectUri | 400 | 400 | PASS |
| 카카오가 거절하는 code | 400 | 400 | PASS |
| 빈 code | 400/422 | 422 | PASS |
| 깨진 JSON 본문 | 422 | 422 | PASS |
| 본문 없음 | 422 | 422 | PASS |
| code 숫자 타입 | 422 | 422 | PASS |
| RL-04 카카오 로그인 31번째부터 429 | 429 | 429 | PASS |

### API-004: POST /api/v1/fundings
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 토큰 없음 | 401 | 401 | PASS |
| 위조 토큰 | 401 | 401 | PASS |
| 닉네임 누락 | 422 | 422 | PASS |
| 닉네임 21자 | 422 | 422 | PASS |
| 닉네임 공백만(명세상 길이 3이라 허용, 참고) | 200/201/422 | 201 | PASS |
| occasion 허용 밖(WEDDING) | 422 | 422 | PASS |
| 깨진 JSON | 422 | 422 | PASS |
| 정상: 빈 계정 107 새 초안 | 200/201 | 201 | PASS |
| 같은 계정 다시 호출(기존 초안 반환) | 200 | 200 | PASS |
| 진행 중 펀딩이 있는 계정 102 | 409 | 409 | PASS |
| 받음 확인 끝낸 105도 1년 안이라 YEARLY_LIMIT | 409 | 409 | PASS |
| 닉네임 20자 경계 | 200/201 | 200 | PASS |
| 115 초안 id 확인(멱등) | 200/201 | 200 | PASS |
| 1년 안 연 적 있음(108) 초안 만들기 → YEARLY_LIMIT | 409 | 409 | PASS |

### API-005: GET /api/v1/fundings/{fundingId}
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상: 102 본인 | 200 | 200 | PASS |
| 정상: 107 초안 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 남의 펀딩(101 → 102) | 404 | 404 | PASS |
| 없는 펀딩 | 404 | 404 | PASS |
| UUID 형식 아닌 ID | 404/422 | 404 | PASS |
| 만료/변조 JWT 서명 변조 | 401 | 401 | PASS |
| SQL 문자열 ID | 404/422 | 404 | PASS |
| 위조 X-Member-Id만(토큰 없음) | 401 | 401 | PASS |
| JWT(101) + 위조 X-Member-Id(102) | 404 | 404 | PASS |
| 탈퇴 뒤 같은 토큰으로 호출 | 401/404 | 404 | PASS |
| 서비스 직접: X-Member-Id 없음 | 401 | 401 | PASS |
| 서비스 직접: X-Member-Id 있음(로컬 시험 방식) | 200 | 200 | PASS |
| 서비스 직접: X-Member-Id 형식 오류 | 401/422 | 401 | PASS |

### API-006: PATCH /api/v1/fundings/{fundingId}/gift
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 선물 저장 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 이름 40자 경계 | 200 | 200 | PASS |
| 이름 41자 | 422 | 422 | PASS |
| 이름 빈 문자열 | 422 | 422 | PASS |
| 가격 0 | 422 | 422 | PASS |
| 가격 음수 | 422 | 422 | PASS |
| 가격 문자열 | 422 | 422 | PASS |
| 가격 소수 | 422 | 422 | PASS |
| 가격 누락 | 422 | 422 | PASS |
| shopUrl 형식 아님 | 422 | 422 | PASS |
| shopUrl 2049자 | 422 | 422 | PASS |
| 진행 중 펀딩(102) 수정 | 409 | 409 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |
| 없는 펀딩 | 404 | 404 | PASS |
| XSS 문자열 이름 | 200/422 | 200 | PASS |
| 정상으로 복구 | 200 | 200 | PASS |
| 가격 숫자 문자열 "50000" | 422 | 200 | FAIL |

### API-007: GET /api/v1/fundings/{fundingId}/burden-estimate
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 파라미터 전부 누락 | 422 | 422 | PASS |
| friendCount 0 | 422 | 422 | PASS |
| friendCount 51 | 422 | 422 | PASS |
| friendCount 50 경계 | 200 | 200 | PASS |
| targetAmount 49999 | 422 | 422 | PASS |
| targetAmount 1000001 | 422 | 422 | PASS |
| targetAmount 문자 | 422 | 422 | PASS |
| usualGiftAmount 음수 | 422 | 422 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |

### API-008: PATCH /api/v1/fundings/{fundingId}/target
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 180000 / 6명 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 최소 50000 경계 | 200 | 200 | PASS |
| 최대 1000000 경계 | 200 | 200 | PASS |
| 49999 | 422 | 422 | PASS |
| 1000001 | 422 | 422 | PASS |
| 0 | 422 | 422 | PASS |
| 음수 | 422 | 422 | PASS |
| 문자열 금액 | 422 | 200 | FAIL |
| 인원 0 | 422 | 422 | PASS |
| 인원 51 | 422 | 422 | PASS |
| 금액 누락 | 422 | 422 | PASS |
| 진행 중 102 | 409 | 409 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |
| 정상으로 복구 | 200 | 200 | PASS |

### API-009: PUT /api/v1/fundings/{fundingId}/receiver
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상: 송금 링크 | 200 | 200 | PASS |
| 정상: 계좌 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 링크: 본인 확인 false | 422 | 422 | PASS |
| 링크: 본인 확인 누락 | 422 | 422 | PASS |
| 링크: 형식 아님 | 422 | 422 | PASS |
| 링크: 누락 | 422 | 422 | PASS |
| 링크: 2049자 | 422 | 422 | PASS |
| 계좌: 은행코드 2자리 | 422 | 422 | PASS |
| 계좌: 은행코드 문자 | 422 | 422 | PASS |
| 계좌: 번호 5자리 | 422 | 422 | PASS |
| 계좌: 번호 문자 포함 | 422 | 422 | PASS |
| 계좌: 번호 31자 | 422 | 422 | PASS |
| 계좌: 예금주 21자 | 422 | 422 | PASS |
| 계좌: 예금주 누락 | 422 | 422 | PASS |
| type 허용 밖 | 422 | 422 | PASS |
| 진행 중 102 | 409 | 409 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |

### API-010: PATCH /api/v1/fundings/{fundingId}/rules
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| shortfall 허용 밖 | 422 | 422 | PASS |
| surplus 누락 | 422 | 422 | PASS |
| 진행 중 102 | 409 | 409 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |

### API-011: PATCH /api/v1/fundings/{fundingId}/deadline
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 생일 7일 뒤 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 생일 어제 | 422 | 422 | PASS |
| 생일 31일 뒤 | 422 | 422 | PASS |
| 마감이 과거 | 422 | 422 | PASS |
| 마감이 생일 이후 | 422 | 422 | PASS |
| 날짜 형식 아님 | 422 | 422 | PASS |
| 필드 누락 | 422 | 422 | PASS |
| 진행 중 102 | 409 | 409 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |

### API-012: POST /api/v1/fundings/{fundingId}/open
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 토큰 없음 | 401 | 401 | PASS |
| ruleAcknowledged false | 422 | 422 | PASS |
| ruleAcknowledged 누락 | 422 | 422 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |
| 내용 부족 → MISSING_ITEMS | 422 | 422 | PASS |
| 정상 열기(107) | 200 | 200 | PASS |
| 다시 열기(멱등) | 200 | 200 | PASS |
| 101 초안 열기 | 200 | 200 | PASS |

### API-013: GET /api/v1/fundings/{fundingId}/reports
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상: 103 종료된 펀딩 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 진행 중 102 → FUNDING_NOT_CLOSED | 409 | 409 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |
| 없는 펀딩 | 404 | 404 | PASS |
| 104 마감 종료 | 200 | 200 | PASS |

### API-014: POST /api/v1/fundings/{fundingId}/reports/{reportId}/corrections
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상: 금액 고침 | 200 | 200 | PASS |
| 정상: 확인 안 됨 표시 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| AMOUNT_FIX 금액 누락 | 422 | 422 | PASS |
| 금액 0 | 422 | 422 | PASS |
| 금액 음수 | 422 | 422 | PASS |
| type 허용 밖 | 422 | 422 | PASS |
| 없는 신고 | 404 | 404 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |
| 진행 중 102 | 404/409 | 409 | PASS |
| 정정 기간 밖(108) | 404/409 | 409 | PASS |

### API-015: POST /api/v1/fundings/{fundingId}/manual-deposits
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상: 입금 더하기 | 201 | 201 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 별명 10자 경계 | 201 | 201 | PASS |
| 별명 11자 | 422 | 422 | PASS |
| 별명 빈 값 | 422 | 422 | PASS |
| 금액 0 | 422 | 422 | PASS |
| 금액 문자열 | 422 | 422 | PASS |
| 금액 1000001(공통 상한 초과) | 422 | 422 | PASS |
| 진행 중 102 | 409 | 409 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |
| 정정 기간 밖 108 | 404/409 | 409 | PASS |
| 금액 숫자 문자열 "20000" | 422 | 201 | FAIL |

### API-016: POST /api/v1/fundings/{fundingId}/receipt-confirmation
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 토큰 없음 | 401 | 401 | PASS |
| 진행 중 102 → 409 | 409 | 409 | PASS |
| 남의 펀딩 | 404 | 404 | PASS |
| 정상: 104 다 받았어요 | 200 | 200 | PASS |
| 다시 호출(105는 이미 확인) | 200/409 | 200 | PASS |
| 없는 펀딩 | 404 | 404 | PASS |

### API-017: GET /api/v1/invitations/{inviteToken}
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상: 102 진행 중 | 200 | 200 | PASS |
| 종료 103 | 200 | 200 | PASS |
| 마감 104 | 200 | 200 | PASS |
| 마감 지났으나 OPEN(112) → 마감으로 보임 | 200 | 200 | PASS |
| 마감 직전 111 | 200 | 200 | PASS |
| 멈춘 펀딩 106 | 404 | 404 | PASS |
| 없는 토큰 | 404 | 404 | PASS |
| 이상한 문자 토큰 | 404 | 404 | PASS |
| 긴 토큰 500자 | 404 | 404 | PASS |
| 토큰 대소문자 변조 | 404 | 404 | PASS |
| 새로 연 107 초대 토큰(발급 확인) | 200 | 200 | PASS |
| 멈춘 직후 친구 조회 404 | 404 | 404 | PASS |
| 재개 직후 친구 조회 200 | 200 | 200 | PASS |
| close-expired 뒤 112 마감 상태 | 200 | 200 | PASS |
| 탈퇴(110) 뒤 친구 조회 | 404 | 404 | PASS |
| 프록시 동시 접속 10개 x 3회(조회) | 200 | 0 | FAIL |

### API-018: POST /api/v1/invitations/{inviteToken}/amount-check
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상: 직접 입력 10000 | 200 | 200 | PASS |
| 추천 금액 방식 | 200 | 200 | PASS |
| 목표 절반 초과 → needsConfirm | 200 | 200 | PASS |
| 금액 0 | 422 | 422 | PASS |
| 금액 음수 | 422 | 422 | PASS |
| 공통 상한 초과 1000001 | 422 | 422 | PASS |
| 공통 상한 1000000 경계 | 200 | 200 | PASS |
| method 허용 밖 | 422 | 422 | PASS |
| 금액 숫자 문자열 "1000" | 422 | 200 | FAIL |
| 금액 문자열 | 422 | 422 | PASS |
| 금액 누락 | 422 | 422 | PASS |
| 종료된 펀딩 103 | 409 | 409 | PASS |
| 없는 토큰 | 404 | 404 | PASS |
| 멈춘 펀딩 106 | 404 | 404 | PASS |
| 금액 true(불리언) | 422 | 200 | FAIL |
| amount-check는 횟수 제한 대상 아님(25회 모두 200) | 200 | 200 | PASS |

### API-019: GET /api/v1/invitations/{inviteToken}/receiver
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 102 받을 곳 | 200 | 200 | PASS |
| 종료된 펀딩 103 → 409 | 409 | 409 | PASS |
| 참여 인원 상한 109 → PARTICIPANT_LIMIT | 409 | 409 | PASS |
| 멈춘 106 | 404 | 404 | PASS |
| 없는 토큰 | 404 | 404 | PASS |
| RL-01 받을 곳 열람 11번째부터 429 | 429 | 429 | PASS |
| 429 응답에 Retry-After 헤더와 본문 code | 429 | 429 | PASS |

### API-020: POST /api/v1/invitations/{inviteToken}/reports
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상: 신고(102) | 201 | 201 | PASS |
| 같은 reportId 재전송 → 200 멱등 | 200 | 200 | PASS |
| 같은 reportId 다른 금액 | 200/409 | 200 | PASS |
| 별명 10자 경계 | 201 | 201 | PASS |
| 별명 11자 | 422 | 422 | PASS |
| 별명 공백만 | 422 | 422 | PASS |
| 별명 누락 | 422 | 422 | PASS |
| 금액 0 | 422 | 422 | PASS |
| 금액 음수 | 422 | 422 | PASS |
| 금액 1000001 | 422 | 422 | PASS |
| 금액 소수 | 422 | 422 | PASS |
| 금액 숫자 문자열 "5000" | 422 | 201 | FAIL |
| 금액 true(불리언) | 422 | 201 | FAIL |
| reportId UUID 아님 | 422 | 422 | PASS |
| reportId 누락 | 422 | 422 | PASS |
| 연락처 등 명세 밖 필드 추가 | 201/422 | 201 | PASS |
| 종료된 펀딩 103 → FUNDING_CLOSED | 409 | 409 | PASS |
| 참여 인원 상한 109 → PARTICIPANT_LIMIT | 409 | 409 | PASS |
| 멈춘 106 | 404 | 404 | PASS |
| 없는 토큰 | 404 | 404 | PASS |
| 마감 지남 112 → FUNDING_CLOSED | 409 | 409 | PASS |
| 깨진 JSON | 422 | 422 | PASS |
| 별명 이모지 10자(글자 수 경계) | 201 | 201 | PASS |
| 별명 이모지 11자 | 422 | 422 | PASS |
| 별명 HTML 태그 | 201/422 | 201 | PASS |
| 금액 매우 큰 수(2^63) | 422 | 422 | PASS |
| 금액 1000000 경계 | 201 | 201 | PASS |
| 동시 신고 10건(목표까지 5건 필요) → 정확히 5건 저장 · 종료 | 201/409 | 5 | PASS |
| RL-02 신고 21번째부터 429(마감된 펀딩 409로 시험) | 429 | 429 | PASS |

### API-021: GET /api/v1/invitations/{inviteToken}/reports/{reportId}
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상: 내 신고(수정 토큰) | 200 | 200 | PASS |
| 수정 토큰 없음 | 403 | 403 | PASS |
| 수정 토큰 틀림 | 403 | 403 | PASS |
| 남의 신고에 내 토큰 | 403/404 | 403 | PASS |
| 없는 토큰(초대) | 403/404 | 404 | PASS |
| 다른 펀딩 토큰에 이 신고 | 403/404 | 404 | PASS |
| reportId UUID 아님 | 403/404/422 | 403 | PASS |

### API-022: PATCH /api/v1/invitations/{inviteToken}/reports/{reportId}
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 수정 1회 | 200 | 200 | PASS |
| 수정 토큰 없음 | 403 | 403 | PASS |
| 토큰 틀림 | 403 | 403 | PASS |
| 별명 11자 | 422 | 422 | PASS |
| 금액 0 | 422 | 422 | PASS |
| 금액 1000001 | 422 | 422 | PASS |
| 수정 2회 | 200 | 200 | PASS |
| 수정 3회 | 200 | 200 | PASS |
| 수정 4회 → EDIT_LIMIT_REACHED | 409 | 409 | PASS |
| 시드: 수정 3회 도달 신고(102의 2번) | 409 | 409 | PASS |
| 종료된 펀딩 103 → FUNDING_CLOSED | 409 | 409 | PASS |
| 없는 신고 | 403/404 | 403 | PASS |
| 멈춘 106 | 403/404 | 404 | PASS |

### API-023: POST /api/v1/invitations/{inviteToken}/events
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 | 202 | 202 | PASS |
| event 허용 밖 | 422 | 422 | PASS |
| event 누락 | 422 | 422 | PASS |
| 없는 토큰 | 202/404 | 202 | PASS |

### API-024: GET /internal/v1/fundings/active
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 프록시 경유 내부 경로 차단 | 404 | 404 | PASS |
| 정상: 102 | 200 | 200 | PASS |
| 정상: 103 정정 가능 | 200 | 200 | PASS |
| 정상: 펀딩 없는 회원(9999) | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 토큰 틀림 | 401 | 401 | PASS |
| memberId 누락 | 422 | 422 | PASS |
| memberId UUID 아님 | 422 | 422 | PASS |

### API-025: GET /internal/v1/fundings/invitations/{inviteToken}/public-summary
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 없는 초대 | 404 | 404 | PASS |

### API-026: GET /internal/v1/fundings/{fundingId}/public-summary
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 없는 펀딩 | 404 | 404 | PASS |
| UUID 아님 | 404/422 | 404 | PASS |

### API-027: POST /internal/v1/fundings/photo-key-status
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| fundingIds UUID 아님 | 422 | 422 | PASS |
| photoKeys 타입 오류 | 422 | 422 | PASS |
| 빈 본문 {} | 200/422 | 422 | PASS |

### API-029: POST /internal/v1/fundings/{fundingId}/pause
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 멈춤(111) | 200 | 200 | PASS |
| 이미 멈춘 펀딩(106) → 기존 결과 200(멱등) | 200 | 200 | PASS |
| X-Operator-Id 누락 | 401/422 | 401 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| reasonCode 허용 밖 | 422 | 422 | PASS |
| memo 201자 | 422 | 422 | PASS |
| 없는 펀딩 | 404 | 404 | PASS |
| 종료된 펀딩(103) 멈춤 | 409 | 409 | PASS |

### API-030: POST /internal/v1/fundings/{fundingId}/resume
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 재개(111) | 200 | 200 | PASS |
| 멈추지 않은 펀딩 재개(102) | 409 | 409 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| reasonCode 누락 | 422 | 422 | PASS |
| 없는 펀딩 | 404 | 404 | PASS |

### API-031: POST /internal/v1/fundings/jobs/close-expired
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 close-expired | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 토큰 틀림 | 401 | 401 | PASS |

### API-032: POST /internal/v1/fundings/jobs/purge-receivers
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 purge-receivers | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 토큰 틀림 | 401 | 401 | PASS |

### API-033: POST /internal/v1/fundings/jobs/purge-expired
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 purge-expired | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 토큰 틀림 | 401 | 401 | PASS |

### API-028: POST /internal/v1/fundings/member-deletions
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 토큰 없음 | 401 | 401 | PASS |
| memberId UUID 아님 | 422 | 422 | PASS |
| memberId 누락 | 422 | 422 | PASS |
| 정상(탈퇴 대기 113) | 200 | 200 | PASS |
| 펀딩 없는 회원(재호출 멱등) | 200 | 200 | PASS |

### API-002: DELETE /api/v1/members/me
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 토큰 없음 | 401 | 401 | PASS |
| 위조 토큰 | 401 | 401 | PASS |
| 정상 탈퇴(9001 신규 가입 계정) | 204 | 204 | PASS |
| 정상 탈퇴(110 시드 계정, 펀딩 OPEN) | 204 | 204 | PASS |
| 서비스 직접: member X-Member-Id 없음 | 401 | 401 | PASS |

### API-003: POST /internal/v1/members/jobs/deletion-retry
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 토큰 틀림 | 401 | 401 | PASS |
| 프록시 경유 차단 | 404 | 404 | PASS |

### API-034: GET /api/v1/share/invite-messages
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 BIRTHDAY | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| occasion 허용 밖 | 422 | 422 | PASS |
| occasion 누락(기본값 BIRTHDAY) | 200 | 200 | PASS |
| 서비스 직접: share X-Member-Id 없음 | 401 | 401 | PASS |

### API-035: GET /api/v1/share/closing-card-phrases
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |

### API-036: POST /api/v1/share/events
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 INVITE KAKAO | 202 | 202 | PASS |
| 정상 CLOSING_CARD LINK_COPY | 202 | 202 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| shareType 허용 밖 | 422 | 422 | PASS |
| channel 허용 밖 | 422 | 422 | PASS |
| fundingId UUID 아님 | 422 | 422 | PASS |
| 남의 펀딩 ID로 기록 | 202/403/404 | 202 | PASS |

### API-037: GET /api/v1/share/previews/{inviteToken}
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 102 | 200 | 200 | PASS |
| 종료 103 | 200 | 200 | PASS |
| 없는 토큰(기본 미리보기 기대) | 200 | 200 | PASS |
| 멈춘 106(기본 미리보기 기대) | 200 | 200 | PASS |

### API-038: POST /api/v1/share/photos
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 JPEG GIFT | 201 | 201 | PASS |
| 정상 PNG PURCHASE | 201 | 201 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 텍스트 파일 → 415 | 415 | 415 | PASS |
| 가짜 jpg(내용이 이미지 아님) | 415/422 | 422 | PASS |
| 11MB 초과 → 413 | 413 | 413 | PASS |
| purpose 허용 밖 | 422 | 422 | PASS |
| purpose 누락 | 422 | 422 | PASS |
| file 누락 | 422 | 422 | PASS |
| 정상 PURCHASE 사진(103 소유) | 201 | 201 | PASS |

### API-039: PUT /api/v1/share/fundings/{fundingId}/closing-card
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 103 | 200 | 200 | PASS |
| 정상: 사진 포함(105) | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 남의 펀딩 → 403 | 403 | 403 | PASS |
| 없는 펀딩 | 403/404 | 404 | PASS |
| 진행 중 102 → FUNDING_NOT_CLOSED | 409 | 409 | PASS |
| phraseId 허용 밖 | 422 | 422 | PASS |
| phraseId 누락 | 422 | 422 | PASS |
| 형식 이상한 photoKey | 422 | 422 | PASS |
| 없는 photoKey | 422 | 422 | PASS |
| 남의 사진 키(105 카드 사진) | 422 | 422 | PASS |
| 방금 올린 구매 사진 키 연결 | 200 | 200 | PASS |
| 선물 사진(GIFT) 키를 카드에 연결 | 422 | 422 | PASS |

### API-040: GET /api/v1/share/invitations/{inviteToken}/closing-card
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 103 | 200 | 200 | PASS |
| 정상 105(사진 포함) | 200 | 200 | PASS |
| 카드 없음(104 저장 전) | 200/404 | 200 | PASS |
| 진행 중 102 | 404 | 404 | PASS |
| 없는 토큰 | 404 | 404 | PASS |
| 멈춘 106 | 404 | 404 | PASS |

### API-041: POST /internal/v1/share/jobs/photo-cleanup
| 케이스 | 기대 | 실제 | 판정 |
|--------|------|------|------|
| 정상 | 200 | 200 | PASS |
| 토큰 없음 | 401 | 401 | PASS |
| 토큰 틀림 | 401 | 401 | PASS |
| 프록시 경유 차단 | 404 | 404 | PASS |

## 실패 상세
### F-01 숫자 칸이 문자열 · 불리언을 받아들임 (낮음, funding 서비스)
- 증상: 명세가 `integer`인 금액 칸에 `"50000"`(숫자 모양 문자열)나 `true`를 보내면 422 대신 정상 처리됨. `true`는 1원으로 저장됨  
  (`"abc"` · `1000.5`는 422로 잘 막힘)  
- 영향 API: API-006 가격, API-008 목표 금액, API-015 입금 금액, API-018 금액 확인, API-020 신고 금액(수정 API-022도 같은 구조로 보임, 미확인)  
- 원인 추정: 입력 검사 도구(pydantic)의 기본 느슨 모드. 금액 필드를 엄격 정수(`StrictInt`)로 지정하면 해결  
- 위험도: 금액 범위(1원 ~ 100만 원)는 그대로 검사되어 금전 피해는 없음. 명세 · 화면 계약과의 불일치임  
- 재현:
```bash
curl -s -X POST "http://localhost:8080/api/v1/invitations/wmtest-invite-102-open-0000000001/reports" \
  -H 'Content-Type: application/json' \
  -d '{"reportId":"<새 UUID>","nickname":"a","amount":"5000"}'   # 기대 422, 실제 201
curl -s -X POST "http://localhost:8080/api/v1/invitations/wmtest-invite-102-open-0000000001/amount-check" \
  -H 'Content-Type: application/json' -d '{"amount":true,"method":"CUSTOM"}'   # 기대 422, 실제 200
curl -s -X PATCH "http://localhost:8080/api/v1/fundings/$FUNDING_ID/target" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"targetAmount":"100000"}'   # 작성 중 펀딩, 기대 422, 실제 200
```

### F-02 로컬 프록시가 동시 접속 10개 안팎에서 간혹 연결을 거부함 (낮음, 로컬 프록시 `tools/local-gateway`)
- 증상: 같은 순간 10개 요청을 보내면 가끔 1개가 `Failed to connect to localhost:8080 ... Could not connect to server`(5ms 안에 거부).  
  재현율: 10개 동시 x 1회를 6번 되풀이했을 때 3번, 통합 시험 5회 중 3회(최종 실행도 30건 중 2건 거부)  
- 원인 추정: `tools/local-gateway/local_gateway/server.py`가 `ThreadingHTTPServer`를 기본값으로 써서 접속  
  대기줄(`request_queue_size`)이 5.  
  운영 Gateway(EXT-09)가 아니라 로컬 대체 도구의 문제이며, 화면이 동시에 여러 API를 부르면 드물게 실패할 수 있음  
- 담당: 데브-백. 조치 후보: 서버 클래스의 `request_queue_size`를 128 등으로 올림  
- 재현:
```bash
for r in 1 2 3 4 5 6; do
  seq 1 10 | xargs -P10 -I{} curl -s -o /dev/null -w '%{http_code} %{errormsg}\n' \
    http://localhost:8080/api/v1/invitations/wmtest-invite-102-open-0000000001 | grep -v '^200'
done   # 000 Failed to connect ... 이 간헐적으로 출력됨
```

실패 케이스 원본 목록:
| API | 케이스 | 기대 | 실제 | 사유 |
|-----|--------|------|------|------|
| API-008 | 문자열 금액 | 422 | 200 | 상태코드 기대 [422] 실제 200 |
| API-006 | 가격 숫자 문자열 "50000" | 422 | 200 | 상태코드 기대 [422] 실제 200 |
| API-018 | 금액 숫자 문자열 "1000" | 422 | 200 | 상태코드 기대 [422] 실제 200 |
| API-020 | 금액 숫자 문자열 "5000" | 422 | 201 | 상태코드 기대 [422] 실제 201 |
| API-020 | 금액 true(불리언) | 422 | 201 | 상태코드 기대 [422] 실제 201 |
| API-018 | 금액 true(불리언) | 422 | 200 | 상태코드 기대 [422] 실제 200 |
| API-015 | 금액 숫자 문자열 "20000" | 422 | 201 | 상태코드 기대 [422] 실제 201 |
| API-017 | 프록시 동시 접속 10개 x 3회(조회) | 200 | 0 | 200이 아닌 응답 2/30건, 코드 [0] (000 = 연결 거부) |

## 관찰 사항 (결함으로 세지 않음)
- 받음 확인을 마친 주인공(105)이 다시 로그인하면 `GIFT_CREATE`로만 안내되고, 같은 계정이 새 초안을 만들면 `YEARLY_LIMIT` 409임.  
  카드 · 탈퇴 입구 공백은 알려진 설계 공백(담당자 판단 대기)으로 이번 판정에서 제외함  
- 주인공 별명에 공백만 넣어도 펀딩 초안이 만들어짐(명세는 길이 1 ~ 20만 요구). 친구 별명은 공백만이면 `NICKNAME_REQUIRED`라 기준이 다름  
- 탈퇴(204)한 계정의 JWT는 만료(7일) 전까지 프록시를 통과함. 서비스는 펀딩을 404로 돌려줌. 토큰 폐기 규칙이 설계에 없어 참고만 함  
- `/health`는 명세 밖이라 시험 대상에서 제외함  
- 서비스 로그의 `--- Logging error ---`는 알려진 문제라 판정에서 제외함  

## 확인된 정책 · 동작
- 친구용 응답(초대 요약 · 금액 확인 · 받을 곳 · 신고 결과 · 내 신고 · 미리보기 · 마무리 카드)에 금지 필드 0건(D-04 통과)  
- 위조 `X-Member-Id`는 프록시가 버림(JWT 없이 401, JWT + 위조 헤더는 JWT 회원 기준), `/internal`은 프록시 경유 시 404  
- 수정 토큰: 없음 · 틀림 · 다른 신고용은 403, 수정 3회 초과는 409 `EDIT_LIMIT_REACHED`  
- 동시 신고 10건(서비스 8082 직접, 목표까지 5건 필요): 정확히 5건 저장 · `CLOSED_GOAL` · 합계 80,000원 · 나머지 409(초과 저장 없음)  
- 횟수 제한(켠 상태): RL-01 받을 곳 열람 11번째 429, RL-02 신고 21번째 429, RL-04 로그인 31번째 429, `Retry-After` 헤더 확인,  
  `amount-check` 25회 모두 200(제한 대상 아님). RL-03 사진 올리기 20회 초과는 시험하지 않음(미검증)  

## 미검증
- 진짜 카카오 로그인(대역으로만 시험) · 진짜 AWS(KMS · S3 · CloudFront · SSM · Secrets Manager) 실호출  
- RL-03 사진 올리기 횟수 제한(429), 사진 `HEIC`·`WEBP` 형식과 10MB 경계 값 직전 파일(11MB 초과만 확인), 사진 정리 작업의 실제 삭제 대상 확인  
- 마감 주기 작업이 시간 경과로 상태를 바꾸는 흐름(작업 호출 200과 시드 112 기준 마감 표시만 확인), 탈퇴 재시도 작업의 실패 복구 경로  
- `POST .../open`의 `ACTIVE_FUNDING_EXISTS` · `DEADLINE_PASSED` 409(연 펀딩이 있는 상태로 다른 초안을 열 수 없는 구조라 API로 도달 불가, 단위  
  시험으로 확인된 영역)  
- 수정 API(API-022)의 숫자 문자열 허용 여부, 운영자 인증 방식(물리 설계 미확정이라 `X-Operator-Id` 값만 확인), 부하 · 성능  
- 프론트 화면과의 연동, 휴대폰 · 카카오톡 안 브라우저  

## 요약 수치
- 전체 API 수: 41개  
- PASS: 35개 / FAIL: 6개 (PASS율 85%)  
- 케이스: 360건 중 PASS 352건 / FAIL 8건  

## 수정 후 재시험 (2026-12-12, 데브-백)
### 조치
| 항목 | 원인 | 조치 | 시험 |
|------|------|------|------|
| F-01 숫자 칸 느슨함 | 입력 검사 도구의 느슨한 변환(문자열 · 불리언을 숫자로 받음) | funding 요청 모델의 금액 · 인원 칸을 `StrictInt`, 불리언 칸을 `StrictBool`로 지정(`funding/app/application/models.py`) | `funding/tests/test_request_strict_types.py` 97건 |
| F-02 동시 접속 거부 | 접속 대기줄 기본값 5 | `GatewayServer`로 대기줄 128 지정(`tools/local-gateway/local_gateway/server.py`) | `test_server.py` 2건(40개 동시 접속 거부 0) |
| 로그 오류 | 마스킹 필터가 `record.args`를 비워 uvicorn 접근 로그 포맷이 깨짐 | member · share 필터가 문자열 인자만 가리고 구조 유지. 키와 값이 나뉜 경우에만 메시지를 가리고 인자를 비움 | 각 서비스 `test_logging_and_unit_of_work.py` 2건 추가 |

- F-01 점검 범위: 수정 대상은 API-006 · 008 · 014(바로잡기 금액) · 015 · 018 · 020 · 022와 불리언 칸 2개(`ruleAcknowledged` ·  
  `ownerConfirmed`). member · share 요청 모델에는 숫자 · 불리언 칸이 없고 문자열 칸은 숫자를 받지 않아 수정 불필요  
- 참고 항목 판단: 주인공 별명이 공백만인 초안 생성은 명세(`minLength` 1)와 설계 문서에 공백 금지 규칙이 없어 고치지 않음.  
  (친구 별명은 도메인이 앞뒤 공백을 지우고 1자 이상 검사 중) 탈퇴 계정 JWT 만료 전 통과와 105 YEARLY_LIMIT는 설계 판단이라 고치지 않음  

### 케이스별 재시험 (프록시 8080, 횟수 제한 끔, 재현 스크립트로 실행)
| 원 케이스 | 기대 | 실제 | 판정 |
|-----------|------|------|------|
| API-006 가격 문자열 "50000" | 422 | 422 | PASS |
| API-008 목표 금액 문자열 "100000" | 422 | 422 | PASS |
| API-015 입금 금액 문자열 "20000" | 422 | 422 | PASS |
| API-018 금액 문자열 "1000" | 422 | 422 | PASS |
| API-018 금액 true | 422 | 422 | PASS |
| API-020 신고 금액 문자열 "5000" | 422 | 422 | PASS |
| API-020 신고 금액 true | 422 | 422 | PASS |
| 프록시 동시 접속 10개 x 5회(조회, 50건) | 200 x 50 | 200 x 50, 연결 거부 0 | PASS |
| 정상 값(정수) 회귀: API-006 200 · API-020 201 | 200 / 201 | 200 / 201 | PASS |

- 서비스 로그: 재시험 중 3개 서비스 로그의 `Logging error` 0건. `python tools/verify-local.py` 10/10 통과  
- 단위 시험: member 102 · funding 238 · share 125 · local-gateway 88 통과(실패 0)  
- 시험 뒤 `python test-data/load.py`로 시드를 다시 적재하고 `run-local.py stop`으로 종료함  
- 결과: 케이스 360건 중 FAIL 8건 모두 PASS로 바뀜(PASS 360건). 이 재시험은 FAIL 8건과 회귀만 다시 돌렸고 전체 360건을 재실행하지는 않음  

## E2E D2 분석 (TC-23 "확인 안 됨" 되돌리기 422, 재테스트 1회차)
- 판정: 설계 공백. 서버 결함도 화면 호출 오류만도 아님  
  - 화면 설계(uiux_20261209.md L26 · 12번 화면): "확인 안 됨"을 누른 줄은 다시 누르면 되돌림  
  - API 설계(funding-api.yaml 정정 요청 `type`): `AMOUNT_FIX` · `UNCONFIRMED` 두 값뿐이며 되돌리기 종류가 없음.  
    시퀀스(funding-정정.puml) · 클래스(funding.puml)도 같음. 명세에 확인 안 됨 신고의 금액 바로잡기는 422로 적혀 있음  
  - 서버(`correction_service.create_correction`)는 설계 그대로 동작: 확인 안 됨 신고의 `AMOUNT_FIX`는 `VALIDATION_FAILED`(422)  
  - 화면(MyFundingPage.tsx 되돌리기 버튼)은 설계에 없는 `AMOUNT_FIX`로 대신 호출하고 있어 항상 422가 됨
- 재현(프록시 8080, 시드 103 펀딩, 주인공 로그인):  
  - `UNCONFIRMED` 표시 200 → 같은 신고에 `{"type":"AMOUNT_FIX","amount":10000}` 422 VALIDATION_FAILED  
  - `{"type":"ACTIVE"}` 422(허용되지 않는 값). 이미 표시된 신고에 `UNCONFIRMED` 재호출은 200(멱등, 합계 변화 없음)
- 조치: 설계 공백이라 서버 · 화면 모두 고치지 않음. 방안 2개  
  - 방안 A(권장): 정정 `type`에 `RESTORE`(확인 안 됨 되돌리기) 추가. `amount` 없이 호출, 신고를 ACTIVE로 되돌리고 합계에 그 금액을 다시 더함,  
    정정 이력 1줄 추가. 화면은 되돌리기 버튼에서 `{ type: 'RESTORE' }` 호출. API · 시퀀스 · 클래스 설계 수정 필요(아키 승인),  
    서버 변경은 열거형 값 1개 + 분기 1개 + 테스트로 작음  
  - 방안 B: 서버 변경 없이 화면에서 "되돌리기" 제거(UIUX L26 · 10.2 수정). 실수는 "입금 더하기"(이름 · 금액 직접 입력)로 보완.  
    친구 이름이 중복 신고로 남아 목록이 지저분해지는 단점
- 확인: 재현 뒤 `python test-data/load.py`로 시드 복원, `run-local.py stop`으로 종료함. 서버 코드 변경 없음, pytest 재실행 불필요

### 구현 결과 (방안 A, RESTORE 추가, 2026-12-12)
- 담당자가 방안 A를 결정해 서버에 정정 `type: RESTORE`(확인 안 됨 되돌리기)를 추가함  
- 변경 파일  
  - `funding/app/domain/model.py`: `CorrectionKind.RESTORE` 추가  
  - `funding/app/application/models.py`: 요청 `type`에 `RESTORE` 허용  
  - `funding/app/domain/participation_rules.py`: `RESTORE`에 `amount`가 있으면 `VALIDATION_FAILED`(422)  
  - `funding/app/application/correction_service.py`: `RESTORE` 분기 추가. 허용 펀딩 상태 · 권한 · 기한 · 응답 형태는 `UNCONFIRMED`와 같은 경로를 씀  
  - `funding/alembic/versions/0002_allow_restore_correction.py`: `ck_report_correction_kind` 제약에 `RESTORE` 추가(0001 수정 없음)  
- 동작 규칙  
  - `UNCONFIRMED` 신고만 `ACTIVE`로 되돌리고 합계에 그 금액을 다시 더함. 정정 이력 1줄(`RESTORE`, 이전 값 없음 · 새 값 = 신고 금액)  
  - 이미 `ACTIVE`면 변경 · 이력 · 측정 기록 없이 200(`UNCONFIRMED` 반복과 같은 멱등)  
  - 측정 기록은 기존 이름 `CORRECTION_APPLIED`에 `choice = RESTORE`로 남김(새 이벤트 이름 없음)  
  - 합계는 기존 `UNCONFIRMED` · `AMOUNT_FIX`와 같이 현재 합계에 금액을 더하거나 빼서 같은 트랜잭션에서 갱신함  
- 시험(추가 3건 + 통합 1건 확장)  
  - `test_correction_restore_recovers_total`: 확인 안 됨 → 되돌리기로 합계 복구, 이력 · 목록 합계 확인  
  - `test_correction_restore_is_idempotent_on_active`: ACTIVE 신고 되돌리기 멱등, 반복해도 이력 2줄뿐  
  - `test_correction_restore_rejects_amount_and_bad_state`: `amount` 포함 422, 주인공 아님 404, 종료 전 409, 정정 기간 끝 409  
  - `test_sql_integration.py`: 실제 DB에서 `UNCONFIRMED` → `RESTORE` → `RESTORE`(제약 0002 통과 확인)  
- 결과: funding pytest 241 통과 · 3 skip · 4 deselected(통합), `pytest -m integration` 4 통과, mypy 오류 0,  
  ruff는 이번 변경분 오류 0(기존 `support.py` 줄 길이 1건은 이번 변경과 무관)  
- Alembic: `upgrade head`로 0001 → 0002 적용, 재실행은 변경 없이 성공, `alembic current` = 0002(head), DB 제약에 `RESTORE` 포함 확인  
- 실제 호출 확인(프록시 8080, 시드 103 펀딩, 신고 `...0003-000000103001`, 5,000원)  

| 순서 | 요청 본문 | 응답 | 합계 |
|------|-----------|------|------|
| 처음 | (목록 조회) | 200 | 160,000 |
| 1 | `{"type":"UNCONFIRMED"}` | 200, status UNCONFIRMED | 155,000 |
| 2 | `{"type":"RESTORE"}` | 200, status ACTIVE | 160,000 |
| 3 | `{"type":"RESTORE"}` 반복 | 200, 변화 없음 | 160,000 |
| 4 | `{"type":"RESTORE","amount":1000}` | 422 VALIDATION_FAILED | 160,000 |

  - 이력 표: `UNCONFIRMED`(5000 → 없음), `RESTORE`(없음 → 5000)만 남음. 측정 기록 `CORRECTION_APPLIED` choice `UNCONFIRMED` · `RESTORE`  
  - 시험 뒤 `python test-data/load.py`로 시드를 다시 적재하고 `run-local.py stop`으로 5개 모두 중지함(status DOWN 5/5)  
- 설계 문서 대조(아키 수정본: funding-api.yaml · funding.puml · funding-정정.puml · database/funding.md)  
  - 일치: 요청 enum `[AMOUNT_FIX, UNCONFIRMED, RESTORE]`, `amount` 없음, `amount` 포함 시 422 `VALIDATION_FAILED`, 응답 `{report, totalReported,  
    progressPercent, rules}`, ACTIVE 멱등 200(이력 · 기록 없음), `CORRECTION_APPLIED` 측정 기록, DB 제약에 `RESTORE` 포함  
  - 차이 1건: 시퀀스 문서는 "합계 다시 계산용 집계 조회"로 적었으나 서버는 기존 정정 분기와 같이 현재 합계에 더하고 빼는 방식임.  
    결과 값은 같고, 집계 재계산으로 바꿀지는 아키 판단 사항  
- 화면이 부를 호출: `POST /api/v1/fundings/{fundingId}/reports/{reportId}/corrections` 본문 `{ "type": "RESTORE" }`(amount 없음)  
