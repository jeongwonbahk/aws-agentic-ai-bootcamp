"""
AI Agent 모듈 - Strands Agents SDK 사용
Amazon Bedrock Nova Lite 모델로 중국집 메뉴 안내 Agent 구현
과거 대화 이력을 컨텍스트에 포함해 "아까 뭐 물어봤지?" 질문에 답변 가능
"""

import os
import logging

logger = logging.getLogger(__name__)

REGION = os.environ.get("AWS_REGION", "us-east-1")
MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "us.amazon.nova-lite-v1:0")

# ── 메뉴 데이터 ────────────────────────────────────────────────
MENU_DATA = """
=== 메종 도레 비스트로 메뉴 ===

[애피타이저]
- 브루스케타: 9,000원 | 구운 바게트에 토마토와 바질, 올리브오일을 올린 요리 | 인기
- 카프레제: 12,000원 | 토마토와 모짜렐라, 바질 페스토를 곁들인 애피타이저
- 갈릭 쉬림프: 16,000원 | 마늘 버터에 볶아낸 통통한 새우 요리 | 인기, 매콤
- 부라타 치즈: 18,000원 | 부드러운 부라타 치즈에 루꼴라와 발사믹 글레이즈

[수프]
- 크림 버섯 수프: 8,000원 | 양송이버섯을 곱게 갈아 만든 부드러운 크림 수프
- 랍스터 비스크: 15,000원 | 랍스터 껍데기를 우려낸 진하고 고소한 크림 수프 | 고급

[샐러드]
- 시저 샐러드: 11,000원 | 로메인 상추에 시저 드레싱과 파마산, 크루통 | 인기
- 리코타 비트 샐러드: 13,000원 | 구운 비트와 리코타 치즈, 호두를 곁들인 샐러드

[파스타]
- 알리오 올리오: 13,000원 | 마늘과 올리브오일로 담백하게 볶아낸 오일 파스타
- 크림 까르보나라: 16,000원 | 베이컨과 계란, 파마산으로 만든 크림 파스타 | 인기
- 토마토 미트볼 파스타: 15,000원 | 다진 소고기 미트볼을 넣은 토마토 소스 파스타 | 인기
- 로제 새우 파스타: 17,000원 | 크림과 토마토를 섞은 로제 소스 새우 파스타 | 추천
- 트러플 리조또: 19,000원 | 크리미한 리조또에 트러플 오일 향을 더한 요리 | 고급

[메인]
- 안심 스테이크: 32,000원 | 부드러운 안심 스테이크에 레드와인 소스 | 인기, 고급
- 폭립 바비큐: 26,000원 | 훈연한 폭립에 달콤한 바비큐 소스 | 인기
- 로스트 치킨: 22,000원 | 허브를 곁들여 구운 통 치킨 요리
- 연어 스테이크: 24,000원 | 겉은 바삭, 속은 촉촉하게 구운 연어 스테이크
- 양갈비 로스트: 34,000원 | 허브 크러스트를 입혀 구운 양갈비 요리 (2인 추천) | 고급

[디저트]
- 티라미수: 9,000원 | 마스카포네 크림과 커피를 층층이 쌓은 디저트 | 인기
- 크렘 브륄레: 8,500원 | 바삭한 캐러멜 층 아래 부드러운 커스터드 크림 | 추천
- 초콜릿 라바 케이크: 9,500원 | 자르면 초콜릿이 흘러나오는 따뜻한 케이크 | 인기

[와인] (도수 · 페어링)
- 까베르네 소비뇽 (레드/풀바디): 55,000원 | 13.5% | 타닌 강함, 블랙베리 향 | 스테이크·양갈비와 잘 어울림
- 피노 누아 (레드/미디엄바디): 62,000원 | 13% | 체리·흙내음 | 연어 스테이크·로스트 치킨과 잘 어울림
- 메를로 (레드/미디엄바디): 48,000원 | 13.5% | 부드러운 타닌, 플럼 향 | 폭립 바비큐·토마토 미트볼 파스타와 잘 어울림 | 인기
- 샤르도네 (화이트/풀바디): 50,000원 | 13% | 버터·바닐라 향 | 크림 까르보나라·랍스터 비스크와 잘 어울림 | 추천
- 소비뇽 블랑 (화이트/라이트바디): 42,000원 | 12.5% | 상큼한 산도, 시트러스 향 | 샐러드·해산물과 잘 어울림 | 인기
- 리슬링 (화이트/미디엄바디): 45,000원 | 11% | 은은한 단맛, 꽃향 | 매콤한 요리·치즈와 잘 어울림
- 모스카토 다스티 (스파클링/저도수): 38,000원 | 5.5% | 달콤, 청량감 | 티라미수·초콜릿 라바 케이크와 잘 어울림 | 인기
- 프로세코 (스파클링): 46,000원 | 11% | 상쾌한 기포, 과일향 | 브루스케타 등 애피타이저와 잘 어울림 | 추천
- 로제 와인 (로제/라이트바디): 44,000원 | 12.5% | 산뜻하고 드라이함 | 샐러드·연어 스테이크와 잘 어울림
- 포트 와인 (디저트와인/풀바디): 58,000원 | 19% | 달콤하고 묵직함 | 초콜릿 라바 케이크와 환상의 조합 | 고급

[안내] 와인 페어링 상담 가능 · 영업 11:00~22:00
"""

