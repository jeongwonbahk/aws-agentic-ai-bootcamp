# AWS Agentic AI Bootcamp Projects

경북대학교 정부지원 **AWS Agentic AI 부트캠프** 과정에서 수행한 프로젝트 모음입니다.
AWS 서버리스(Lambda·API Gateway·DynamoDB·S3)와 생성형 AI(Amazon Bedrock, Strands SDK)를
활용한 에이전트 시스템을 직접 설계·구현했습니다.

> ⚠️ 배포 스크립트의 AWS 계정 ID·API 엔드포인트 등 식별 정보는 `<ACCOUNT_ID>`, `<API_ID>` 로 마스킹했습니다.

## 프로젝트

### 🍽️ chinese-menu — 메뉴판 AI 챗봇 (풀스택)
음식점 메뉴판을 위한 AI 추천·주문 챗봇. 가장 완성도 높은 과제.
- **프론트엔드**: React (`src/`) — 메뉴 추천 폼, 장바구니, 챗봇 UI
- **백엔드**: AWS Lambda + Strands SDK 에이전트 (`lambda/`) — Bedrock Claude 기반 응답, DynamoDB 대화 이력
- **인프라**: API Gateway HTTP API, S3 정적 호스팅 (`deploy*.sh`)

### 🏭 9팀 — 제조 A2A 멀티에이전트 시스템
"아침 생산회의 × 자동 견적/RFQ" 시나리오의 Agent-to-Agent 협업 시스템.
- `agent-source/` — coordinator + 자재·생산·구매·품질·공급사(A/B) 에이전트
- 발표자료 포함

### 📓 1일차 — Strands Agentic AI 실습
부트캠프 1일차 실습 노트북 (Strands 에이전트, Bedrock 파이프라인/스웜).
`Task.ipynb`, `jeongwon.ipynb` (출력은 정리됨).

### 🧪 happybanjum-lab — 에이전트 메모리 랩
에이전트 세션 메모리(AgentCore Memory) 실습 코드.

### 📦 mission-submit — 미션 제출본
메뉴 챗봇 인프라 배포 스크립트 및 메뉴 데이터.

### 📝 실습과제 — 개별 실습 과제
Lambda 핸들러 구현 과제 및 발표자료.

## 수료증 (Certificates)

부트캠프 기간(**2026.06.29 – 2026.07.08**) 중 이수한 과정의 수료증입니다. 원본 PDF는 [`certificates/`](certificates/) 폴더에 있으며, 아래 링크를 누르면 GitHub에서 바로 열립니다.

| 과정 | 수료일 | 발급기관 | 수료증 |
| --- | --- | --- | --- |
| **Agentic AI Foundations** | 2026.06.29 (1일) | AWS Training and Certification | [PDF](certificates/AWS_Agentic_AI_Foundations_2026-06-29.pdf) |
| **Developing on AWS** | 2026.07.02 (3일) | AWS Training and Certification | [PDF](certificates/AWS_Developing_on_AWS_2026-07-02.pdf) |
| **Developing Generative AI Applications on AWS** | 2026.07.06 (1회차, 07.03–07.06) · 2026.07.08 (2회차, 07.07–07.08) | AWS Training and Certification | [1회차 PDF](certificates/AWS_Developing_Generative_AI_Applications_2026-07-06.pdf) · [2회차 PDF](certificates/AWS_Developing_Generative_AI_Applications_2026-07-08.pdf) |
| **AWS Agent AI 몰입형 인재양성 교육프로그램** | 2026.07.08 (교육기간 06.29–07.08) | 스퀘어네트 주식회사 (Squarenet, powered by AWS) | [PDF](certificates/AWS_Agent_AI_몰입형_인재양성_교육프로그램_수료증_박정원.pdf) |

## 기술 스택
`AWS Lambda` · `API Gateway` · `DynamoDB` · `S3` · `Amazon Bedrock (Claude)` · `Strands SDK` · `React` · `Python`

---
박정원 (경북대학교 전자공학부 인공지능전공)
