# 백킹서비스 구성 결과 (wishmoa 로컬)

- 작성: 데브-백, 2026-12-11, `/npd:develop` Phase 1 / Step 3  
- 근거: `docs/develop/dev-plan.md` 3 · 10-2 · 10-6장, `docs/design/external-integrations.md` 3.1 · 7장  

## 1. 구성 요약

- 파일: `docker-compose.yml`(루트 단일), `docker/postgres/init/01-init-schemas.sh`, `docker/localstack/init/01-seed.sh`,  
  `docker/mock-gateway/default.conf`, `.env.example`(키 템플릿), `.env`(로컬 전용 값, Git 제외), `.gitattributes`(`*.sh` LF 고정)  
- 판정: PostgreSQL 사용, Redis 불필요, MQ 불필요(dev-plan 10-2). AI 서비스 SKIP(ai 프로파일 없음)  

| 서비스 | 프로파일 | 이미지 | 호스트 포트 | 용도 |
|--------|---------|--------|:----------:|------|
| postgres | 기본 | postgres:18-alpine | 5432 | 단일 DB `wishmoa`, 스키마 3개 |
| localstack | 기본 | localstack/localstack:4.9 | 4566 | KMS · S3 · SSM 대체(EXT-03 · 04 · 06) |
| prism-member | mock | stoplight/prism:5.14.2 | 4011 | member-api.yaml |
| prism-funding | mock | stoplight/prism:5.14.2 | 4012 | funding-api.yaml |
| prism-share | mock | stoplight/prism:5.14.2 | 4013 | share-api.yaml |
| mock-gateway | mock | nginx:1.27-alpine | 4010 | 경로 접두어로 위 3개에 분배. 프론트는 이 주소만 사용 |

- 이미지 선택 근거  
  - LocalStack `latest`는 라이선스 인증이 필요해 기동 불가 → 커뮤니티 4.9로 고정  
  - Prism `latest`(5.15.10)는 3개 명세 모두 `TypeError ... isPrimary`로 기동 실패 → 5.14.2로 고정(기동 확인)  
- Prism 3개 + nginx 1개로 나눈 이유: Prism은 문서 1개만 서비스하는데 프론트는 `MOCK_PORT` 하나로 3개 API를 호출함  
  (`tools/generate-runtime-env.sh`). 경로가 겹치지 않아(`/api/v1/members` · `/share` · `/fundings` · `/invitations`,  
  `/internal/v1/*`) 접두어 분배 가능  

## 2. DB 연결 정보

| 항목 | 값 |
|------|-----|
| host · port | localhost · 5432 (`DB_HOST` · `DB_PORT`) |
| database | `wishmoa` (`DB_NAME`) |
| 관리자 계정 | `wishmoa` (`DB_USER`, 비밀번호 `DB_PASSWORD`) |
| 서비스 계정 | `member_app` · `funding_app` · `share_app` (비밀번호 `APP_DB_PASSWORD`) |
| 스키마 | `member` · `funding` · `share`, 소유자는 각 서비스 계정, `search_path`도 자기 스키마로 고정 |
| DSN | `MEMBER_DB_DSN` · `FUNDING_DB_DSN` · `SHARE_DB_DSN` (`.env`). 서비스는 자기 것을 `DB_DSN`으로 받음 |

- 서비스 계정이 자기 스키마 소유자라 Alembic 마이그레이션을 서비스 계정으로 실행 가능(로컬 편의).  
  설계(`*-schema.md` 5장)는 운영에서 실행 계정에 DDL 권한이 없고 관리자 계정이 마이그레이션하는 구조라 **로컬과 운영이 다름**.  
  운영 권한 부여문(GRANT)은 테이블 생성 뒤 마이그레이션 단계에서 적용  
- 테이블은 만들지 않음(Alembic 담당, Step 2 · 이후). 초기화 스크립트는 DB 볼륨이 비어 있을 때만 실행됨  
  (스키마를 다시 만들려면 `docker compose down -v`)  
- PostgreSQL 18은 데이터 경로가 `/var/lib/postgresql`이라 볼륨을 그 경로에 마운트함  

## 3. LocalStack 시드

- KMS: 별칭 `alias/wishmoa-receiver-local`(`KMS_KEY_ID`)  
- S3: 버킷 `wishmoa-photo-local`(`PHOTO_BUCKET`), 리전 `ap-northeast-2`  
- SSM `/wishmoa/local/funding/`: 설계에서 값이 확정된 6개만 시드 — `target_min_amount` 50000, `target_max_amount` 1000000,  
  `amount_check_daily_limit` 150, `confirm_floor_amount` 100000, `report_edit_limit` 3, `job_batch_size` 500  
