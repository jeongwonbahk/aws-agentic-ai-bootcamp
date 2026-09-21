# happybanjum-lab/lab_common.py
from __future__ import annotations
import json, os, sys, time, uuid
from pathlib import Path
import boto3

REGION = "us-east-1"
MODEL_ID = "us.anthropic.claude-haiku-4-5-20251001-v1:0"    # 기본 모델 (Haiku 4.5)
SONNET_MODEL_ID = "us.anthropic.claude-sonnet-4-6"          # 비교용

# 여러 사람이 같은 계정을 동시에 쓰므로, 이름 충돌을 막는 고유 접미사. 아래를 자신의 값으로!
SUFFIX = "<STUDENT_ID>"    # 예: "2024001"

AGENT_NAME = f"happybanjum_agent_{SUFFIX}"       # AgentCore Runtime 이름(하이픈 금지)
MEMORY_NAME = f"happybanjum_memory_{SUFFIX}"     # AgentCore Memory 이름
COGNITO_POOL_NAME = f"happybanjum-users-{SUFFIX}"
COGNITO_CLIENT_NAME = f"happybanjum-web-{SUFFIX}"
COGNITO_USERNAME = f"guest_{SUFFIX}@example.com"
MENU_BUCKET = f"happybanjum-menu-{SUFFIX}"       # S3 버킷은 전 계정 유일해야 함

STATE_PATH = Path.cwd() / "lab_state.json"


def setup_env(region: str = REGION) -> dict:
    """리전을 환경 변수로 주입하고 현재 IAM Role ARN을 self-pass 형태로 돌려준다."""
    os.environ["AWS_REGION"] = region
    os.environ["AWS_DEFAULT_REGION"] = region
    identity = boto3.client("sts", region_name=region).get_caller_identity()
    caller_arn, account_id = identity["Arn"], identity["Account"]
    if ":assumed-role/" in caller_arn:
        role_name = caller_arn.split(":assumed-role/")[1].split("/")[0]
        runtime_role_arn = f"arn:aws:iam::{account_id}:role/{role_name}"
    elif ":role/" in caller_arn:
        runtime_role_arn = caller_arn
    elif ":user/" in caller_arn:
        runtime_role_arn = caller_arn
    else:
        raise RuntimeError(f"현재 자격 증명이 IAM Role 또는 User가 아닙니다. caller arn:{caller_arn}")
    return {"region": region, "account_id": account_id,
            "caller_arn": caller_arn, "runtime_role_arn": runtime_role_arn}


def load_state(state_path: Path = STATE_PATH) -> dict:
    return json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}


def save_state(state_path: Path = STATE_PATH, **kwargs) -> dict:
    state = load_state(state_path); state.update(kwargs)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return state


def control_client(region: str = REGION):
    return boto3.client("bedrock-agentcore-control", region_name=region)


def data_client(region: str = REGION):
    return boto3.client("bedrock-agentcore", region_name=region)


# --- AgentCore Memory (대화 기록) ---
def create_memory(name: str, expiry_days: int = 7, region: str = REGION) -> str:
    """Memory 리소스를 만들고 memory_id를 돌려준다(같은 이름 있으면 재사용)."""
    control = control_client(region)
    for page in control.get_paginator("list_memories").paginate():
        for item in page.get("memories", []):
            if item.get("id", "").startswith(name + "-") or item.get("name") == name:
                print(f"[memory] reuse{item['id']}"); return item["id"]
    resp = control.create_memory(name=name, eventExpiryDuration=expiry_days)
    mid = resp["memory"]["id"]
    print(f"[memory] created{mid} (status{resp['memory']['status']})")
    return mid


def wait_memory_active(memory_id: str, region: str = REGION, tries: int = 24, delay: int = 15) -> str:
    """Memory가 ACTIVE가 될 때까지 폴링(생성 직후 CREATING → 보통 2~3분)."""
    control = control_client(region); status = None
    for _ in range(tries):
        status = control.get_memory(memoryId=memory_id)["memory"]["status"]
        print({memory_id: status})
        if status == "ACTIVE":
            return status
        time.sleep(delay)
    return status


def list_events(memory_id: str, actor_id: str, session_id: str, limit: int = 20, region: str = REGION) -> list:
    resp = data_client(region).list_events(
        memoryId=memory_id, actorId=actor_id, sessionId=session_id,
        maxResults=max(1, min(limit, 100)))
    return resp.get("events", [])


