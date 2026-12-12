#!/bin/bash
# LocalStack ready 훅: KMS 키 · S3 사진 버킷 · SSM 정책값 시드 (로컬 개발 전용, 비밀값 아님)
set -e
REGION="${AWS_DEFAULT_REGION:-ap-northeast-2}"
BUCKET="${PHOTO_BUCKET:-wishmoa-photo-local}"
PREFIX="${POLICY_PARAMETER_PREFIX:-/wishmoa/local/funding/}"

# KMS (EXT-03): 별칭이 없을 때만 생성
if ! awslocal kms list-aliases --region "$REGION" | grep -q 'alias/wishmoa-receiver-local'; then
  KEY_ID=$(awslocal kms create-key --region "$REGION" --description "wishmoa receiver local" \
           --query KeyMetadata.KeyId --output text)
  awslocal kms create-alias --region "$REGION" --alias-name alias/wishmoa-receiver-local --target-key-id "$KEY_ID"
fi

# S3 (EXT-04)
awslocal s3api head-bucket --bucket "$BUCKET" 2>/dev/null || \
  awslocal s3api create-bucket --bucket "$BUCKET" --region "$REGION" \
    --create-bucket-configuration "LocationConstraint=$REGION"

# SSM (EXT-06): 설계 문서에 값이 확정된 정책값만 시드. 나머지는 funding 개발 단계에서 추가
put() { awslocal ssm put-parameter --region "$REGION" --name "${PREFIX}$1" --value "$2" --type String --overwrite >/dev/null; }
put target_min_amount 50000
put target_max_amount 1000000
put amount_check_daily_limit 150
put confirm_floor_amount 100000
put report_edit_limit 3
put job_batch_size 500
echo "[wishmoa] LocalStack seed done"
