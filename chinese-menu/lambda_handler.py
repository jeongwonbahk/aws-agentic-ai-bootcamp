"""
양식 비스트로 메뉴 안내 AI Agent Lambda 핸들러
- Runtime: Python 3.12
- Framework: Strands Agents (strands-agents 1.45)
- Backend: Amazon Bedrock Claude (us-east-1)
- 대화 이력: DynamoDB "ChatHistory" (session_id[S] / ts[S])

API Gateway HTTP API(payload 2.0) 프록시 통합용.
menu.json 은 이 파일과 같은 폴더에 함께 패키징된다.
"""

import json
import os
import logging
from datetime import datetime, timezone

import boto3

# strands 실제 API (설치본 1.45 기준으로 확인)
from strands import Agent, tool
from strands.models import BedrockModel

logging.basicConfig()
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# ── 설정 ──────────────────────────────────────────────────────────
REGION = os.environ.get("AWS_REGION", "us-east-1")
MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-6")
TABLE_NAME = os.environ.get("CHAT_TABLE", "ChatHistory")

# menu.json 경로 (핸들러와 같은 폴더)
MENU_PATH = os.path.join(os.path.dirname(__file__), "menu.json")

# CORS 헤더 (S3 정적 호스팅 → API Gateway 호출 허용)
CORS_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,X-Amz-Date,Authorization,X-Api-Key",
    "Access-Control-Allow-Methods": "OPTIONS,POST",
}

# ── 리소스 (콜드스타트 시 1회 초기화) ─────────────────────────────
_dynamodb = boto3.resource("dynamodb", region_name=REGION)
_table = _dynamodb.Table(TABLE_NAME)


def _load_menu():
    """menu.json 을 읽어 리스트로 반환 (읽기 실패 시 빈 리스트)."""
    try:
        with open(MENU_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError) as e:
        logger.error("menu.json 로드 실패: %s", e)
        return []


# 메뉴는 배포 패키지에 고정되어 있으므로 콜드스타트에 1회 캐싱
_MENU = _load_menu()


# ── DynamoDB 대화 저장 ────────────────────────────────────────────
def _save_turn(session_id: str, role: str, text: str) -> None:
    """한 턴(user/assistant)을 ts=현재시각(ISO)으로 ChatHistory 에 저장."""
    if not session_id or not text:
        return
    try:
        _table.put_item(
            Item={
                "session_id": session_id,
                "ts": datetime.now(timezone.utc).isoformat(),
                "role": role,
                "text": text,
            }
        )
    except Exception as e:  # 저장 실패가 응답 자체를 막지 않도록 흡수
        logger.error("대화 저장 실패(session=%s, role=%s): %s", session_id, role, e)


# ══════════════════════════════════════════════════════════════════
#  Strands 도구 (@tool)
# ══════════════════════════════════════════════════════════════════
@tool
def get_chat_history(session_id: str) -> str:
    """해당 세션의 과거 대화 기록을 시간순으로 조회한다.

    손님이 "내가 아까 뭐 물어봤지?", "방금 뭐라고 했어?" 처럼 이전 대화를
    물으면 이 도구를 사용해 실제 기록을 근거로 답한다.

    Args:
        session_id: 대화 세션 식별자. 현재 세션 ID를 그대로 전달한다.

    Returns:
        "손님/점원: 내용" 형태의 줄바꿈으로 이어진 대화 기록 문자열.
        기록이 없으면 안내 문구를 반환한다.
    """
    from boto3.dynamodb.conditions import Key

    try:
        resp = _table.query(
            KeyConditionExpression=Key("session_id").eq(session_id),
            ScanIndexForward=True,  # ts 오름차순
        )
    except Exception as e:
        logger.error("대화 이력 조회 실패(session=%s): %s", session_id, e)
        return "대화 기록을 불러오지 못했습니다."

    items = resp.get("Items", [])
    if not items:
        return "이 세션에는 아직 저장된 대화 기록이 없습니다."

    lines = []
    for it in items:
        speaker = "손님" if it.get("role") == "user" else "점원"
        lines.append(f"{speaker}: {it.get('text', '')}")
    return "\n".join(lines)


