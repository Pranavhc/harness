from anthropic.types import MessageParam # type: ignore
from agent import run_agent, feed_error
import threads

messages: list[MessageParam] = []
current_thread: str | None = None


def save() -> None:
    global current_thread
    if not messages: return
    if current_thread is None:
        current_thread = threads.create_thread(messages)
    else:
        threads.save_messages(current_thread, messages)


def show_threads() -> None:
    saved = threads.list_threads()
    if not saved:
        print("No saved threads.")
        return
    for i, t in enumerate(saved, 1):
        print(f"{i}. [{t['updated_at']}] ({t['turns']} turns) {t['title']}")


def pick_thread() -> str | None:
    saved = threads.list_threads()
    if not saved:
        print("No saved threads.")
        return None
    show_threads()
    try:
        choice = input("Resume which thread? (number, or Enter to cancel) ").strip()
    except EOFError:
        return None
    if not choice: return None
    try:
        return saved[int(choice) - 1]["id"]
    except (ValueError, IndexError):
        print("Invalid choice.")
        return None


def handle_command(command: str) -> bool:
    """Returns True if the command was handled."""
    global messages, current_thread

    if command == "/new":
        save()
        if messages: print(f"Saved thread {current_thread}.")
        messages, current_thread = [], None
        print("Started a new thread.")
    elif command == "/resume":
        save()  # save current thread before switching
        thread_id = pick_thread()
        if thread_id:
            messages = threads.load_messages(thread_id)
            current_thread = thread_id
            print(f"Resumed thread {thread_id} ({len(messages)} messages).")
    elif command == "/threads":
        show_threads()
    elif command.startswith("/del"):
        parts = command.split(maxsplit=1)
        saved = threads.list_threads()
        if len(parts) < 2 or not parts[1].isdigit() or not (1 <= int(parts[1]) <= len(saved)):
            print("Usage: /del <number from /threads>")
        else:
            thread_id = saved[int(parts[1]) - 1]["id"]
            if threads.delete_thread(thread_id):
                print(f"Deleted thread {thread_id}.")
                if thread_id == current_thread:
                    messages, current_thread = [], None
            else:
                print(f"Could not delete thread {thread_id}.")
    else:
        return False
    return True


try:
    while True:
        try:
            user_input = input("\nYOU> ").strip()
        except EOFError:
            save(); print("Goodbye!"); break
        if not user_input: continue
        if user_input.lower() == "/bye": save(); print("Goodbye!"); break
        if user_input.startswith("/"):
            try:
                handle_command(user_input.strip())
            except Exception as e:
                print(f"Command error: {e}")
            continue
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
        save()  # auto save after every completed turn
except KeyboardInterrupt:
    save()
    print("\nGoodbye!")
