#!/usr/bin/env bash
# 프론트엔드 런타임 환경변수(frontend/public/runtime-env.js) 생성
# - 읽는 곳: 프로젝트 루트 .env (없으면 기본값 사용). 값은 이 스크립트에 적지 않음
# - API 진입 주소 우선순위: VITE_API_BASE_URL > (MOCK_MODE=true 이면 localhost:MOCK_PORT) > localhost:GATEWAY_PORT
# - 카카오 JavaScript 키(VITE_KAKAO_JS_KEY)는 비어 있어도 됨(미설정 기간: 공유는 링크 복사로 대체)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="${1:-$PROJECT_ROOT/.env}"
OUTPUT_FILE="$PROJECT_ROOT/frontend/public/runtime-env.js"

if [ ! -f "$ENV_FILE" ]; then
  echo "WARN: .env not found ($ENV_FILE), using defaults"
fi

get_env() {
  local key="$1" default="$2" value=""
  if [ -f "$ENV_FILE" ]; then
    value=$(grep -E "^${key}=" "$ENV_FILE" 2>/dev/null | head -1 | cut -d'=' -f2- | tr -d '\r' || true)
    value="${value%\"}"; value="${value#\"}"; value="${value%\'}"; value="${value#\'}"
  fi
  echo "${value:-$default}"
}

# JS 문자열에 넣기 전 백슬래시 · 큰따옴표 이스케이프
js_escape() {
  local v="$1"
  v="${v//\\/\\\\}"
  v="${v//\"/\\\"}"
  echo "$v"
}

APP_ENV=$(get_env "APP_ENV" "development")
MOCK_MODE=$(get_env "MOCK_MODE" "true")
MOCK_PORT=$(get_env "MOCK_PORT" "4010")      # Prism Mock 서버 기본 포트
GATEWAY_PORT=$(get_env "GATEWAY_PORT" "8080") # 로컬 API 진입(개발 프록시) 기본 포트
KAKAO_JS_KEY=$(get_env "VITE_KAKAO_JS_KEY" "")
API_BASE_URL=$(get_env "VITE_API_BASE_URL" "")

if [ -z "$API_BASE_URL" ]; then
  if [ "$MOCK_MODE" = "true" ]; then
    API_BASE_URL="http://localhost:${MOCK_PORT}"
  else
    API_BASE_URL="http://localhost:${GATEWAY_PORT}"
  fi
fi

mkdir -p "$(dirname "$OUTPUT_FILE")"
cat > "$OUTPUT_FILE" <<JS
window.__runtime_config__ = {
  APP_ENV: "$(js_escape "$APP_ENV")",
  API_BASE_URL: "$(js_escape "$API_BASE_URL")",
  KAKAO_JS_KEY: "$(js_escape "$KAKAO_JS_KEY")",
};
JS

echo "OK: $OUTPUT_FILE generated (MOCK_MODE=$MOCK_MODE)"
