# 🏮 황금루 중국집 메뉴판 + AI Agent 챗봇

S3 정적 호스팅 + Lambda(Strands) + API Gateway + DynamoDB + Amazon Bedrock

## 아키텍처

```
브라우저(S3) → API Gateway → Lambda(Strands Agent) → Bedrock Nova Lite
                                      ↕
                                  DynamoDB (세션별 대화 기록)
```

---

## 배포 전 필수: Bedrock 모델 액세스 활성화

1. AWS 콘솔 → **Amazon Bedrock** 검색
2. 왼쪽 메뉴 → **Model access** (모델 액세스)
3. **Manage model access** 클릭
4. **Amazon Nova Lite** 체크 → **Save changes**
5. Status가 **Access granted** 가 될 때까지 대기 (보통 1~2분)

> ⚠️ 이 단계를 건너뛰면 챗봇이 `AccessDeniedException` 오류를 반환합니다.

---

## 배포 순서

### 1. 사전 준비
```bash
# AWS CLI 연동 확인
aws sts get-caller-identity

# Node.js 패키지 설치 (최초 1회)
cd ~/Desktop/chinese-menu
npm install
```

### 2. 전체 배포 (한 번에)
```bash
cd ~/Desktop/chinese-menu
chmod +x deploy.sh
./deploy.sh
```

배포가 완료되면 터미널에 아래와 같이 출력됩니다:
```
🌏 웹사이트:       http://chinese-menu-XXXXXXXXXXXX.s3-website-us-east-1.amazonaws.com
🤖 API 엔드포인트: https://XXXXXXXXXX.execute-api.us-east-1.amazonaws.com/prod/chat
```

### 3. S3 URL 확인
```bash
# deployment-info.txt 파일에 저장됨
cat ~/Desktop/chinese-menu/deployment-info.txt

# 또는 AWS CLI로 직접 확인
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
echo "http://chinese-menu-${ACCOUNT_ID}.s3-website-us-east-1.amazonaws.com"
```

---

## 로컬 테스트

### React 앱 로컬 실행
```bash
cd ~/Desktop/chinese-menu
npm start
# http://localhost:3000 에서 확인
```

### Lambda 함수 직접 테스트
```bash
# 기본 메시지 테스트
aws lambda invoke \
  --function-name chinese-menu-agent \
  --payload '{"body":"{\"message\":\"짜장면 가격이 얼마야?\",\"session_id\":\"test-123\"}","requestContext":{"http":{"method":"POST"}}}' \
  --cli-binary-format raw-in-base64-out \
  response.json --region us-east-1

cat response.json
```

### API Gateway 직접 테스트
```bash
# deployment-info.txt에서 API_ENDPOINT 확인 후
API_ENDPOINT="https://XXXXXXXXXX.execute-api.us-east-1.amazonaws.com/prod/chat"

curl -X POST "${API_ENDPOINT}" \
  -H "Content-Type: application/json" \
  -d '{"session_id":"test-001","message":"짜장면 가격이 얼마야?"}'
```

### 대화 이력 테스트 ("아까 뭐 물어봤지?" 기능)
```bash
SESSION_ID="test-$(date +%s)"

# 첫 번째 질문
curl -X POST "${API_ENDPOINT}" \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"${SESSION_ID}\",\"message\":\"탕수육 가격이 얼마야?\"}"

# 두 번째 질문 (이력 확인)
curl -X POST "${API_ENDPOINT}" \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"${SESSION_ID}\",\"message\":\"내가 아까 무엇을 질문했지?\"}"
```

### DynamoDB 대화 이력 직접 조회
```bash
aws dynamodb query \
  --table-name chinese-menu-chat-history \
  --key-condition-expression "session_id = :sid" \
  --expression-attribute-values '{":sid":{"S":"test-001"}}' \
  --region us-east-1
```

---

## 프로젝트 구조

```
chinese-menu/
├── src/
│   ├── App.js          # 메인 메뉴판 컴포넌트
│   └── ChatBot.js      # 플로팅 챗봇 위젯 (신규)
├── lambda/
│   ├── handler.py      # Lambda 핸들러 (요청/응답 처리)
│   ├── agent.py        # Strands Agent (Bedrock Nova Lite)
│   ├── db_utils.py     # DynamoDB 유틸리티
│   └── requirements.txt
├── deploy.sh           # 전체 배포 스크립트
├── README.md
└── package.json
```

---

## 문제 해결

| 증상 | 원인 | 해결 |
|------|------|------|
| `AccessDeniedException` | Bedrock 모델 액세스 미활성화 | 위 "Bedrock 모델 액세스 활성화" 단계 수행 |
| CORS 오류 | API Gateway CORS 설정 문제 | deploy.sh 재실행 또는 API Gateway 콘솔에서 CORS 확인 |
| `Task timed out` | Lambda timeout 초과 | Lambda 콘솔에서 timeout을 60초로 확인 |
| 챗봇 응답 없음 | API_ENDPOINT 미설정 | `.env.production` 파일에 `REACT_APP_API_ENDPOINT` 설정 후 재빌드 |
| Layer 빌드 실패 | pip 버전 문제 | `pip install --upgrade pip` 후 재시도 |

---

## 리소스 삭제 (미션 종료 후)

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REGION="us-east-1"

# S3 버킷 비우기 및 삭제
aws s3 rm s3://chinese-menu-${ACCOUNT_ID} --recursive
aws s3 rb s3://chinese-menu-${ACCOUNT_ID}

# Lambda 함수 삭제
aws lambda delete-function --function-name chinese-menu-agent --region ${REGION}

# DynamoDB 테이블 삭제
aws dynamodb delete-table --table-name chinese-menu-chat-history --region ${REGION}

# API Gateway 삭제 (API_ID 확인 후)
API_ID=$(aws apigatewayv2 get-apis --region ${REGION} --query "Items[?Name=='chinese-menu-api'].ApiId" --output text)
aws apigatewayv2 delete-api --api-id ${API_ID} --region ${REGION}

# IAM 역할 삭제
aws iam delete-role-policy --role-name chinese-menu-lambda-role --policy-name chinese-menu-policy
aws iam delete-role --role-name chinese-menu-lambda-role
```