- 나머지 정책값 7개(`active_funding_limit` · `birthday_interval_days` · `birthday_max_days` · `participant_limit` ·  
  `correction_days` · `receiver_delete_days` · `report_retention_days`)는 설계에 값이 없어 넣지 않음.  
  funding 개발자가 값을 정해 `docker/localstack/init/01-seed.sh`에 추가 필요  
- SSM 조회는 경로 끝 `/` 없이 `--path /wishmoa/local/funding`으로 해야 목록이 나옴(LocalStack 동작).  
  앱에서 `GetParametersByPath` 호출 시 접두어 끝 슬래시 처리 주의. 서비스는 `AWS_ENDPOINT_URL=http://localhost:4566` 사용  
- 로컬 가짜 AWS 키가 필요하면 `AWS_ACCESS_KEY_ID=test`, `AWS_SECRET_ACCESS_KEY=test`(LocalStack 관례, 실제 키 아님)를  
  서비스 프로파일에서 주입. `.env`에는 넣지 않음  

## 4. 환경변수 반영 사항 (조정 요청 반영)

- `CORS_ALLOWED_ORIGINS=http://localhost:3000`을 `.env.example` · `.env`에 추가함  
- `SERVER_PORT`: 서비스 `run_api.py` 기본값이 컨테이너용 8080이라 루트 단일 `.env`에는 서비스별 값을 둘 수 없음.  
  `.env.example`에 `SERVER_PORT=8080`(컨테이너 기본)과 `MEMBER_PORT=8081` · `FUNDING_PORT=8082` · `SHARE_PORT=8083`을 둠.  
  **Step 6 실행 프로파일이 서비스별로 `SERVER_PORT=${MEMBER_PORT}` 식으로 주입**(예: `run-backend.py` 서비스별 환경)하고,  
  서비스 프로세스에 `.env`의 `SERVER_PORT=8080`이 그대로 들어가지 않게 해야 함(프로파일 값이 우선하도록 구성 필요)  
- 프론트 `tools/generate-runtime-env.sh`가 읽는 `MOCK_MODE`(기본 true) · `MOCK_PORT`(기본 4010) · `GATEWAY_PORT`(기본 8080) ·  
  `VITE_API_BASE_URL` · `VITE_KAKAO_JS_KEY`를 키로 추가함. `MOCK_PORT=4010`은 mock-gateway와 일치(경로 분배라 3개 API 모두 사용 가능).  
  `MOCK_MODE=false`로 바꾸면 `GATEWAY_PORT`(8080, 로컬 개발 프록시 자리)를 쓰며 프록시는 아직 없음  
- 프론트 개발자가 python 프로세스를 일괄 종료했다는 알림이 있었으나 본 작업은 python 프로세스를 쓰지 않음(영향 없음)  
- 외부 서비스 실제 키(카카오, JWT 서명 키, 내부 토큰 등)는 `.env`에 넣지 않음(빈 값 또는 키 없음).  
  `INTERNAL_TOKEN` · `JWT_SIGNING_KEY` · `EDIT_TOKEN_SECRET`은 팀이 직접 생성해 실행 프로파일에서 주입  

## 5. 기동 · 확인 명령과 실제 결과 (2026-12-11)

```bash
docker compose up -d                      # postgres + localstack
docker compose --profile mock up -d       # + prism 3개 + mock-gateway
docker compose --profile mock down        # 중지 (볼륨 유지, -v 는 데이터 삭제)
```

| 확인 | 명령 | 실제 결과 |
|------|------|----------|
| DB 버전 · 스키마 | `docker compose exec postgres psql -U wishmoa -d wishmoa -c "select nspname, pg_get_userbyid(nspowner) from pg_namespace where nspname in ('member','funding','share')"` | PostgreSQL 18.7, member/member_app, funding/funding_app, share/share_app |
| 서비스 계정 접속 | `member_app`로 `create table t`(search_path 기본) | `member.t` 생성됨(확인 뒤 삭제) |
| 스키마 격리 | `member_app`로 `create table funding.x` / `public.y` | 둘 다 `permission denied for schema` |
| S3 | `awslocal s3 ls` | `wishmoa-photo-local` |
| KMS | `awslocal kms list-aliases` | `alias/wishmoa-receiver-local` |
| SSM | `awslocal ssm get-parameters-by-path --path /wishmoa/local/funding` | 6개 |
| Prism 직접 | `curl -H "Authorization: Bearer x" -H "X-Member-Id: <uuid>" localhost:4010/api/v1/share/closing-card-phrases` | 200, `{"phrases":[{"phraseId":"THX-01",...}]}` |
| funding Mock | 같은 헤더로 `GET localhost:4010/api/v1/fundings/<uuid>` | 200 |
| 분배 | `GET localhost:4010/nope` / `.../invitations/abc123` | 404(분배표에 없음) / 422(토큰 길이 22자 미만, 명세 검증 응답) |