@tool
def get_menu() -> str:
    """전체 메뉴 목록(카테고리·이름·가격·설명·알레르기)을 반환한다.

    메뉴 구성, 가격, 특정 음식 유무 등 메뉴 관련 일반 질문에 답할 때 사용한다.

    Returns:
        카테고리별로 정리된 메뉴 텍스트.
    """
    if not _MENU:
        return "메뉴 정보를 불러오지 못했습니다."

    by_category = {}
    for item in _MENU:
        by_category.setdefault(item.get("category", "기타"), []).append(item)

    lines = []
    for category, items in by_category.items():
        lines.append(f"[{category}]")
        for it in items:
            allergens = ", ".join(it.get("allergens", [])) or "없음"
            lines.append(
                f"- {it['name']}: {it['price']:,}원 | {it.get('description', '')} "
                f"| 알레르기: {allergens}"
            )
        lines.append("")
    return "\n".join(lines).strip()


@tool
def recommend_menu(people: int, allergies: list, budget: int) -> dict:
    """인원수·알레르기·예산에 맞춰 메뉴 조합을 추천한다.

    ★알레르기 필터링은 이 함수 코드에서 결정론적으로 처리한다★
    (LLM 판단이 아님). allergens 에 사용자의 알레르기 성분이 하나라도
    포함된 메뉴는 후보에서 반드시 제외한 뒤, 남은 안전한 메뉴 중에서
    인원수와 예산에 맞는 조합을 구성한다.

    Args:
        people: 식사 인원수.
        allergies: 사용자가 피해야 할 알레르기 성분 목록(예: ["갑각류", "우유"]).
        budget: 총 예산(원).

    Returns:
        추천 결과 딕셔너리:
        - excluded_allergens: 필터 기준으로 사용한 알레르기 성분
        - items: [{"name", "price"}] 추천 메뉴 목록
        - total: 추천 메뉴 총액(원)
        - people, budget: 입력값
        - note: 추가 안내(예산 초과/후보 없음 등)
    """
    people = max(int(people or 1), 1)
    budget = int(budget or 0)
    allergy_set = {a.strip() for a in (allergies or []) if a and a.strip()}

    # ── 결정론적 알레르기 필터링 ─────────────────────────────────
    safe_items = [
        it
        for it in _MENU
        if not (set(it.get("allergens", [])) & allergy_set)
    ]

    if not safe_items:
        return {
            "excluded_allergens": sorted(allergy_set),
            "items": [],
            "total": 0,
            "people": people,
            "budget": budget,
            "note": "알레르기 조건을 만족하는 메뉴가 없습니다.",
        }

    # ── 인원수·예산 기반 조합 구성 (결정론적) ────────────────────
    # 음료(와인)와 디저트를 제외한 '메인성' 메뉴를 사람 수만큼 우선 배정하고,
    # 남은 예산 내에서 저렴한 순으로 추가한다.
    def is_main(it):
        return it.get("category") not in ("와인", "디저트")

    mains = sorted(
        (it for it in safe_items if is_main(it)),
        key=lambda it: it["price"],
    )
    others = sorted(
        (it for it in safe_items if not is_main(it)),
        key=lambda it: it["price"],
    )
    ordered = mains + others  # 메인 우선, 그다음 나머지(디저트/와인)

    chosen = []
    total = 0
    note = ""

    # 1) 인원수만큼 메뉴 배정(예산 허용 범위 내)
    for it in ordered:
        if len(chosen) >= people:
            break
        if budget and total + it["price"] > budget:
            continue
        chosen.append(it)
        total += it["price"]

    # 2) 인원수를 채우지 못했다면 예산이 부족한 상황
    if len(chosen) < people:
        note = "예산이 부족해 인원수만큼 담지 못했습니다."

    # 3) 남은 예산으로 저렴한 메뉴 추가
    if budget:
        for it in ordered:
            if it in chosen:
                continue
            if total + it["price"] <= budget:
                chosen.append(it)
                total += it["price"]

    if not chosen:
        note = "예산 내에서 추천 가능한 메뉴가 없습니다."

    return {
        "excluded_allergens": sorted(allergy_set),
        "items": [{"name": it["name"], "price": it["price"]} for it in chosen],
        "total": total,
        "people": people,
        "budget": budget,
        "note": note,
    }


