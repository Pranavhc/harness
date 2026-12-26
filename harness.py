from anthropic import Anthropic # type: ignore
from anthropic.types import MessageParam # type: ignore
from agent import run_agent

messages: list[MessageParam] = []
while True:
    user_input = input("\nYOU> ").strip()
    if not user_input: continue
    if user_input.lower() == "/bye": print("Goodbye!"); break
    messages.append({"role": "user", "content": user_input})
    run_agent(messages)