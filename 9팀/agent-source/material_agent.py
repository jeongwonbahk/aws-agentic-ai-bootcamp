import json
import os
import boto3
from common import create_a2a_task, log_a2a_task, cors_response, get_agent_card, decimal_to_float

dynamodb = boto3.resource('dynamodb')

def lambda_handler(event, context):
    """자재 Agent: 재고 현황 및 소진 예상 분석"""

    # GET /agents/material - agent-card.json 반환
    if event.get('httpMethod') == 'GET':
        card = get_agent_card(
            name='Material Agent',
            description='재고 및 BOM을 분석하여 자재 소진 예상일을 계산합니다',
            capabilities=['inventory_analysis', 'stock_depletion_forecast', 'bom_calculation'],
            endpoint='/agents/material/report'
        )
        return cors_response(200, card)

    # POST /agents/material/report - 보고 실행
    body = json.loads(event.get('body', '{}'))
    request_task = body

    # 재고 테이블 조회
    inventory_table = dynamodb.Table(os.environ['INVENTORY_TABLE'])
    inventory_response = inventory_table.scan()
    inventory_items = {item['item_code']: item for item in inventory_response.get('Items', [])}

    # BOM 테이블 조회
    bom_table = dynamodb.Table(os.environ['BOM_TABLE'])
    bom_response = bom_table.scan()
    bom_items = bom_response.get('Items', [])

    # 생산계획 테이블 조회
    plan_table = dynamodb.Table(os.environ['PRODUCTION_PLAN_TABLE'])
    plan_response = plan_table.scan()
    plans = [p for p in plan_response.get('Items', []) if p.get('status') == 'active']

    # 생산계획 기반 소요량 계산
    required_materials = {}

    for plan in plans:
        product_code = plan['product_code']
        quantity = int(plan['quantity'])
        duration = int(plan['duration_days'])

        # BOM에서 해당 제품의 부품 찾기
        for bom in bom_items:
            if bom['product_code'] == product_code:
                component = bom['component_code']
                qty_per_unit = int(bom['quantity_per_unit'])
                total_needed = quantity * qty_per_unit

                if component not in required_materials:
                    required_materials[component] = {
                        'total_needed': 0,
                        'duration_days': duration,
                        'products': []
                    }

                required_materials[component]['total_needed'] += total_needed
                required_materials[component]['products'].append({
                    'product': product_code,
                    'quantity': quantity,
                    'component_per_unit': qty_per_unit
                })

    # 재고 부족 분석
    low_stock_items = []
    normal_stock_items = []

    for item_code, inventory in inventory_items.items():
        current_stock = int(inventory['current_stock'])
        daily_usage = int(inventory['daily_usage'])

        # 재고 소진일 계산
        stock_days = current_stock / daily_usage if daily_usage > 0 else 999

        item_data = {
            'item_code': item_code,
            'current_stock': current_stock,
            'daily_usage': daily_usage,
            'stock_days': round(stock_days, 1)
        }

        # 생산계획과 비교
        if item_code in required_materials:
            needed = required_materials[item_code]['total_needed']
            plan_days = required_materials[item_code]['duration_days']

            item_data['plan_needs'] = needed
            item_data['plan_days'] = plan_days
            item_data['shortage'] = max(0, needed - current_stock)

            # 충돌 감지: 재고 일수 < 생산계획 일수
            if stock_days < plan_days:
                item_data['conflict'] = True
                low_stock_items.append(item_data)
            else:
                item_data['conflict'] = False
                normal_stock_items.append(item_data)
        else:
            # 생산계획에 없는 품목은 재고 일수만 체크
            if stock_days < 3:  # 3일 미만
                low_stock_items.append(item_data)
            else:
                normal_stock_items.append(item_data)

    # 결과 생성
    status = 'warning' if low_stock_items else 'ok'

    result_payload = {
        'agent': 'material',
        'status': status,
        'low_stock_items': low_stock_items,
        'normal_items': normal_stock_items,
        'required_materials': required_materials,
        'message': f"재고 부족 위험: {len(low_stock_items)}건" if low_stock_items else "재고 수준 정상"
    }

    # A2A 응답 태스크 생성 및 로깅
    response_task = create_a2a_task(
        from_agent='material',
        to_agent=request_task.get('from_agent', 'coordinator'),
        task_type='report_result',
        payload=result_payload,
        task_id=request_task.get('task_id')
    )

    log_a2a_task(response_task)

    return cors_response(200, decimal_to_float(response_task))
