""" save and resume conversations as JSON files.
"""
import json
import os
import random
import string
from datetime import datetime

from anthropic.types import MessageParam # type: ignore

THREADS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "threads") 


def _thread_path(thread_id: str) -> str:
    return os.path.join(THREADS_DIR, f"{thread_id}.json")


def _new_id() -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=4))
    return f"{stamp}-{suffix}"


def _serialize(messages: list[MessageParam]) -> list[dict]:
    """Convert SDK content objects to plain dicts and strip cache_control."""
    out = []
    for msg in messages:
        content = msg["content"]
        if not isinstance(content, str):
            blocks = []
            for block in content:
                data = block.model_dump(exclude_none=True) if hasattr(block, "model_dump") else dict(block)
                data.pop("cache_control", None)  # request-time annotation, re-stamped on resume
                blocks.append(data)
            content = blocks
        out.append({"role": msg["role"], "content": content})
    return out


def _first_user_text(messages: list[MessageParam]) -> str:
    for msg in messages:
        if msg["role"] != "user": continue
        content = msg["content"]
        if isinstance(content, str): return content
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                return block.get("text", "")
    return ""


def create_thread(messages: list[MessageParam]) -> str:
    os.makedirs(THREADS_DIR, exist_ok=True)
    thread_id = _new_id()
    save_messages(thread_id, messages)
    return thread_id


def save_messages(thread_id: str, messages: list[MessageParam]) -> None:
    os.makedirs(THREADS_DIR, exist_ok=True)
    existing = {}
    path = _thread_path(thread_id)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except (json.JSONDecodeError, OSError):
            existing = {}

    title = existing.get("title") or _first_user_text(messages)[:60]
    data = {
        "id": thread_id,
        "title": title,
        "model": existing.get("model"),
        "created_at": existing.get("created_at") or datetime.now().isoformat(timespec="seconds"),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "turns": sum(1 for m in messages if m["role"] == "user"),
        "messages": _serialize(messages),
    }
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)  # atomic: a crash mid-write never corrupts the saved thread


def load_messages(thread_id: str) -> list[MessageParam]:
    with open(_thread_path(thread_id), "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["messages"]


def list_threads() -> list[dict]:
    if not os.path.isdir(THREADS_DIR): return []
    threads = []
    for name in os.listdir(THREADS_DIR):
        if not name.endswith(".json"): continue
        path = os.path.join(THREADS_DIR, name)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            threads.append({"id": data["id"], "title": data.get("title", ""),
                            "updated_at": data.get("updated_at", ""), "turns": data.get("turns", 0)})
        except (json.JSONDecodeError, KeyError, OSError):
            print(f"\t[skipping unreadable thread file: {name}]")
    threads.sort(key=lambda t: t["updated_at"], reverse=True)
    return threads


def delete_thread(thread_id: str) -> bool:
    try:
        os.remove(_thread_path(thread_id))
        return True
    except OSError:
        return False
