#!/usr/bin/env bash
# ============================================================
#  Lambda 챗봇 함수 배포 자동화 스크립트
# ------------------------------------------------------------
#  실행 방법:
#    chmod +x deploy_lambda.sh
#    ./deploy_lambda.sh
#
#  전제:
#    - AWS CLI 로그인 완료(aws sts get-caller-identity 가 동작)
#    - IAM 역할 Demo-lambda-role 이 미리 존재
# ============================================================
set -euo pipefail

# ── 스크립트 위치를 프로젝트 루트로 고정 ────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ── 설정 변수 ───────────────────────────────────────────────────
REGION="us-east-1"
FUNCTION_NAME="chinese-menu-chatbot"
RUNTIME="python3.12"
HANDLER="lambda_handler.handler"
TIMEOUT=30
MEMORY=512

# 계정 ID 자동 조회 → 역할 ARN 구성
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text --region "$REGION")"
ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/Demo-lambda-role"

BUILD_DIR="${SCRIPT_DIR}/lambda_build"
ZIP_FILE="${SCRIPT_DIR}/chatbot.zip"

echo "============================================"
echo " Lambda 배포 시작"
echo "  계정   : ${ACCOUNT_ID}"
echo "  리전   : ${REGION}"
echo "  함수   : ${FUNCTION_NAME}"
echo "  역할   : ${ROLE_ARN}"
echo "============================================"

# ── 1) lambda_build 폴더 정리 후 재생성 ─────────────────────────
echo "[1/5] lambda_build 폴더 초기화..."
rm -rf "$BUILD_DIR" "$ZIP_FILE"
mkdir -p "$BUILD_DIR"

# ── 2) 의존성 설치 (Lambda 호환 빌드) ───────────────────────────
# strands-agents 는 rpds-py, pydantic-core 등 네이티브(.so) 의존성이 있어,
# macOS 에서 그냥 설치하면 Lambda(Amazon Linux x86_64)에서 import 에러가 납니다
# (예: "No module named 'rpds.rpds'").
# 그래서 Lambda 런타임(python3.12 / x86_64) 기준 휠을 강제로 받습니다.
echo "[2/5] 의존성 설치 (strands-agents, boto3 / manylinux x86_64)..."
python3 -m pip install strands-agents boto3 -t "$BUILD_DIR" \
  --platform manylinux2014_x86_64 --python-version 3.12 \
  --implementation cp --only-binary=:all: --upgrade

# ── 3) 핸들러 + 메뉴 데이터 복사 ────────────────────────────────
echo "[3/5] lambda_handler.py, menu.json 복사..."
cp "${SCRIPT_DIR}/lambda_handler.py" "$BUILD_DIR/"
cp "${SCRIPT_DIR}/src/data/menu.json" "$BUILD_DIR/"

# ── 4) 압축 (lambda_build 내부에서 zip) ─────────────────────────
echo "[4/5] chatbot.zip 생성..."
( cd "$BUILD_DIR" && zip -rq "$ZIP_FILE" . )
echo "      $(du -h "$ZIP_FILE" | cut -f1)  ->  $ZIP_FILE"

# ── 5) 함수 생성 또는 코드 업데이트 ─────────────────────────────
echo "[5/5] Lambda 배포..."
if aws lambda get-function --function-name "$FUNCTION_NAME" --region "$REGION" > /dev/null 2>&1; then
  echo "      기존 함수 발견 → 코드 업데이트"
  aws lambda update-function-code \
    --function-name "$FUNCTION_NAME" \
    --zip-file "fileb://${ZIP_FILE}" \
    --region "$REGION" > /dev/null
else
  echo "      함수 없음 → 새로 생성"
  aws lambda create-function \
    --function-name "$FUNCTION_NAME" \
    --runtime "$RUNTIME" \
    --handler "$HANDLER" \
    --role "$ROLE_ARN" \
    --timeout "$TIMEOUT" \
    --memory-size "$MEMORY" \
    --zip-file "fileb://${ZIP_FILE}" \
    --region "$REGION" > /dev/null
fi

echo "============================================"
echo " 배포 완료: ${FUNCTION_NAME}"
echo "============================================"