# ══════════════════════════════════════════════════════════════════
#  Agent 구성
# ══════════════════════════════════════════════════════════════════
BASE_SYSTEM_PROMPT = (
    "너는 양식 비스트로의 메뉴 안내 도우미다. 메뉴/가격/추천/와인 페어링/알레르기 "
    "문의에 답한다. "
    "과거 대화를 물으면 get_chat_history 도구를 사용한다. "
    "메뉴 관련 질문에는 get_menu 도구를 참고한다. "
    "추천 요청 시 recommend_menu 도구를 사용하고, 알레르기 안전은 도구 결과를 "
    "신뢰해 그대로 설명만 한다(직접 안전 여부를 판단하지 않는다). "
    "항상 친절하고 간결하게, 한국어로 답한다."
)


def _build_agent(session_id: str) -> Agent:
    """요청마다 현재 세션 ID를 시스템 프롬프트에 주입해 에이전트를 만든다.

    get_chat_history 는 session_id 인자를 받으므로, 모델이 올바른 세션 ID를
    전달할 수 있도록 프롬프트에 현재 세션 ID를 명시한다.
    """
    model = BedrockModel(
        model_id=MODEL_ID,
        region_name=REGION,
        temperature=0.3,
        max_tokens=4096,
    )
    system_prompt = (
        f"{BASE_SYSTEM_PROMPT}\n\n"
        f"현재 세션 ID는 \"{session_id}\" 이다. "
        f"과거 대화를 조회할 때는 이 값을 get_chat_history 의 session_id 로 전달한다."
    )
    return Agent(
        model=model,
        tools=[get_chat_history, get_menu, recommend_menu],
        system_prompt=system_prompt,
        callback_handler=None,  # Lambda 로그로 스트리밍 출력하지 않음
    )


# ══════════════════════════════════════════════════════════════════
#  Lambda 진입점
# ══════════════════════════════════════════════════════════════════
def _response(body: dict) -> dict:
    """API Gateway 응답 포맷 (항상 200)."""
    return {
        "statusCode": 200,
        "headers": CORS_HEADERS,
        "body": json.dumps(body, ensure_ascii=False),
    }


def handler(event, context):
    """API Gateway HTTP API(payload 2.0) 프록시 통합 진입점.

    입력 본문: {"question": "...", "sessionId": "..."}
    응답 본문: {"answer": "..."} 또는 {"error": "..."} (statusCode 는 항상 200)
    """
    # OPTIONS 프리플라이트 (CORS)
    method = event.get("requestContext", {}).get("http", {}).get("method")
    if method == "OPTIONS":
        return {"statusCode": 200, "headers": CORS_HEADERS, "body": ""}

    try:
        raw = event.get("body") or "{}"
        body = json.loads(raw) if isinstance(raw, str) else raw

        question = (body.get("question") or "").strip()
        session_id = (body.get("sessionId") or "").strip()

        if not question:
            return _response({"error": "question 필드가 비어 있습니다."})
        if not session_id:
            return _response({"error": "sessionId 필드가 비어 있습니다."})

        # 1) 사용자 질문 저장
        _save_turn(session_id, "user", question)

        # 2) 에이전트 실행
        agent = _build_agent(session_id)
        result = agent(question)
        answer = str(result).strip()

        # 3) 최종 답변 저장
        _save_turn(session_id, "assistant", answer)

        return _response({"answer": answer})

    except json.JSONDecodeError:
        return _response({"error": "요청 본문이 올바른 JSON 형식이 아닙니다."})
    except Exception as e:
        logger.exception("처리 중 예외 발생")
        return _response({"error": f"서버 오류: {e}"})
