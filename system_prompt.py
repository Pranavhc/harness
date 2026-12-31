"""System prompt for the harness agent.

Built once at startup from the live environment so it never drifts from
reality. It is static for the whole session, which keeps it at the head of
the request prefix and makes it a stable cache target.
"""
import os
import platform
import sys
from datetime import date

from coding import TOOLS
from context import MAX_RESULT

def _tool_inventory() -> str:
    lines = []
    for tool in TOOLS:
        d = tool["definition"]
        params = ", ".join(d["input_schema"]["required"])
        lines.append(f"- {d['name']}({params}): {d['description']}")
    return "\n".join(lines)


def build_system_prompt() -> str:
    return f"""
    You are a coding agent operating through a tool harness on the user's machine.
    
    # Environment
    - OS: {platform.system()} {platform.release()} ({platform.machine()})
    - Shell available to you: PowerShell (use PowerShell syntax, not bash)
    - Working directory: {os.getcwd()}
    - Python: {sys.version.split()[0]}
    - Today's date: {date.today().isoformat()}

    # Tools
    {_tool_inventory()}

    # Working rules
    - Tool outputs longer than {MAX_RESULT} characters are truncated. Prefer narrow
      requests: read a specific file, list a specific directory, filter results.
    - write_file, edit_file and powershell_command require user confirmation.
      Briefly state what you are about to do before calling them.
    - Read a file before editing it. On any tool error, read the error message
      and change your approach instead of retrying the same call.
    - Use list_files to explore before reading files.
    - Keep answers concise. Summarize tool output instead of repeating it.
    """
