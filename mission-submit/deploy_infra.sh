#!/usr/bin/env bash
# ============================================================
#  인프라 배포: DynamoDB + API Gateway + 프런트 재배포
# ------------------------------------------------------------
#  실행 방법:
#    chmod +x deploy_infra.sh
#    ./deploy_infra.sh
#
#  전제:
#    - deploy_lambda.sh 로 Lambda(chinese-menu-chatbot)가 이미 배포됨
#    - AWS CLI 로그인 완료
#
#  ⚠️ Demo-lambda-role 은 공용 역할이므로 이 스크립트에서 절대 수정/삭제하지 않는다.
#  이 스크립트는 재실행해도 안전(idempotent)하도록 작성됨.
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ── 설정 변수 ───────────────────────────────────────────────────
REGION="us-east-1"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text --region "$REGION")"
FUNCTION_NAME="chinese-menu-chatbot"
LAMBDA_ARN="arn:aws:lambda:${REGION}:${ACCOUNT_ID}:function:${FUNCTION_NAME}"
TABLE_NAME="ChatHistory"
API_NAME="chinese-menu-chatbot-api"
ROUTE_KEY="POST /ask"
S3_BUCKET="chinese-menu-<ACCOUNT_ID>"          # 확실치 않으면 아래 체크에서 후보를 보여줌
FRONT_FILE="src/useChat.js"
BUILD_DIR="build"                               # CRA(react-scripts)=build, Vite 등=dist (자동 감지도 함)

echo "============================================"
echo " 인프라 배포 시작"
echo "  계정 : ${ACCOUNT_ID} / 리전 : ${REGION}"
echo "  함수 : ${FUNCTION_NAME}"
echo "  버킷 : ${S3_BUCKET}"
echo "============================================"

# ════════════════════════════════════════════════════════════════
# 1) DynamoDB (idempotent) — 없을 때만 생성
# ════════════════════════════════════════════════════════════════
echo ""
echo "[1/4] DynamoDB 테이블 '${TABLE_NAME}' 확인/생성..."
if aws dynamodb describe-table --table-name "$TABLE_NAME" --region "$REGION" > /dev/null 2>&1; then
  echo "      이미 존재 → 재사용"
else
  echo "      없음 → 생성"
  aws dynamodb create-table \
    --table-name "$TABLE_NAME" \
    --attribute-definitions \
        AttributeName=session_id,AttributeType=S \
        AttributeName=ts,AttributeType=S \
    --key-schema \
        AttributeName=session_id,KeyType=HASH \
        AttributeName=ts,KeyType=RANGE \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" > /dev/null
  echo "      활성화 대기..."
  aws dynamodb wait table-exists --table-name "$TABLE_NAME" --region "$REGION"
fi

# ════════════════════════════════════════════════════════════════
# 2) API Gateway (HTTP API, idempotent)
#    같은 이름의 API가 있으면 재사용, 없을 때만 create-api
# ════════════════════════════════════════════════════════════════
echo ""
echo "[2/4] API Gateway '${API_NAME}' 확인/생성..."

API_ID="$(aws apigatewayv2 get-apis --region "$REGION" \
  --query "Items[?Name=='${API_NAME}'].ApiId | [0]" --output text)"

if [ "$API_ID" = "None" ] || [ -z "$API_ID" ]; then
  echo "      API 없음 → create-api (CORS 포함)"
  API_ID="$(aws apigatewayv2 create-api \
    --name "$API_NAME" \
    --protocol-type HTTP \
    --cors-configuration AllowOrigins="*",AllowMethods="POST","OPTIONS",AllowHeaders="content-type","authorization" \
    --region "$REGION" \
    --query "ApiId" --output text)"
  echo "      생성된 ApiId=${API_ID}"
else
  echo "      기존 API 재사용 ApiId=${API_ID}"
fi

# ── 통합(integration): AWS_PROXY, payload 2.0 ────────────────────
INTEGRATION_ID="$(aws apigatewayv2 get-integrations --api-id "$API_ID" --region "$REGION" \
  --query "Items[?IntegrationUri=='${LAMBDA_ARN}'].IntegrationId | [0]" --output text)"

if [ "$INTEGRATION_ID" = "None" ] || [ -z "$INTEGRATION_ID" ]; then
  echo "      통합 없음 → create-integration"
  INTEGRATION_ID="$(aws apigatewayv2 create-integration \
    --api-id "$API_ID" \
    --integration-type AWS_PROXY \
    --integration-uri "$LAMBDA_ARN" \
    --payload-format-version "2.0" \
    --region "$REGION" \
    --query "IntegrationId" --output text)"
  echo "      생성된 IntegrationId=${INTEGRATION_ID}"
else
  echo "      기존 통합 재사용 IntegrationId=${INTEGRATION_ID}"
fi

# ── 라우트: POST /ask ────────────────────────────────────────────
ROUTE_ID="$(aws apigatewayv2 get-routes --api-id "$API_ID" --region "$REGION" \
  --query "Items[?RouteKey=='${ROUTE_KEY}'].RouteId | [0]" --output text)"

if [ "$ROUTE_ID" = "None" ] || [ -z "$ROUTE_ID" ]; then
  echo "      라우트 없음 → create-route '${ROUTE_KEY}'"
  aws apigatewayv2 create-route \
    --api-id "$API_ID" \
    --route-key "$ROUTE_KEY" \
    --target "integrations/${INTEGRATION_ID}" \
    --region "$REGION" > /dev/null
