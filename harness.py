from anthropic.types import MessageParam # type: ignore
from agent import run_agent, feed_error

messages: list[MessageParam] = []
try:
    while True:
        try:
            user_input = input("\nYOU> ").strip()
        except EOFError:
            print("Goodbye!"); break
        if not user_input: continue
        if user_input.lower() == "/bye": print("Goodbye!"); break
        messages.append({"role": "user", "content": user_input})
        try:
            run_agent(messages)
        except Exception as e:
            # Unexpected crash: feed it back so the agent can read and fix it,
            # with one automatic retry before handing control back to the user.
            print(f"Error: {e}")
            feed_error(messages, f"Unexpected error: {e}\nRead the error and try to recover.")
            print("(retrying once after error)")
            try:
                run_agent(messages)
            except Exception as e2:
                print(f"Error persisted: {e2}\nControl returned  -  describe what you'd like to do next.")
except KeyboardInterrupt:
    print("\nGoodbye!")