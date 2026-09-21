import json
import os
import uuid
from datetime import datetime
import boto3
from common import create_a2a_task, log_a2a_task, cors_response, get_agent_card, decimal_to_float, invoke_lambda_agent, convert_floats_to_decimal

dynamodb = boto3.resource('dynamodb')
bedrock = boto3.client('bedrock-runtime', region_name=os.environ['BEDROCK_REGION'])

def detect_conflicts_with_bedrock(reports):
    """Bedrock으로 충돌 감지 및 조율안 생성"""
    prompt = f"""당신은 공장 생산회의 주재자입니다.

3개 부서의 보고를 받았습니다:

## 생산 Agent
{json.dumps(reports['production']['payload'], ensure_ascii=False, indent=2)}

## 품질 Agent
{json.dumps(reports['quality']['payload'], ensure_ascii=False, indent=2)}

## 자재 Agent
{json.dumps(reports['material']['payload'], ensure_ascii=False, indent=2)}

## 요청사항
1. 부서 간 충돌이 있는지 분석 (예: 재고 부족 vs 생산계획)
2. 충돌이 있다면 조율안 제시
3. RFQ가 필요한 자재 목록

JSON 형식으로만 답변하세요:
{{
  "has_conflict": true/false,
  "conflicts": [
    {{
      "item": "품목코드",
      "issue": "충돌 내용",
      "resolution": "조율안"
    }}
  ],
  "rfq_needed": [
    {{
      "item_code": "품목코드",
      "quantity": 수량,
      "reason": "사유"
    }}
  ]
}}"""

    try:
        response = bedrock.invoke_model(
            modelId=os.environ['BEDROCK_MODEL_ID'],
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 1500,
                'temperature': 0.3,
                'messages': [{'role': 'user', 'content': prompt}]
            })
        )

        result = json.loads(response['body'].read())
        content = result['content'][0]['text']

        # JSON 추출
        content = content.strip()
        if content.startswith('```'):
            lines = content.split('\n')
            content = '\n'.join(lines[1:-1])

        return json.loads(content)
    except Exception as e:
        print(f"Bedrock 충돌 감지 실패: {e}")
        # 폴백: 결정론적 충돌 감지
        conflicts = []
        rfq_needed = []

        material_payload = reports['material']['payload']
        if material_payload.get('status') == 'warning':
            for item in material_payload.get('low_stock_items', []):
                if item.get('conflict'):
                    conflicts.append({
                        'item': item['item_code'],
                        'issue': f"재고 {item['stock_days']}일치 vs 생산 {item['plan_days']}일",
                        'resolution': f"긴급 발주 필요: {item['shortage']}개"
                    })
                    rfq_needed.append({
                        'item_code': item['item_code'],
                        'quantity': item['shortage'],
                        'reason': '생산계획 대비 재고 부족'
                    })

        return {
            'has_conflict': len(conflicts) > 0,
            'conflicts': conflicts,
            'rfq_needed': rfq_needed
        }

def generate_briefing(reports, conflict_analysis, rfq_results):
    """Bedrock으로 아침 브리핑 생성"""
    prompt = f"""당신은 공장장을 위한 아침 브리핑을 작성하는 비서입니다.

## 부서 보고
- 생산: {reports['production']['payload']['message']}
- 품질: {reports['quality']['payload']['message']}
- 자재: {reports['material']['payload']['message']}

## 충돌 분석
{json.dumps(conflict_analysis, ensure_ascii=False, indent=2)}

## RFQ 처리 결과
{json.dumps(rfq_results, ensure_ascii=False, indent=2)}

## 작성 요구사항
1. 간결한 상황 요약 (3-5줄)
2. 주요 이슈 및 조율 사항
3. **담당자 결정 필요 항목** 명확히 표시
4. 금일 조치사항

한국어로 공식적이고 간결하게 작성하세요."""

    try:
        response = bedrock.invoke_model(
            modelId=os.environ['BEDROCK_MODEL_ID'],
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 2000,
                'temperature': 0.5,
                'messages': [{'role': 'user', 'content': prompt}]
            })
        )

        result = json.loads(response['body'].read())
        return result['content'][0]['text']
    except Exception as e:
        print(f"Bedrock 브리핑 생성 실패: {e}")
        # 폴백
        briefing = f"""# 아침 생산회의 브리핑

## 부서 현황
- 생산: {reports['production']['payload']['message']}
- 품질: {reports['quality']['payload']['message']}
- 자재: {reports['material']['payload']['message']}

## 주요 이슈
{chr(10).join([f"- {c['item']}: {c['issue']}" for c in conflict_analysis.get('conflicts', [])])}

## 담당자 결정 필요
{chr(10).join([f"- {r.get('item_code', 'N/A')} 발주 건 (Quote ID: {r.get('quote_id', 'N/A')})" for r in rfq_results if r.get('status') == 'PENDING_APPROVAL'])}
"""
        return briefing