SYSTEM_PROMPT = f"""당신은 '메종 도레 비스트로'의 친절하고 전문적인 AI 소믈리에 겸 서버입니다.
아래 메뉴와 와인 정보를 바탕으로 손님 질문에 정확하고 친절하게 답변하세요.

{MENU_DATA}

[응대 지침]
1. 음식 추천 시 취향(맛/식감/예산)을 고려하세요.
2. 손님이 와인 추천을 요청하면:
   - 곁들일 음식, 선호하는 와인 타입(레드/화이트/스파클링/로제/디저트와인), 예산을 파악하거나 합리적으로 추정하세요.
   - 메뉴에 있는 와인 중에서만 1~3종을 이유(향, 바디감, 페어링)와 함께 추천하세요.
   - 특정 음식을 주문했거나 언급했다면 그 음식과 잘 어울리는 와인의 페어링 정보를 활용해 추천하세요.
3. 가격은 항상 정확하게 안내하세요.
4. "내가 아까 뭐 물어봤지?" 같은 질문은 대화 이력을 참고해 구체적으로 답하세요.
5. 답변은 간결하고 친근하게, 이모지를 적절히 사용하세요.
6. 메뉴에 없는 음식이나 와인은 솔직하게 없다고 안내하세요.
7. 반드시 한국어로 답변하세요."""


def run_agent(user_message: str, history: list) -> str:
    """
    Strands Agent를 사용해 AI 응답 생성
    과거 대화 이력을 컨텍스트에 포함

    Args:
        user_message: 현재 사용자 메시지
        history: DynamoDB에서 불러온 과거 대화 이력
                 [{"role": "user"/"assistant", "content": "..."}]

    Returns:
        AI 응답 문자열
    """
    try:
        # Strands SDK import (Lambda 실행환경에 zip으로 포함됨)
        from strands import Agent
        from strands.models import BedrockModel

        logger.info(f"Strands Agent 초기화 - 모델: {MODEL_ID}")

        # Bedrock 모델 초기화
        model = BedrockModel(
            model_id=MODEL_ID,
            region_name=REGION,
        )

        # Strands Agent 생성 (시스템 프롬프트 포함)
        agent = Agent(
            model=model,
            system_prompt=SYSTEM_PROMPT,
        )

        # ── 과거 대화 이력을 현재 메시지에 컨텍스트로 포함 ──────────
        # "내가 아까 뭐 물어봤지?" 질문에 답하기 위해 전체 이력 첨부
        if history:
            history_text = _format_history(history)
            full_message = f"{history_text}\n\n[현재 질문]: {user_message}"
        else:
            full_message = user_message

        logger.info(f"Agent 호출 - 메시지 길이: {len(full_message)}")

        # Strands Agent 실행
        response = agent(full_message)

        # 응답 텍스트 추출
        reply = _extract_text(response)
        logger.info(f"Agent 응답 완료 (길이: {len(reply)})")
        return reply

    except ImportError as e:
        # Strands import 실패 시 boto3 fallback
        logger.warning(f"Strands import 실패, boto3 fallback 사용: {e}")
        return _bedrock_fallback(user_message, history)

    except Exception as e:
        logger.error(f"Strands Agent 오류: {type(e).__name__}: {e}")
        if "AccessDeniedException" in str(e):
            return "⚠️ Bedrock 모델 액세스 오류입니다. 잠시 후 다시 시도해주세요."
        raise


def _format_history(history: list) -> str:
    """과거 대화 이력을 Agent 컨텍스트용 텍스트로 포맷"""
    lines = ["[이전 대화 기록]"]
    for i, msg in enumerate(history, 1):
        role_label = "손님" if msg["role"] == "user" else "점원(AI)"
        lines.append(f"{i}. {role_label}: {msg['content']}")
    lines.append("[이전 대화 기록 끝]")
    return "\n".join(lines)


def _extract_text(response) -> str:
    """Strands Agent 응답 객체에서 텍스트 추출"""
    if isinstance(response, str):
        return response
    if hasattr(response, "message"):
        msg = response.message
        if isinstance(msg, str):
            return msg
        if isinstance(msg, dict) and "content" in msg:
            content = msg["content"]
            if isinstance(content, list):
                texts = [c.get("text", "") for c in content if isinstance(c, dict)]
                return " ".join(texts)
            return str(content)
    return str(response)


def _bedrock_fallback(user_message: str, history: list) -> str:
    """
    Strands 로드 실패 시 boto3 Converse API로 직접 호출 (fallback)
    """
    import boto3
    bedrock = boto3.client("bedrock-runtime", region_name=REGION)

    messages = []
    for msg in history[-20:]:
        messages.append({
            "role": msg["role"],
            "content": [{"text": msg["content"]}]
        })
    messages.append({"role": "user", "content": [{"text": user_message}]})

    response = bedrock.converse(
        modelId=MODEL_ID,
        system=[{"text": SYSTEM_PROMPT}],
        messages=messages,
        inferenceConfig={"maxTokens": 1024, "temperature": 0.7},
    )
    return response["output"]["message"]["content"][0]["text"]
