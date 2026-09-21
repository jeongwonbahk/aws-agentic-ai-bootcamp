import json
import os
import uuid
from datetime import datetime
import boto3
from common import create_a2a_task, log_a2a_task, cors_response, get_agent_card, decimal_to_float, invoke_lambda_agent, convert_floats_to_decimal

dynamodb = boto3.resource('dynamodb')
bedrock = boto3.client('bedrock-runtime', region_name=os.environ['BEDROCK_REGION'])

def generate_rfq_document(item_code, quantity, quotes_comparison):
    """Bedrock으로 RFQ 문서 생성"""
    prompt = f"""구매요청서(RFQ)를 작성해주세요.

## 요청 사항
- 품목: {item_code}
- 수량: {quantity:,}개
- 요청 배경: 생산계획 대비 재고 부족

## 견적 비교
{json.dumps(quotes_comparison, ensure_ascii=False, indent=2)}

## 작성 요구사항
1. 공식 구매요청서 양식
2. 협력사별 견적 비교표 포함
3. 추천 의견 (단가 vs 납기 트레이드오프)
4. 담당자 승인란 표시

한국어로 간결하게 작성하세요."""

    response = bedrock.invoke_model(
        modelId=os.environ['BEDROCK_MODEL_ID'],
        body=json.dumps({
            'anthropic_version': 'bedrock-2023-05-31',
            'max_tokens': 2000,
            'temperature': 0.3,
            'messages': [{'role': 'user', 'content': prompt}]
        })
    )

    result = json.loads(response['body'].read())
    content = result['content'][0]['text']
    return content

def lambda_handler(event, context):
    """구매 Agent: RFQ 발송·견적 취합·비교 (발주 확정 금지!)"""

    # GET /agents/purchase - agent-card.json 반환
    if event.get('httpMethod') == 'GET':
        card = get_agent_card(
            name='Purchase Agent',
            description='RFQ 발송 및 견적 비교 (Human-in-the-loop, 자동 발주 금지)',
            capabilities=['rfq_generation', 'quote_collection', 'price_comparison'],
            endpoint='/agents/purchase/rfq'
        )
        return cors_response(200, card)

    # POST /agents/purchase/rfq - RFQ 처리
    body = json.loads(event.get('body', '{}'))
    request_task = body

    rfq_payload = request_task.get('payload', {})
    item_code = rfq_payload.get('item_code')
    quantity = rfq_payload.get('quantity')
    needed_by = rfq_payload.get('needed_by', 'ASAP')

    print(f"RFQ 처리 시작: {item_code} {quantity}개")

    # 1. 협력사 A/B에 견적 요청 (병렬)
    rfq_request = {
        'item_code': item_code,
        'quantity': quantity,
        'needed_by': needed_by
    }

    suppliers = {
        'supplier_a': 'morning-supplier-a-agent',
        'supplier_b': 'morning-supplier-b-agent'
    }

    quotes = {}

    for supplier_id, function_name in suppliers.items():
        task = create_a2a_task(
            from_agent='purchase',
            to_agent=supplier_id,
            task_type='rfq_request',
            payload=rfq_request,
            task_id=str(uuid.uuid4())
        )
        log_a2a_task(task)

        try:
            response = invoke_lambda_agent(function_name, task)
            quotes[supplier_id] = response['payload']
            print(f"{supplier_id} 견적: {response['payload'].get('total_price', 'N/A')}")
        except Exception as e:
            print(f"{supplier_id} 견적 실패: {e}")
            quotes[supplier_id] = {'available': False, 'error': str(e)}

    # 2. 견적 비교표 작성
    comparison = {
        'item_code': item_code,
        'quantity': quantity,
        'quotes': []
    }

    for supplier_id, quote in quotes.items():
        if quote.get('available'):
            comparison['quotes'].append({
                'supplier': supplier_id,
                'supplier_name': quote.get('supplier_name', supplier_id),
                'unit_price': quote['unit_price'],
                'total_price': quote['total_price'],
                'lead_time_days': quote['lead_time_days'],
                'quantity': quote['quantity'],
                'note': quote.get('note', '')
            })

    # 3. 추천 로직 (결정론적)
    if len(comparison['quotes']) >= 2:
        # 가격 vs 납기 비교
        sorted_by_price = sorted(comparison['quotes'], key=lambda x: x['total_price'])
        sorted_by_lead_time = sorted(comparison['quotes'], key=lambda x: x['lead_time_days'])

        cheapest = sorted_by_price[0]
        fastest = sorted_by_lead_time[0]

        if cheapest['supplier'] == fastest['supplier']:
            recommendation = f"{cheapest['supplier_name']} (가격·납기 모두 유리)"
        else:
            price_diff = sorted_by_price[1]['total_price'] - cheapest['total_price']
            time_diff = sorted_by_lead_time[1]['lead_time_days'] - fastest['lead_time_days']

            recommendation = f"비용 우선: {cheapest['supplier_name']} (₩{price_diff:,} 절감) / 시간 우선: {fastest['supplier_name']} ({time_diff}일 단축)"
    else:
        recommendation = "견적 비교 불가"

    comparison['recommendation'] = recommendation

    # 4. RFQ 문서 생성 (Bedrock)
    try:
        rfq_document = generate_rfq_document(item_code, quantity, comparison)
    except Exception as e:
        print(f"Bedrock 문서 생성 실패: {e}")
        rfq_document = f"# RFQ 문서\n\n품목: {item_code}\n수량: {quantity}\n\n{json.dumps(comparison, ensure_ascii=False, indent=2)}"

    # 5. Quote 저장 (승인 대기 상태!)
    quote_id = str(uuid.uuid4())
    quote_data = {
        'quote_id': quote_id,
        'item_code': item_code,
        'quantity': quantity,
        'status': 'PENDING_APPROVAL',  # ← Human-in-the-loop!
        'comparison': comparison,
        'rfq_document': rfq_document,
        'created_at': datetime.utcnow().isoformat() + 'Z'
    }

    quotes_table = dynamodb.Table(os.environ['QUOTES_TABLE'])
    quotes_table.put_item(Item=convert_floats_to_decimal(quote_data))

    print(f"Quote 저장 완료: {quote_id}, 상태: PENDING_APPROVAL")

    # 6. 결과 반환
    result_payload = {
        'agent': 'purchase',
        'quote_id': quote_id,
        'status': 'PENDING_APPROVAL',
        'comparison': comparison,
        'message': f"견적 비교 완료 - 담당자 승인 필요 (Quote ID: {quote_id})"
    }

    response_task = create_a2a_task(
        from_agent='purchase',
        to_agent=request_task.get('from_agent', 'coordinator'),
        task_type='report_result',
        payload=result_payload,
        task_id=request_task.get('task_id')
    )

    log_a2a_task(response_task)

    return cors_response(200, decimal_to_float(response_task))
