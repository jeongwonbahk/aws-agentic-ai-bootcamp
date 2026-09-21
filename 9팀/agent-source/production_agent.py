import json
import os
import boto3
from common import create_a2a_task, log_a2a_task, cors_response, get_agent_card, decimal_to_float

dynamodb = boto3.resource('dynamodb')

def lambda_handler(event, context):
    """생산 Agent: 생산계획 및 가동 현황 보고"""

    # GET /agents/production - agent-card.json 반환
    if event.get('httpMethod') == 'GET':
        card = get_agent_card(
            name='Production Agent',
            description='생산계획 및 라인 가동 현황을 보고합니다',
            capabilities=['production_plan_analysis', 'line_status_report', 'capacity_calculation'],
            endpoint='/agents/production/report'
        )
        return cors_response(200, card)

    # POST /agents/production/report - 보고 실행
    body = json.loads(event.get('body', '{}'))
    request_task = body

    # 생산계획 테이블 조회
    table = dynamodb.Table(os.environ['PRODUCTION_PLAN_TABLE'])
    response = table.scan()
    plans = response.get('Items', [])

    # 활성 생산계획 분석
    active_plans = [p for p in plans if p.get('status') == 'active']

    production_summary = {
        'total_plans': len(active_plans),
        'plans': []
    }

    for plan in active_plans:
        plan_data = {
            'plan_id': plan['plan_id'],
            'product_code': plan['product_code'],
            'quantity': int(plan['quantity']),
            'duration_days': int(plan['duration_days']),
            'status': plan['status']
        }
        production_summary['plans'].append(plan_data)

    # 결과 생성
    result_payload = {
        'agent': 'production',
        'status': 'ok',
        'summary': production_summary,
        'message': f"{len(active_plans)}개 생산계획 진행 중" if active_plans else "진행 중인 생산계획 없음"
    }

    # A2A 응답 태스크 생성 및 로깅
    response_task = create_a2a_task(
        from_agent='production',
        to_agent=request_task.get('from_agent', 'coordinator'),
        task_type='report_result',
        payload=result_payload,
        task_id=request_task.get('task_id')
    )

    log_a2a_task(response_task)

    return cors_response(200, decimal_to_float(response_task))
