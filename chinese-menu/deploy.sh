#!/bin/bash
# ============================================================
# 중국집 메뉴판 AI Agent 전체 배포 스크립트
# boto3 직접 Bedrock 호출 방식 - Layer 불필요
# 실행: chmod +x deploy.sh && ./deploy.sh
# ============================================================
set -e

REGION="us-east-1"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text --region ${REGION})
LAMBDA_FUNCTION_NAME="chinese-menu-agent"
DYNAMODB_TABLE="chinese-menu-chat-history"
API_NAME="chinese-menu-api"
S3_BUCKET="chinese-menu-${ACCOUNT_ID}"
ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/Demo-lambda-role"

echo "============================================"
echo "🚀 중국집 AI Agent 배포 시작"
echo "계정: ${ACCOUNT_ID} / 리전: ${REGION}"
echo "============================================"

# ── 1. DynamoDB 테이블 생성 ───────────────────────────────────
echo ""
echo "📦 [1/5] DynamoDB 테이블 생성 중..."

if aws dynamodb describe-table --table-name "${DYNAMODB_TABLE}" --region "${REGION}" > /dev/null 2>&1; then
  echo "  (이미 존재 - 스킵)"
else
  aws dynamodb create-table \
    --table-name "${DYNAMODB_TABLE}" \
    --attribute-definitions \
      AttributeName=session_id,AttributeType=S \
      AttributeName=timestamp,AttributeType=S \
    --key-schema \
      AttributeName=session_id,KeyType=HASH \
      AttributeName=timestamp,KeyType=RANGE \
    --billing-mode PAY_PER_REQUEST \
    --region "${REGION}" > /dev/null
  echo "  테이블 활성화 대기..."
  aws dynamodb wait table-exists --table-name "${DYNAMODB_TABLE}" --region "${REGION}"
fi

# TTL 설정 (7일 자동 삭제)
aws dynamodb update-time-to-live \
  --table-name "${DYNAMODB_TABLE}" \
  --time-to-live-specification "Enabled=true,AttributeName=ttl" \
  --region "${REGION}" > /dev/null 2>&1 || true

echo "  ✅ DynamoDB: ${DYNAMODB_TABLE}"

# ── 2. Lambda 함수 배포 (Layer 없이 zip만 사용) ───────────────
echo ""
echo "⚡ [2/5] Lambda 함수 배포 중..."

cd lambda
zip -j function.zip handler.py db_utils.py agent.py -q
echo "  function.zip 생성 완료 ($(du -sh function.zip | cut -f1))"

if aws lambda get-function --function-name "${LAMBDA_FUNCTION_NAME}" --region "${REGION}" > /dev/null 2>&1; then
  echo "  기존 함수 코드 업데이트..."
  aws lambda update-function-code \
    --function-name "${LAMBDA_FUNCTION_NAME}" \
    --zip-file fileb://function.zip \
    --region "${REGION}" > /dev/null
  aws lambda wait function-updated \
    --function-name "${LAMBDA_FUNCTION_NAME}" --region "${REGION}"
  aws lambda update-function-configuration \
    --function-name "${LAMBDA_FUNCTION_NAME}" \
    --timeout 60 \
    --memory-size 512 \
    --environment "Variables={DYNAMODB_TABLE=${DYNAMODB_TABLE},BEDROCK_MODEL_ID=us.amazon.nova-lite-v1:0}" \
    --region "${REGION}" > /dev/null
else
  echo "  새 함수 생성..."
  aws lambda create-function \
    --function-name "${LAMBDA_FUNCTION_NAME}" \
    --runtime python3.12 \
    --handler handler.lambda_handler \
    --role "${ROLE_ARN}" \
    --zip-file fileb://function.zip \
    --timeout 60 \
    --memory-size 512 \
    --environment "Variables={DYNAMODB_TABLE=${DYNAMODB_TABLE},BEDROCK_MODEL_ID=us.amazon.nova-lite-v1:0}" \
    --region "${REGION}" > /dev/null
  echo "  함수 활성화 대기..."
  aws lambda wait function-active \
    --function-name "${LAMBDA_FUNCTION_NAME}" --region "${REGION}"
fi

rm -f function.zip
cd ..
echo "  ✅ Lambda: ${LAMBDA_FUNCTION_NAME}"

# ── 3. API Gateway (HTTP API) 생성 ────────────────────────────
echo ""
echo "🌐 [3/5] API Gateway 생성 중..."

EXISTING_API_ID=$(aws apigatewayv2 get-apis \
  --region "${REGION}" \
  --query "Items[?Name=='${API_NAME}'].ApiId" --output text 2>/dev/null)