else
  echo "      기존 라우트 재사용 RouteId=${ROUTE_ID}"
fi

# ── 스테이지: $default (auto-deploy) ─────────────────────────────
if aws apigatewayv2 get-stage --api-id "$API_ID" --stage-name '$default' --region "$REGION" > /dev/null 2>&1; then
  echo "      스테이지 \$default 이미 존재 → 재사용"
else
  echo "      스테이지 \$default 생성 (auto-deploy)"
  aws apigatewayv2 create-stage \
    --api-id "$API_ID" \
    --stage-name '$default' \
    --auto-deploy \
    --region "$REGION" > /dev/null
fi

# ── Lambda 호출 권한 (이미 있으면 에러 무시하고 계속) ────────────
echo "      Lambda add-permission (apigateway invoke)..."
aws lambda add-permission \
  --function-name "$FUNCTION_NAME" \
  --statement-id "apigw-invoke-ask" \
  --action lambda:InvokeFunction \
  --principal apigateway.amazonaws.com \
  --source-arn "arn:aws:execute-api:${REGION}:${ACCOUNT_ID}:${API_ID}/*/*" \
  --region "$REGION" > /dev/null 2>&1 || echo "      (권한이 이미 있어 스킵)"

# ── 최종 엔드포인트 조립 ($default 스테이지는 경로에 스테이지명 없음) ──
API_BASE="$(aws apigatewayv2 get-api --api-id "$API_ID" --region "$REGION" \
  --query "ApiEndpoint" --output text)"
API_URL="${API_BASE}/ask"
echo "      엔드포인트: ${API_URL}"

# ════════════════════════════════════════════════════════════════
# 3) 스모크 테스트 — 통과해야만 프런트 교체로 진행
# ════════════════════════════════════════════════════════════════
echo ""
echo "[3/4] 스모크 테스트 (curl POST ${API_URL})..."
SMOKE_RESP="$(curl -s -X POST "$API_URL" \
  -H 'content-type: application/json' \
  -d '{"question":"탕수육 뭐야?","sessionId":"smoke-1"}')"
echo "      응답: ${SMOKE_RESP}"

if echo "$SMOKE_RESP" | grep -q '"answer"'; then
  echo "      ✅ answer 확인 → 프런트 교체 진행"
else
  echo "      ❌ answer 없음 → 여기서 중단합니다."
  echo "      (API Gateway 연결 / Lambda 권한 / 모델 액세스를 확인하세요)"
  exit 1
fi

# ════════════════════════════════════════════════════════════════
# 4) 프런트 엔드포인트 교체 → 빌드 → S3 재배포
# ════════════════════════════════════════════════════════════════
echo ""
echo "[4/4] 프런트 교체 & 재배포..."

# 버킷 존재 확인 (없으면 후보 보여주고 중단)
if ! aws s3 ls "s3://${S3_BUCKET}" > /dev/null 2>&1; then
  echo "  ❌ 버킷 '${S3_BUCKET}' 을 찾을 수 없습니다. 후보 목록:"
  aws s3 ls | grep -iE "menu|chinese|bistro" || aws s3 ls
  echo "  스크립트 상단 S3_BUCKET 변수를 올바른 이름으로 수정 후 다시 실행하세요."
  exit 1
fi

# useChat.js 의 API_ENDPOINT 라인을 실제 엔드포인트로 치환 (원본 1회 백업)
[ -f "${FRONT_FILE}.bak" ] || cp "$FRONT_FILE" "${FRONT_FILE}.bak"
sed -i '' "s#^const API_ENDPOINT = .*#const API_ENDPOINT = '${API_URL}';#" "$FRONT_FILE"
echo "  ${FRONT_FILE} 엔드포인트 교체 완료:"
grep -n "const API_ENDPOINT" "$FRONT_FILE"

# 빌드
echo "  npm run build..."
CI=false npm run build --silent

# 빌드 산출물 디렉토리 확정 (CRA=build, Vite=dist)
OUT_DIR=""
if [ -d "$BUILD_DIR" ]; then
  OUT_DIR="$BUILD_DIR"
elif [ -d "dist" ]; then
  OUT_DIR="dist"
else
  echo "  ❌ 빌드 산출물 디렉토리(build/ 또는 dist/)를 찾을 수 없습니다."
  exit 1
fi
echo "  산출물: ${OUT_DIR}/"

# S3 동기화
echo "  aws s3 sync ${OUT_DIR}/ -> s3://${S3_BUCKET}/ (--delete)"
aws s3 sync "${OUT_DIR}/" "s3://${S3_BUCKET}/" --delete --region "$REGION"

# ── 최종 출력 ────────────────────────────────────────────────────
S3_URL="http://${S3_BUCKET}.s3-website-${REGION}.amazonaws.com"
echo ""
echo "============================================"
echo " 배포 완료"
echo "  🌏 사이트 URL : ${S3_URL}"
echo "  🤖 API 엔드포인트 : ${API_URL}"
echo "  📊 DynamoDB : ${TABLE_NAME}"
echo "  🔗 ApiId=${API_ID}  IntegrationId=${INTEGRATION_ID}"
echo "============================================"
