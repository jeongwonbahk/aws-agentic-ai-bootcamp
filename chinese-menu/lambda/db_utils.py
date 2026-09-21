"""
DynamoDB 유틸리티 모듈
세션별 대화 이력 저장 및 조회
"""

import os
import logging
import boto3
from boto3.dynamodb.conditions import Key
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# 환경변수에서 테이블명 읽기 (SAM 템플릿에서 주입)
TABLE_NAME = os.environ.get("DYNAMODB_TABLE", "chinese-menu-chat-history")

# DynamoDB 리소스 초기화 (Lambda 컨테이너 재사용 시 재활용됨)
dynamodb = boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "us-east-1"))
table = dynamodb.Table(TABLE_NAME)


def save_message(session_id: str, role: str, content: str, timestamp: str = None) -> None:
    """
    대화 메시지를 DynamoDB에 저장
    
    Args:
        session_id: 브라우저 세션 식별자 (PK)
        role: 'user' 또는 'assistant'
        content: 메시지 내용
        timestamp: ISO8601 형식 시각 (없으면 현재 시각 사용)
    """
    if not timestamp:
        timestamp = datetime.now(timezone.utc).isoformat()

    item = {
        "session_id": session_id,      # PK
        "timestamp": timestamp,         # SK (시간순 정렬용)
        "role": role,
        "content": content,
        # TTL: 7일 후 자동 삭제 (Unix timestamp)
        "ttl": int(datetime.now(timezone.utc).timestamp()) + 7 * 24 * 3600,
    }

    try:
        table.put_item(Item=item)
        logger.info(f"메시지 저장 완료 - session: {session_id}, role: {role}")
    except Exception as e:
        logger.error(f"DynamoDB 저장 실패: {e}")
        raise


def get_session_history(session_id: str, limit: int = 20) -> list:
    """
    세션의 최근 대화 이력을 시간순으로 조회
    
    Args:
        session_id: 조회할 세션 ID
        limit: 최대 조회 건수 (최근 N개, 기본 20개)
    
    Returns:
        [{"role": "user"/"assistant", "content": "..."}, ...] 형태의 리스트
    """
    try:
        response = table.query(
            KeyConditionExpression=Key("session_id").eq(session_id),
            # 최신 메시지를 limit개 가져온 뒤 시간순 정렬
            ScanIndexForward=False,   # 최신순 DESC
            Limit=limit,
        )
        items = response.get("Items", [])

        # 시간순(오래된 것 먼저) 정렬
        items.sort(key=lambda x: x.get("timestamp", ""))

        # Strands/Bedrock 형식으로 변환
        history = [
            {"role": item["role"], "content": item["content"]}
            for item in items
        ]
        logger.info(f"세션 {session_id} 이력 {len(history)}건 조회")
        return history

    except Exception as e:
        logger.error(f"DynamoDB 조회 실패: {e}")
        return []  # 조회 실패 시 빈 이력으로 계속 진행
