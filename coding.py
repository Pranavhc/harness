import os
import subprocess
from tools import tool
from guardrails import budget

def _get_weather(city):
    return f"The current weather in {city} is sunny with a temperature of 25°C."

def _spent_budget():
    return str(budget)

def _list_files(path):
    try:
        return "\n".join(os.listdir(path))
    except FileNotFoundError:
        return f"Error: Directory '{path}' not found."
    except PermissionError:
        return f"Error: Permission denied for '{path}'."


def _read_file(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return f"Error: File '{file_path}' not found."
    except PermissionError:
        return f"Error: Permission denied for '{file_path}'."


def _write_file(file_path, content):
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"File written successfully: {file_path}"
    except FileNotFoundError:
        return f"Error: directory for '{file_path}' does not exist."
    except PermissionError:
        return f"Error: Permission denied for '{file_path}'."


def _edit_file(file_path, old_content, new_content):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            text = f.read()
        if old_content not in text:
            return f"Error: old_content not found in '{file_path}'."
        updated = text.replace(old_content, new_content, 1)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(updated)
        return f"File edited successfully: {file_path}"
    except FileNotFoundError:
        return f"Error: File '{file_path}' not found."
    except PermissionError:
        return f"Error: Permission denied for '{file_path}'."


def _powershell_command(command):
    try:
        result = subprocess.run(
            ["powershell", "-Command", command],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        return "Error: command timed out after 60 seconds."
    streams = [s for s in (result.stdout, result.stderr) if s]
    output = "\n".join(streams) or "(no output)"
    return f"{output}\n[exit code: {result.returncode}]"


TOOLS = [
    tool(
        name="get_weather",
        description="Get the current weather for a specified city.",
        fields={
            "city": {"type": "string", "description": "The name of the city to get the weather for."}
        },
        run=_get_weather,
    ),

    tool(
        name="spent_budget",
        description="Check if the budget has been exceeded.",
        fields={},
        run=_spent_budget,
    ),

    tool(
        name="list_files",
        description="List all files in a specified directory.",
        fields={
            "path": {"type": "string", "description": "The directory path to list."}
        },
        run=_list_files,
    ),

    tool(
        name="read_file",
        description="Read the contents of a file.",
        fields={
            "file_path": {"type": "string", "description": "The path of the file to read."}
        },
        run=_read_file,
    ),

    tool(
        name="write_file",
        description="Write content to a file.",
        fields={
            "file_path": {"type": "string", "description": "The path of the file to write."},
            "content": {"type": "string", "description": "The content to write to the file."}
        },
        run=_write_file,
    ),

    tool(
        name="edit_file",
        description="Edit the contents of a file by replacing old content with new content.",
        fields={
            "file_path": {"type": "string", "description": "The path of the file to edit."},
            "old_content": {"type": "string", "description": "The old content to be replaced."},
            "new_content": {"type": "string", "description": "The new content to write to the file."}
        },
        run=_edit_file,
    ),

    tool(
        name="powershell_command",
        description="Execute a PowerShell command.",
        fields={
            "command": {"type": "string", "description": "The PowerShell command to execute."}
        },
        run=_powershell_command,
    ),
]