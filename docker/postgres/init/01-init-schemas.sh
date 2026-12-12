#!/bin/sh
# wishmoa 로컬 DB 초기화: 서비스별 계정(member_app 등)과 자기 스키마 생성 (DB 볼륨이 비어 있을 때 1회 실행)
# 테이블은 만들지 않음 (Alembic 마이그레이션이 서비스 계정으로 생성). 권한이 없으면 entrypoint가 source로 실행하므로 set -u, exit 사용 안 함
set -e
APP_DB_PASSWORD="${APP_DB_PASSWORD:-$POSTGRES_PASSWORD}"
for svc in member funding share; do
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
       -v svc="$svc" -v role="${svc}_app" -v pw="$APP_DB_PASSWORD" <<'SQL'
CREATE ROLE :"role" LOGIN PASSWORD :'pw';
CREATE SCHEMA :"svc" AUTHORIZATION :"role";
ALTER ROLE :"role" SET search_path = :"svc";
REVOKE ALL ON SCHEMA :"svc" FROM PUBLIC;
SQL
done
# 다른 서비스 스키마 접근 차단: PUBLIC 의 public 스키마 CREATE 권한 제거
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "REVOKE CREATE ON SCHEMA public FROM PUBLIC;"
