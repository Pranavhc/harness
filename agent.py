import os
import dotenv; dotenv.load_dotenv() # type: ignore
import json

from anthropic import Anthropic # type: ignore
from anthropic.types import MessageParam, ToolResultBlockParam, ContentBlock # type: ignore

from tools import run_tool
from coding import TOOLS
from context import build_request_kwargs, fit
from guardrails import gate, confirm, budget
from system_prompt import build_system_prompt

Models = {"qwen3:1.7b": "local", "qwen3.5:9b": "local", "hf/zai-org/glm-5.3-flash:wafer": "cloud"}
MODEL = "hf/zai-org/glm-5.3-flash:wafer"  # switch models

provider = Models[MODEL]
api_key = "ollama" if provider == "local" else os.environ.get("API_KEY")
base_url = "http://localhost:11434" if provider == "local" else "https://rapidrouter.ai/api"

client = Anthropic(base_url=base_url, api_key=api_key)

tools_list = [tool['definition'] for tool in TOOLS]

SYSTEM_PROMPT = build_system_prompt()  # static per session: stable prefix for caching

MAX_CONSECUTIVE_ERRORS = 3  # give up on a turn after this many API failures in a row

# request-level extras (compaction beta); caching is stamped per-block in stamp_cache()
request_extras = build_request_kwargs(MODEL, provider)

_last_stamp: int | None = None  # index of the message holding the breakpoint

def stamp_cache(messages: list[MessageParam]) -> None:
    """Single moving cache_control breakpoint on the last block of the newest
    message so the growing conversation prefix stays cached across calls."""
    global _last_stamp

    # Move the breakpoint: strip the previous one so at most one exists per
    # request (the API rejects more than 4 cache_control blocks).
    if _last_stamp is not None and _last_stamp < len(messages) - 1:
        prev = messages[_last_stamp]["content"]
        for block in (prev if isinstance(prev, list) else []):
            if isinstance(block, dict):
                block.pop("cache_control", None)

    _last_stamp = len(messages) - 1
    last = messages[-1]
    if isinstance(last["content"], str):      # plain user turn from harness.py
        last["content"] = [{"type": "text", "text": last["content"],
                            "cache_control": {"type": "ephemeral"}}]
    elif last["content"]:                     # tool-result turn built by run_tools()
        last["content"][-1]["cache_control"] = {"type": "ephemeral"}


def feed_error(messages: list[MessageParam], text: str) -> None:
    """Feed an exception back into the conversation so the model can read the
    error and attempt to recover, instead of crashing the execution loop."""
    last = messages[-1]
    block = {"type": "text", "text": text}
    if last["role"] == "user":
        if isinstance(last["content"], str):
            last["content"] = [{"type": "text", "text": last["content"]}, block]
        else:
            for b in last["content"]:   # keep a single moving cache breakpoint
                if isinstance(b, dict):
                    b.pop("cache_control", None)
            last["content"].append(block)
    else:
        messages.append({"role": "user", "content": [block]})

def run_agent(messages: list[MessageParam]):
    """Keeps on running the loop until the response is not a tool_use, and returns the final response."""

    consecutive_errors = 0
    while True:
        if budget.spent():
            print(f"Budget exceeded: {budget}")
            if not confirm("Budget exceeded. Do you want to continue?"):
                print("Ending this turn - budget declined.")
                return
            budget.steps = 0
            budget.tokens = 0

        stamp_cache(messages)
        try:
            response = client.beta.messages.create(model=MODEL, max_tokens=16000, messages=messages, tools=tools_list, system=SYSTEM_PROMPT, **request_extras)
        except Exception as e:
            consecutive_errors += 1
            print(f"\t[API error {consecutive_errors}/{MAX_CONSECUTIVE_ERRORS}: {e}]")
            if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                print("Giving up on this turn after repeated API errors.")
                return
            feed_error(messages, f"API request failed: {e}\nRead the error and try to recover or adjust your approach.")
            continue
        consecutive_errors = 0

        messages.append({"role": "assistant", "content": response.content})
        usage = response.usage
        budget.count(usage.input_tokens + usage.output_tokens)

        # cache hits: Anthropic-style field first, OpenAI-style fallback
        extra = getattr(usage, "model_extra", None) or {}
        cached = getattr(usage, "cache_read_input_tokens", 0) or 0
        if not cached:
            cached = (extra.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
        saved = extra.get("cost_without_cache")
        cache_note = f" cached={cached}" if cached else ""
        cost_note = f" | full_price=${saved}" if saved else ""
        print(f"\t[usage] in={usage.input_tokens} out={usage.output_tokens}{cache_note}{cost_note}")

        for block in response.content:
            # if block.type == "thinking": print(f"\n[Reasoning] {block.thinking}")
            if block.type == "text": print(f"\nAI> {block.text}")

        if response.stop_reason != "tool_use": return
        try:
            results = run_tools(response.content)
        except Exception as e:
            print(f"\t[tool dispatch error: {e}]")
            feed_error(messages, f"Tool dispatch failed: {e}\nRead the error and try a different approach.")
            continue
        messages.append({"role": "user", "content": results})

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
            results.append({"type": "tool_result", 'tool_use_id': block.id, 'content': fit(f"error: {e}"), 'is_error': True})

    return results