import os
import dotenv; dotenv.load_dotenv() # type: ignore
import json

from anthropic import Anthropic # type: ignore
from anthropic.types import MessageParam, ToolResultBlockParam, ContentBlock # type: ignore

from tools import run_tool
from coding import TOOLS
from context import CONTEX, fit
from guardrails import gate, confirm, budget

Models = {"qwen3:1.7b": "local", "qwen3.5:9b": "local", "hf/zai-org/glm-5.3-flash:wafer": "cloud"}
MODEL = "hf/zai-org/glm-5.3-flash:wafer"  # switch models

provider = Models[MODEL]
api_key = "ollama" if provider == "local" else os.environ.get("API_KEY")
base_url = "http://localhost:11434" if provider == "local" else "https://rapidrouter.ai/api"

client = Anthropic(base_url=base_url, api_key=api_key)

tools_list = [tool['definition'] for tool in TOOLS]

def run_agent(messages: list[MessageParam]):
    """Keeps on running the loop until the response is not a tool_use, and returns the final response."""

    while True:
        if budget.spent():
            print(f"Budget exceeded: {budget}")
            if not confirm("Budget exceeded. Do you want to continue?"):
                raise Exception("Session ended.")
            budget.steps = 0
            budget.tokens = 0

        response = client.beta.messages.create(model=MODEL, max_tokens=16000, messages=messages, tools=tools_list, **CONTEX)

        messages.append({"role": "assistant", "content": response.content})
        usage = response.usage
        budget.count(usage.input_tokens + usage.output_tokens)

        # provider reports cache hits in prompt_tokens_details.cached_tokens
        details = (getattr(usage, "model_extra", None) or {}).get("prompt_tokens_details") or {}
        cached = details.get("cached_tokens", 0)
        saved = (getattr(usage, "model_extra", None) or {}).get("cost_without_cache")
        cache_note = f" cached={cached}" if cached else ""
        cost_note = f" | full_price=${saved}" if saved else ""
        print(f"\t[usage] in={usage.input_tokens} out={usage.output_tokens}{cache_note}{cost_note}")

        for block in response.content:
            # if block.type == "thinking": print(f"\n[Reasoning] {block.thinking}")
            if block.type == "text": print(f"\nAI> {block.text}")

        if response.stop_reason != "tool_use": return 
        messages.append({"role": "user", "content": run_tools(response.content)})

def run_tools(content: list[ContentBlock]):
    results: list[ToolResultBlockParam] = []

    for block in content:
        if block.type != "tool_use": continue
        print(f"\t{block.name} {json.dumps(block.input)}")

        denied = gate(block.name, block.input)
        if denied:
            results.append({"type": "tool_result", 'tool_use_id': block.id, 'content': denied, 'is_error': True})
            continue

        try:
            output = run_tool(TOOLS, block.name, block.input)
            out_compaction = fit(output)
            results.append({"type": "tool_result", 'tool_use_id': block.id, 'content': out_compaction})
        except Exception as e:
            results.append({"type": "tool_result", 'tool_use_id': block.id, 'content': f"error: {e}", 'is_error': True})

    return results