def delete_memory(memory_id: str, region: str = REGION) -> None:
    control_client(region).delete_memory(memoryId=memory_id)
    print(f"[memory] delete requested:{memory_id}")


# --- Runtime 조회·대기·배포 ---
def list_runtimes(name: str, region: str = REGION) -> list:
    control = control_client(region); items = []
    for page in control.get_paginator("list_agent_runtimes").paginate():
        for item in page.get("agentRuntimes", []):
            if item.get("agentRuntimeName") == name:
                items.append(item)
    return items


def get_runtime_arn(name: str, region: str = REGION):
    for item in list_runtimes(name, region):
        if item.get("agentRuntimeArn"):
            return item["agentRuntimeArn"]
    return None


def wait_until_ready(name: str, region: str = REGION, tries: int = 20, delay: int = 15):
    status = None
    for _ in range(tries):
        rts = list_runtimes(name, region)
        status = rts[0].get("status") if rts else "<missing>"
        print({name: status})
        if status in ("READY", "ACTIVE"):
            return status
        time.sleep(delay)
    return status


def configure_and_launch(agent_name: str, entrypoint: str, execution_role_arn: str,
                         region: str = REGION, requirements_file: str = "requirements.txt",
                         authorizer_configuration: dict = None, env_vars: dict = None) -> dict:
    """direct_code_deploy 모드로 등록·배포(Docker/ECR 미사용). 같은 이름=update."""
    from bedrock_agentcore_starter_toolkit import Runtime
    kwargs = dict(entrypoint=entrypoint, execution_role=execution_role_arn, agent_name=agent_name,
                  requirements_file=requirements_file, region=region,
                  deployment_type="direct_code_deploy", runtime_type="PYTHON_3_11",
                  auto_create_s3=True, auto_create_ecr=False)
    if authorizer_configuration is not None:
        kwargs["authorizer_configuration"] = authorizer_configuration
    rt = Runtime(); rt.configure(**kwargs)
    result = rt.launch(env_vars=env_vars) if env_vars else rt.launch()
    print(f"[{agent_name}] launch result:", result)
    return result


def new_session_id() -> str:
    """AgentCore Runtime 세션 ID(33자 이상)."""
    return uuid.uuid4().hex + uuid.uuid4().hex


def extract_text(raw: str) -> str:
    """응답 스트림에서 LLM 답변 텍스트만 모아 돌려준다."""
    if not raw:
        return ""
    cleaned = []
    for line in raw.splitlines() or [raw]:
        s = line.strip()
        if s.startswith("data:"):
            s = s[len("data:"):].strip()
        if s:
            cleaned.append(s)
    blob = " ".join(cleaned).strip()
    if not blob:
        return ""
    decoder = json.JSONDecoder(); pieces = []; pos = 0; n = len(blob)
    while pos < n:
        while pos < n and blob[pos].isspace():
            pos += 1
        if pos >= n:
            break
        try:
            obj, idx = decoder.raw_decode(blob, pos)
        except json.JSONDecodeError:
            pieces.append(blob[pos:]); break
        if isinstance(obj, str):
            pieces.append(obj)
        elif isinstance(obj, dict) and isinstance(obj.get("data"), str):
            pieces.append(obj["data"])
        pos = idx
    return "".join(pieces).strip()


def invoke_runtime(runtime_arn: str, prompt: str, session_id: str = None,
                   actor_id: str = "guest", region: str = REGION) -> str:
    """Runtime에 질문을 보내 답변 텍스트만 반환. 같은 session_id면 과거 대화를 기억."""
    runtime = data_client(region); sid = session_id or new_session_id()
    resp = runtime.invoke_agent_runtime(
        agentRuntimeArn=runtime_arn, runtimeSessionId=sid,
        payload=json.dumps({"prompt": prompt, "sessionId": sid, "actorId": actor_id}).encode("utf-8"))
    raw = b"".join(chunk for chunk in resp["response"]).decode("utf-8")
    return extract_text(raw)


def destroy_runtime(name: str, region: str = REGION) -> None:
    """이름으로 Runtime을 찾아 삭제(direct_code_deploy라 ECR 정리 없음)."""
    control = control_client(region); target = None
    for page in control.get_paginator("list_agent_runtimes").paginate():
        for item in page.get("agentRuntimes", []):
            if item.get("agentRuntimeName") == name:
                target = item; break
        if target:
            break
    if target is None:
        print(f"[{name}] runtime not found — skip"); return
    control.delete_agent_runtime(agentRuntimeId=target["agentRuntimeId"])
    print(f"[{name}] runtime delete requested")
