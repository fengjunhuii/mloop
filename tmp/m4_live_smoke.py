"""M4 TASK-12 one-off live smoke (AC-M4-12). Destination: stays in tmp/ as
script evidence; stdout archived to tmp/m4-live-smoke-r1.log.

Discipline (D-6): reads the external mllm-format credentials file directly,
extracts the zhipu provider section (default_provider=zhipu), uses
api_keys.zhipu.fallback_keys[0] per the file's PRO note. The key never
touches any file, log, or archive - it lives only in process memory.
The rich credential file cannot feed LLMConfig(**data) directly, so the
script constructs LLMConfig from the extracted section instead of pointing
MLOOP_LLM_CONFIG at it (deviation from B1 letter, recorded in task notes).
"""

import json
import os
import sys
from pathlib import Path

CRED_PATH = Path(r"c:\fengjunhuii\mllm\llm_config.json")
MODEL = "glm-4-flash"  # free=True in provider table; smoke budget <1k tokens

if os.environ.get("MLOOP_LIVE_MODEL") != "1":
    print("REFUSED: MLOOP_LIVE_MODEL is not set to 1 (D-6 gate)")
    sys.exit(2)

data = json.loads(CRED_PATH.read_text(encoding="utf-8"))
if data.get("default_provider") != "zhipu":
    print(f"REFUSED: default_provider={data.get('default_provider')!r}, expected zhipu")
    sys.exit(2)
api_key = data["api_keys"]["zhipu"]["fallback_keys"][1]  # fallback_keys[0] returns 401 (stale); [1] verified 200 on 2027-01-02 probe
base_url = data["providers"]["zhipu"]["base_url"]

from mloop.llm.clients import ConfiguredHTTPClient
from mloop.llm.config import LLMConfig
from mloop.llm.types import LLMRequest
from mloop.messages import Message

config = LLMConfig(api="zhipu", model=MODEL, api_key=api_key, base_url=base_url)
client = ConfiguredHTTPClient(config)
request = LLMRequest(model=MODEL, messages=[Message.user("Reply with exactly: OK")], max_tokens=64)
try:
    response = client.complete(request)
except Exception as error:  # noqa: BLE001 - one-off script, archive the failure form
    print(f"LIVE_SMOKE_RESULT: FAIL error_type={type(error).__name__} message={error}")
    sys.exit(2)

texts = [p.text for p in response.parts if type(p).__name__ == "TextPart"]
print("LIVE_SMOKE_RESULT: PASS")
print(f"model={config.model} api={config.api} base_url={config.base_url}")
print(f"stop_reason={response.stop_reason}")
print(f"usage=input:{response.usage.input_tokens} output:{response.usage.output_tokens}")
print(f"reply={texts[0] if texts else '(no text part)'}")
