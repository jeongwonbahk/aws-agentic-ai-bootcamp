import json
import os
import boto3
from common import create_a2a_task, log_a2a_task, cors_response, get_agent_card, decimal_to_float

dynamodb = boto3.resource('dynamodb')

def lambda_handler(event, context):
    """협력사 B Agent: 고가·짧은 납기 (3일)"""

    # GET /agents/supplier-b - agent-card.json 반환
    if event.get('httpMethod') == 'GET':
        card = get_agent_card(
            name='Supplier B Agent',
            description='협력사 B 수주 에이전트 (고가·짧은 납기)',
            capabilities=['quote_generation', 'price_lookup', 'lead_time_calculation'],
            endpoint='/agents/supplier-b/quote'
        )
        return cors_response(200, card)

    # POST /agents/supplier-b/quote - 견적 응답
    body = json.loads(event.get('body', '{}'))
    request_task = body

    rfq_payload = request_task.get('payload', {})
    item_code = rfq_payload.get('item_code')
    quantity = rfq_payload.get('quantity')

    # 가격표 조회
    table = dynamodb.Table(os.environ['SUPPLIER_CATALOG_TABLE'])
    response = table.get_item(
        Key={'supplier_id': 'supplier_b', 'item_code': item_code}
    )

    if 'Item' not in response:
        # 취급 품목 없음
        result_payload = {
            'supplier': 'supplier_b',
            'item_code': item_code,
            'available': False,
            'message': '취급 품목 없음'
        }
    else:
        catalog = response['Item']
        unit_price = float(catalog['unit_price'])
        lead_time_days = int(catalog['lead_time_days'])
        moq = int(catalog['moq'])

        # MOQ 체크
        if quantity < moq:
            adjusted_quantity = moq
            note = f"MOQ {moq}개로 조정"
        else:
            adjusted_quantity = quantity
            note = ""

        total_price = unit_price * adjusted_quantity

        result_payload = {
            'supplier': 'supplier_b',
            'supplier_name': catalog['supplier_name'],
            'item_code': item_code,
            'available': True,
            'unit_price': unit_price,
            'quantity': adjusted_quantity,
            'total_price': total_price,
            'lead_time_days': lead_time_days,
            'moq': moq,
            'note': note
        }

    # A2A 응답 태스크 생성 및 로깅
    response_task = create_a2a_task(
        from_agent='supplier_b',
        to_agent=request_task.get('from_agent', 'purchase'),
        task_type='quote_response',
        payload=result_payload,
        task_id=request_task.get('task_id')
    )

    log_a2a_task(response_task)

    return cors_response(200, decimal_to_float(response_task))
