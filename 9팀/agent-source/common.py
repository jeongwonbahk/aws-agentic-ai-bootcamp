import os
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Literal
import boto3
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
lambda_client = boto3.client('lambda', region_name='us-east-1')

def create_a2a_task(
    from_agent: str,
    to_agent: str,
    task_type: Literal['report_request', 'report_result', 'clarify_request', 'rfq_request', 'quote_response'],
    payload: Dict[str, Any],
    task_id: str = None
) -> Dict[str, Any]:
    """A2A 표준 태스크 스키마 생성"""
    return {
        'task_id': task_id or str(uuid.uuid4()),
        'from_agent': from_agent,
        'to_agent': to_agent,
        'type': task_type,
        'payload': payload,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    }

def log_a2a_task(task: Dict[str, Any]):
    """agent_logs 테이블에 A2A 메시지 저장"""
    table = dynamodb.Table(os.environ['AGENT_LOGS_TABLE'])
    table.put_item(Item=convert_floats_to_decimal(task))

def invoke_lambda_agent(function_name: str, task: Dict[str, Any]) -> Dict[str, Any]:
    """다른 Lambda 에이전트 직접 호출"""
    event = {
        'httpMethod': 'POST',
        'body': json.dumps(task)
    }

    response = lambda_client.invoke(
        FunctionName=function_name,
        InvocationType='RequestResponse',
        Payload=json.dumps(event).encode('utf-8')
    )

    result = json.loads(response['Payload'].read())

    # Lambda 프록시 응답에서 body 추출
    if 'body' in result:
        return json.loads(result['body'])
    return result

def convert_floats_to_decimal(obj):
    """DynamoDB Decimal 변환"""
    if isinstance(obj, float):
        return Decimal(str(obj))
    elif isinstance(obj, dict):
        return {k: convert_floats_to_decimal(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_floats_to_decimal(v) for v in obj]
    return obj

def decimal_to_float(obj):
    """Decimal을 JSON 직렬화 가능하게 변환"""
    if isinstance(obj, Decimal):
        return float(obj)
    elif isinstance(obj, dict):
        return {k: decimal_to_float(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [decimal_to_float(v) for v in obj]
    return obj

def cors_response(status_code: int, body: Any) -> Dict[str, Any]:
    """CORS 헤더 포함 응답"""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET,POST,PUT,OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        },
        'body': json.dumps(body, ensure_ascii=False, default=str)
    }

def get_agent_card(name: str, description: str, capabilities: list, endpoint: str) -> Dict[str, Any]:
    """agent-card.json 표준 포맷"""
    return {
        'name': name,
        'description': description,
        'capabilities': capabilities,
        'endpoint': endpoint,
        'version': '1.0.0',
        'protocol': 'A2A'
    }
