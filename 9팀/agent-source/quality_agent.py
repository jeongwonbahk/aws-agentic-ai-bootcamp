import json
import os
import boto3
from common import create_a2a_task, log_a2a_task, cors_response, get_agent_card, decimal_to_float

dynamodb = boto3.resource('dynamodb')

def lambda_handler(event, context):
    """품질 Agent: 최근 불량률 및 품질 이슈 보고"""

    # GET /agents/quality - agent-card.json 반환
    if event.get('httpMethod') == 'GET':
        card = get_agent_card(
            name='Quality Agent',
            description='품질 데이터를 분석하여 불량률 및 이슈를 보고합니다',
            capabilities=['defect_rate_analysis', 'quality_issue_detection', 'inspection_report'],
            endpoint='/agents/quality/report'
        )
        return cors_response(200, card)

    # POST /agents/quality/report - 보고 실행
    body = json.loads(event.get('body', '{}'))
    request_task = body

    # 품질 테이블 조회
    table = dynamodb.Table(os.environ['QUALITY_TABLE'])
    response = table.scan()
    quality_items = response.get('Items', [])

    # 품질 이슈 분석 (불량률 4% 이상)
    quality_issues = []
    quality_normal = []

    for item in quality_items:
        defect_rate = float(item['defect_rate'])

        quality_data = {
            'item_code': item['item_code'],
            'defect_rate': defect_rate,
            'threshold': float(item.get('threshold', 4.0)),
            'period_days': int(item.get('period_days', 30))
        }

        if defect_rate >= 4.0:
            quality_issues.append(quality_data)
        else:
            quality_normal.append(quality_data)

    # 결과 생성
    status = 'warning' if quality_issues else 'ok'

    result_payload = {
        'agent': 'quality',
        'status': status,
        'issues': quality_issues,
        'normal_items': quality_normal,
        'message': f"불량률 4% 이상: {len(quality_issues)}건" if quality_issues else "품질 수준 정상"
    }

    # A2A 응답 태스크 생성 및 로깅
    response_task = create_a2a_task(
        from_agent='quality',
        to_agent=request_task.get('from_agent', 'coordinator'),
        task_type='report_result',
        payload=result_payload,
        task_id=request_task.get('task_id')
    )

    log_a2a_task(response_task)

    return cors_response(200, decimal_to_float(response_task))
