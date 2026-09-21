"""
중국집 메뉴판 AI Agent Lambda 핸들러
Strands Agents SDK + Amazon Bedrock (Nova Lite) + DynamoDB 세션 기록
"""

import json
import os
import uuid
import logging
from datetime import datetime, timezone

# DynamoDB 유틸리티 및 Agent 모듈 임포트
from db_utils import save_message, get_session_history
from agent import run_agent

# 로깅 설정
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# CORS 헤더 (S3 정적 호스팅 → API Gateway 호출 허용)
CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,X-Amz-Date,Authorization,X-Api-Key",
    "Access-Control-Allow-Methods": "OPTIONS,POST",
    "Content-Type": "application/json",
}


def lambda_handler(event, context):
    """
    Lambda 메인 핸들러
    API Gateway HTTP API 프록시 통합 방식으로 호출됨
    """
    logger.info(f"수신된 이벤트: {json.dumps(event, ensure_ascii=False)}")

    # OPTIONS 프리플라이트 요청 처리 (CORS)
    if event.get("requestContext", {}).get("http", {}).get("method") == "OPTIONS":
        return {"statusCode": 200, "headers": CORS_HEADERS, "body": ""}

    try:
        # ── 1) 요청 바디 파싱 ──────────────────────────────────────────
        body_raw = event.get("body", "{}")
        if isinstance(body_raw, str):
            body = json.loads(body_raw)
        else:
            body = body_raw or {}

        message = body.get("message", "").strip()
        session_id = body.get("session_id", "").strip()

        # 메시지가 없으면 400 반환
        if not message:
            return _response(400, {"error": "message 필드가 비어있습니다."})

        # session_id가 없으면 새로 생성
        if not session_id:
            session_id = str(uuid.uuid4())
            logger.info(f"새 세션 생성: {session_id}")
        else:
            logger.info(f"기존 세션 사용: {session_id}")

        # ── 2) DynamoDB에서 해당 세션의 과거 대화 이력 조회 ───────────
        history = get_session_history(session_id)
        logger.info(f"과거 대화 {len(history)}건 조회됨")

        # ── 3) Strands Agent 실행 (이력 + 새 메시지 전달) ─────────────
        assistant_reply = run_agent(message, history)
        logger.info(f"Agent 응답: {assistant_reply[:100]}...")

        # ── 4) 사용자 메시지 + 어시스턴트 응답 DynamoDB에 저장 ────────
        now = datetime.now(timezone.utc).isoformat()
        save_message(session_id, "user", message, now)

        # 응답 저장 시각은 1ms 뒤 (정렬 보장)
        reply_ts = datetime.now(timezone.utc).isoformat()
        save_message(session_id, "assistant", assistant_reply, reply_ts)

        # ── 5) 응답 반환 (session_id 포함) ────────────────────────────
        return _response(200, {
            "session_id": session_id,
            "reply": assistant_reply,
        })

    except json.JSONDecodeError as e:
        logger.error(f"JSON 파싱 오류: {e}")
        return _response(400, {"error": "요청 바디가 올바른 JSON 형식이 아닙니다."})

    except Exception as e:
        logger.exception(f"처리 중 예외 발생: {e}")
        return _response(500, {"error": "서버 내부 오류가 발생했습니다. 잠시 후 다시 시도해주세요."})


def _response(status_code: int, body: dict) -> dict:
    """API Gateway 응답 포맷 헬퍼"""
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": json.dumps(body, ensure_ascii=False),
    }