- 인증 헤더 없이 보호 API를 부르면 Prism이 401을 돌려줌(명세 `bearerAuth` 반영). 프론트는 Mock에서 헤더가 필요함  

## 6. MOCK 지원 변수

- Prism 서비스 3개(member · funding · share) + 분배 진입점 1개. 지원 변수 가능값은 `SINGLE`뿐이라 **`MOCK=SINGLE`**로 기록.  
  프론트 입장에서는 주소 1개(`MOCK_PORT` 4010)이므로 SINGLE과 같게 동작. 실제 Prism 인스턴스 수는 3개  

## 7. 미확인 · 주의

- 실제 AWS · 카카오 연동은 확인하지 않음(크리덴셜 미설정, LocalStack 대체)  
- LocalStack 4.9는 향후 지원 종료 가능성이 있는 커뮤니티 고정 버전  
- Windows에서 `*.sh`가 CRLF로 체크아웃되면 init이 실패하므로 `.gitattributes`를 함께 커밋해야 함  

## 8. 실행 프로파일 (Phase 1 / Step 6, 2026-12-11)

| 서비스 | 파일 | 포트 | 기동 후 `/health` | 서비스 계정 DB 접속 |
|--------|------|------|------------------|--------------------|
| member | `member/.run/member.run.xml` | 8081 | `{"status":"UP"}` | `member_app`, 스키마 `member`, `select 1` 성공 |
| funding | `funding/.run/funding.run.xml` | 8082 | `{"status":"UP"}` | `funding_app`, 스키마 `funding`, `select 1` 성공 |
| share | `share/.run/share.run.xml` | 8083 | `{"status":"UP"}` | `share_app`, 스키마 `share`, `select 1` 성공 |

- 검증: XML 파싱 3개 통과, `run-backend.py --list`에 3개 서비스와 포트 표시, 서비스별 기동 → health → `--stop` 후 포트 8081 ~ 8083 해제 확인  
- `Settings` 필수 필드 전부 프로파일에 매핑됨(member 24 · funding 19 · share 29개 `<env>`, 공통 `SERVER_PORT` · `PYTHONUNBUFFERED` 포함).  
  프로파일 값으로 `load_settings()` 조립 성공(비밀값 자리는 임시 값으로 대체해 확인)  
- `DB_DSN`에 로컬 전용 비밀번호가 들어 있음. `.env`의 `*_DB_DSN`과 같은 값이며 docker-compose 로컬 DB에서만 유효.  
  `AWS_ACCESS_KEY_ID` · `AWS_SECRET_ACCESS_KEY`는 LocalStack 관례값 `test`(실제 키 아님)  
- 비밀값은 `${이름}`으로 OS 환경변수를 참조하고 파일에는 값이 없음. 실행 셸에 없으면 `run-backend.py`가 빈 값으로 두고 경고를 냄  
  (`/health`는 `ApiSettings`만 써서 빈 값이어도 UP). `.env`는 `run-backend.py`가 읽지 않으므로 서비스 실제 기능 개발 시 셸에서 주입 필요  
  - 세 서비스 공통: `INTERNAL_TOKEN`(동일 값 필요)  
  - member: `KAKAO_REST_API_KEY` · `KAKAO_CLIENT_SECRET` · `KAKAO_ADMIN_KEY` · `JWT_SIGNING_KEY`  
  - funding: `EDIT_TOKEN_SECRET`  
- 안내서 5번(`alembic upgrade head`)은 ORM · Alembic 미사용(ADR-019)이라 해당 없음  
- 설계에 값이 없어 임의로 둔 로컬 값(개발자 확인 필요): `DELETION_RETRY_BATCH_SIZE` 100 · `DELETION_ALERT_THRESHOLD` 10 ·  
  `CLEANUP_BATCH_SIZE` 100 · `CLEANUP_GRACE_HOURS` 24 · `PHOTO_MAX_LONG_EDGE` 2048 · `PHOTO_JPEG_QUALITY` 85 ·  
  `POLICY_CACHE_SECONDS` · `CONTENT_CACHE_SECONDS` 60 · `ALLOWED_REDIRECT_URIS`(`/auth/kakao/callback`) ·  
  `INVITE_BASE_URL` · `PHOTO_BASE_URL` · `PHOTO_CDN_BASE_URL`(LocalStack S3 주소) · `CONTENT_PARAMETER_PREFIX`  
- `CONTENT_CONFIG_PATH`는 `$PROJECT_DIR$/share/config/content.json`을 가리키나 파일은 아직 없음(share 문구 구현 때 생성 필요)  
- `/health`만 확인했고 외부 연동(카카오 · KMS · S3 · SSM) 호출은 확인하지 않음  
