import json
from anthropic import Anthropic # type: ignore
from anthropic.types import MessageParam, ToolResultBlockParam, ContentBlock # type: ignore
from tools import run_tool
from coding import TOOLS

from guardrails import gate, confirm, budget

client = Anthropic(base_url="http://localhost:11434", api_key="ollama")
MODEL = "qwen3.5:9b"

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

        response = client.messages.create(model=MODEL, max_tokens=16000, messages=messages, tools=tools_list)
        messages.append({"role": "assistant", "content": response.content})
        budget.count(response.usage.input_tokens + response.usage.output_tokens)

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
            results.append({"type": "tool_result", 'tool_use_id': block.id, 'content': output})
        except Exception as e:
            results.append({"type": "tool_result", 'tool_use_id': block.id, 'content': f"error: {e}", 'is_error': True})

    return results