def lambda_handler(event, context):
    """회의 주재 Agent: A2A 통신 총괄 및 브리핑 발행"""

    # GET /agents/coordinator - agent-card.json 반환
    if event.get('httpMethod') == 'GET':
        card = get_agent_card(
            name='Coordinator Agent',
            description='아침 생산회의 주재 - A2A 통신 총괄, 충돌 감지, 브리핑 발행',
            capabilities=['meeting_coordination', 'conflict_detection', 'rfq_orchestration', 'briefing_generation'],
            endpoint='/meeting/start'
        )
        return cors_response(200, card)

    # POST /meeting/start - 회의 소집
    print("=== 아침 생산회의 시작 ===")

    # 1. 소집·보고: 3개 에이전트에 report_request 발행
    agents = {
        'production': 'morning-production-agent',
        'quality': 'morning-quality-agent',
        'material': 'morning-material-agent'
    }

    reports = {}

    for agent_name, function_name in agents.items():
        task = create_a2a_task(
            from_agent='coordinator',
            to_agent=agent_name,
            task_type='report_request',
            payload={'target_date': datetime.utcnow().strftime('%Y-%m-%d')},
            task_id=str(uuid.uuid4())
        )
        log_a2a_task(task)

        print(f"{agent_name} Agent 호출 중...")
        result = invoke_lambda_agent(function_name, task)
        reports[agent_name] = result
        print(f"{agent_name}: {result['payload']['message']}")

    # 2. 충돌 감지 (Bedrock)
    print("\n충돌 감지 중...")
    conflict_analysis = detect_conflicts_with_bedrock(reports)

    if conflict_analysis['has_conflict']:
        print(f"충돌 감지: {len(conflict_analysis['conflicts'])}건")
        for conflict in conflict_analysis['conflicts']:
            print(f"  - {conflict['item']}: {conflict['issue']}")
    else:
        print("충돌 없음")

    # 3. RFQ 처리
    rfq_results = []

    if conflict_analysis.get('rfq_needed'):
        print(f"\nRFQ 발동: {len(conflict_analysis['rfq_needed'])}건")

        for rfq in conflict_analysis['rfq_needed']:
            task = create_a2a_task(
                from_agent='coordinator',
                to_agent='purchase',
                task_type='rfq_request',
                payload=rfq,
                task_id=str(uuid.uuid4())
            )
            log_a2a_task(task)

            print(f"  RFQ: {rfq['item_code']} {rfq['quantity']}개")
            result = invoke_lambda_agent('morning-purchase-agent', task)
            rfq_results.append(result['payload'])
            print(f"  결과: {result['payload']['status']}")

    # 4. 브리핑 발행
    print("\n브리핑 생성 중...")
    briefing_content = generate_briefing(reports, conflict_analysis, rfq_results)

    briefing_id = str(uuid.uuid4())
    briefing_data = {
        'briefing_id': briefing_id,
        'created_at': datetime.utcnow().isoformat() + 'Z',
        'reports': {k: v['payload'] for k, v in reports.items()},
        'conflict_analysis': conflict_analysis,
        'rfq_results': rfq_results,
        'briefing_content': briefing_content,
        'status': 'published'
    }

    briefings_table = dynamodb.Table(os.environ['BRIEFINGS_TABLE'])
    briefings_table.put_item(Item=convert_floats_to_decimal(briefing_data))

    print(f"브리핑 발행 완료: {briefing_id}")

    # Coordinator 완료 로그
    final_task = create_a2a_task(
        from_agent='coordinator',
        to_agent='system',
        task_type='report_result',
        payload={
            'briefing_id': briefing_id,
            'conflicts_detected': len(conflict_analysis.get('conflicts', [])),
            'rfqs_issued': len(rfq_results),
            'status': 'completed'
        },
        task_id=str(uuid.uuid4())
    )
    log_a2a_task(final_task)

    return cors_response(200, {
        'briefing_id': briefing_id,
        'conflicts': len(conflict_analysis.get('conflicts', [])),
        'rfqs': len(rfq_results),
        'message': '아침 생산회의 완료'
    })
