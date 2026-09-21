# Morning Meeting RFQ - Agent Source Code

## Agent 목록

### 1. common.py
공통 유틸리티 함수
- `create_a2a_task()`: A2A 메시지 생성
- `invoke_lambda_agent()`: Lambda Agent 호출
- `cors_response()`: CORS 헤더 포함 응답

### 2. coordinator.py
회의 주재 Agent
- 생산/품질/자재 Agent 호출
- Bedrock으로 충돌 감지 및 브리핑 생성
- RFQ 발동 조건 판단

### 3. production_agent.py
생산 Agent
- 생산 계획 조회
- 진행 중인 계획 보고

### 4. quality_agent.py
품질 Agent
- 품질 데이터 조회
- 불량률 4% 이상 품목 필터링

### 5. material_agent.py
자재 Agent
- 재고 조회
- BOM 기반 소요량 계산
- 재고 부족 품목 감지

### 6. purchase_agent.py
구매 Agent
- RFQ 생성
- Supplier A/B Agent 호출
- 견적 비교 및 추천

### 7. supplier_a_agent.py
협력사 A Agent (저가/긴 납기)
- 가격표 조회
- 견적 응답 (7일 납기)

### 8. supplier_b_agent.py
협력사 B Agent (고가/짧은 납기)
- 가격표 조회
- 견적 응답 (3일 납기)

## 배포 위치
AWS Lambda Functions (us-east-1):
- morning-coordinator
- morning-production-agent
- morning-quality-agent
- morning-material-agent
- morning-purchase-agent
- morning-supplier-a-agent
- morning-supplier-b-agent

## A2A 통신 구조
```
Coordinator
    ├─> Production Agent
    ├─> Quality Agent
    ├─> Material Agent
    └─> Purchase Agent
            ├─> Supplier A Agent
            └─> Supplier B Agent
```

## 환경 변수
- ORDERS_TABLE
- INVENTORY_TABLE
- BOM_TABLE
- PRODUCTION_PLAN_TABLE
- QUALITY_TABLE
- SUPPLIER_CATALOG_TABLE
- AGENT_LOGS_TABLE
- QUOTES_TABLE
- BRIEFINGS_TABLE
- BEDROCK_MODEL_ID
- BEDROCK_REGION