if [ -n "${EXISTING_API_ID}" ] && [ "${EXISTING_API_ID}" != "None" ] && [ "${EXISTING_API_ID}" != "" ]; then
  API_ID="${EXISTING_API_ID}"
  echo "  (기존 API 사용: ${API_ID})"
else
  API_ID=$(aws apigatewayv2 create-api \
    --name "${API_NAME}" \
    --protocol-type HTTP \
    --cors-configuration AllowOrigins="*",AllowMethods="POST","OPTIONS",AllowHeaders="Content-Type","Authorization" \
    --region "${REGION}" \
    --query "ApiId" --output text)
  echo "  API 생성: ${API_ID}"

  LAMBDA_ARN="arn:aws:lambda:${REGION}:${ACCOUNT_ID}:function:${LAMBDA_FUNCTION_NAME}"

  INTEGRATION_ID=$(aws apigatewayv2 create-integration \
    --api-id "${API_ID}" \
    --integration-type AWS_PROXY \
    --integration-uri "${LAMBDA_ARN}" \
    --payload-format-version "2.0" \
    --region "${REGION}" \
    --query "IntegrationId" --output text)

  aws apigatewayv2 create-route \
    --api-id "${API_ID}" \
    --route-key "POST /chat" \
    --target "integrations/${INTEGRATION_ID}" \
    --region "${REGION}" > /dev/null

  aws apigatewayv2 create-stage \
    --api-id "${API_ID}" \
    --stage-name "prod" \
    --auto-deploy \
    --region "${REGION}" > /dev/null

  aws lambda add-permission \
    --function-name "${LAMBDA_FUNCTION_NAME}" \
    --statement-id "apigateway-prod" \
    --action lambda:InvokeFunction \
    --principal apigateway.amazonaws.com \
    --source-arn "arn:aws:execute-api:${REGION}:${ACCOUNT_ID}:${API_ID}/*/*" \
    --region "${REGION}" > /dev/null 2>/dev/null || true
fi

API_ENDPOINT="https://${API_ID}.execute-api.${REGION}.amazonaws.com/prod/chat"
echo "  ✅ API: ${API_ENDPOINT}"

# ── 4. React 앱 빌드 ──────────────────────────────────────────
echo ""
echo "⚛️  [4/5] React 앱 빌드 중..."

echo "REACT_APP_API_ENDPOINT=${API_ENDPOINT}" > .env.production
CI=false npm run build --silent
echo "  ✅ 빌드 완료"

# ── 5. S3 정적 웹호스팅 배포 ─────────────────────────────────
echo ""
echo "🪣 [5/5] S3 배포 중..."

if ! aws s3 ls "s3://${S3_BUCKET}" > /dev/null 2>&1; then
  aws s3 mb "s3://${S3_BUCKET}" --region "${REGION}"
fi

aws s3api put-public-access-block \
  --bucket "${S3_BUCKET}" \
  --public-access-block-configuration \
  "BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false"

cat > /tmp/bucket-policy.json << BUCKET_EOF
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::${S3_BUCKET}/*"
  }]
}
BUCKET_EOF

aws s3api put-bucket-policy --bucket "${S3_BUCKET}" --policy file:///tmp/bucket-policy.json
aws s3 website "s3://${S3_BUCKET}" \
  --index-document index.html --error-document index.html
aws s3 sync build/ "s3://${S3_BUCKET}" --delete --quiet

S3_URL="http://${S3_BUCKET}.s3-website-${REGION}.amazonaws.com"
echo "  ✅ S3: ${S3_URL}"

# ── 완료 ──────────────────────────────────────────────────────
echo ""
echo "============================================"
echo "🎉 배포 완료!"
echo "============================================"
echo "🌏 웹사이트:       ${S3_URL}"
echo "🤖 API 엔드포인트: ${API_ENDPOINT}"
echo "📊 DynamoDB:       ${DYNAMODB_TABLE}"
echo "⚡ Lambda:         ${LAMBDA_FUNCTION_NAME}"
echo ""
echo "⚠️  Bedrock 모델 액세스를 확인하세요!"
echo "   AWS 콘솔 > Bedrock > Model access > Amazon Nova Lite"
echo "============================================"

cat > deployment-info.txt << EOF
배포 정보 ($(date))
웹사이트 URL: ${S3_URL}
API 엔드포인트: ${API_ENDPOINT}
DynamoDB 테이블: ${DYNAMODB_TABLE}
Lambda 함수: ${LAMBDA_FUNCTION_NAME}
AWS 계정: ${ACCOUNT_ID}
리전: ${REGION}
EOF
echo "📄 deployment-info.txt 저장됨"
