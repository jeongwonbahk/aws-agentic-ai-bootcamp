# 음식점 메뉴판 AI Agent 챗봇

S3에 배포한 레스토랑 메뉴판(React)에 **Strands 기반 AI Agent 챗봇**을 연결한 프로젝트입니다.
챗봇은 메뉴/가격/추천/알레르기 문의에 답하고, 세션별 대화를 DynamoDB에 기록해
**"내가 아까 무엇을 질문했지?"** 같은 과거 대화 조회에도 답합니다.

---

## 🌏 배포 URL

- **웹사이트 (S3)**: http://chinese-menu-<ACCOUNT_ID>.s3-website-us-east-1.amazonaws.com
- **API 엔드포인트 (API Gateway)**: `https://kfizxw20k9.execute-api.us-east-1.amazonaws.com/ask`

> ※ 실습 환경 초기화 시 URL/리소스 ID는 재배포 후 바뀔 수 있습니다.

---

## 🧩 사용한 AWS 서비스 (4종)

| 서비스 | 역할 |
|---|---|
| **S3** | React 메뉴판을 정적 웹사이트로 호스팅 |
| **Lambda** | Strands Agent 실행 (Python 3.12). Bedrock Claude 호출 + 도구(툴) 처리 |
| **API Gateway** | HTTP API. 웹 → `POST /ask` → Lambda 프록시 연결 (CORS 포함) |
| **DynamoDB** | `ChatHistory` 테이블에 세션별 대화 기록 저장/조회 |

추가로 **Amazon Bedrock (Claude)** 를 LLM 백엔드로 사용합니다.

### 동작 흐름
```
브라우저(챗봇) ──POST /ask──▶ API Gateway ──▶ Lambda (Strands Agent)
                                                  │
                        ┌── get_chat_history ─────┤── Bedrock Claude (추론)
                        │   recommend_menu        │
                        │   get_menu              │
                        ▼                         ▼
                    DynamoDB(ChatHistory) ◀── 질문/답변 저장
```

### Agent 도구(@tool) 3종
- `get_chat_history(session_id)` — DynamoDB에서 과거 대화 조회 → "아까 뭐 물어봤지?" 응답
- `recommend_menu(people, allergies, budget)` — **알레르기 필터링을 코드에서 결정론적으로 처리** 후 예산·인원에 맞는 조합 추천
- `get_menu()` — 전체 메뉴 목록 반환

---

## 📁 제출 파일

| 파일 | 설명 |
|---|---|
| `lambda_handler.py` | Lambda 진입점 + Strands Agent + 도구 3종 + DynamoDB 저장 |
| `menu.json` | 메뉴 데이터 (Lambda와 같이 패키징됨) |
| `deploy_lambda.sh` | Lambda 함수 빌드·배포 (Strands 의존성 manylinux 빌드 포함) |
| `deploy_infra.sh` | DynamoDB + API Gateway 생성 + 프런트 재배포 (멱등성 보장) |

---

## ▶️ 실행 방법

전제: AWS CLI 로그인(`aws sts get-caller-identity` 동작), IAM 역할 `Demo-lambda-role` 존재, Bedrock Claude 모델 액세스 허용.

```bash
# 1) Lambda 배포 (Strands + Bedrock)
chmod +x deploy_lambda.sh
./deploy_lambda.sh

# 2) 인프라 배포 (DynamoDB + API Gateway + 프런트 재배포)
chmod +x deploy_infra.sh
./deploy_infra.sh
```

- `deploy_infra.sh` 는 스모크 테스트(`POST /ask`)를 먼저 돌려 `{"answer":...}` 응답을 확인한 뒤에만 프런트 교체·S3 배포로 진행합니다.
- 두 스크립트 모두 **재실행해도 안전(idempotent)** 하도록 작성되어 있습니다.

### 동작 확인
```bash
API="https://kfizxw20k9.execute-api.us-east-1.amazonaws.com/ask"
# 1턴
curl -s -X POST "$API" -H 'content-type: application/json' \
  -d '{"question":"가장 비싼 메뉴가 뭐야?","sessionId":"demo-1"}'
# 2턴 — 과거 대화 조회
curl -s -X POST "$API" -H 'content-type: application/json' \
  -d '{"question":"내가 아까 무엇을 질문했지?","sessionId":"demo-1"}'
```

---

## 🗺️ 리전
모든 리소스는 **us-east-1** 에 배포됩니다.
