# happybanjum-lab/make_memory.py
import lab_common

REGION = lab_common.REGION
env = lab_common.setup_env(REGION)
print("account:", env["account_id"], "role:", env["runtime_role_arn"])
print("내 접미사:", lab_common.SUFFIX, "/ Memory 이름:", lab_common.MEMORY_NAME)

# Memory 리소스 생성(멱등: 같은 이름이 있으면 재사용) 후 ACTIVE 까지 대기.
memory_id = lab_common.create_memory(lab_common.MEMORY_NAME, expiry_days=7, region=REGION)
status = lab_common.wait_memory_active(memory_id, REGION)
print("memory_id:", memory_id, "status:", status)

# 이후 단계에서 쓰도록 상태 파일에 저장.
lab_common.save_state(memory_id=memory_id)
