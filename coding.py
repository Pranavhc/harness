import os
import re
import json
import urllib.request
import subprocess
from tools import tool
from guardrails import budget, _denied_path


def _get_weather(city):
    """Real weather via Open-Meteo (free, no API key): geocode then forecast."""
    try:
        geo_url = ("https://geocoding-api.open-meteo.com/v1/search?name="
                   + urllib.request.quote(city) + "&count=1")
        with urllib.request.urlopen(geo_url, timeout=15) as r:
            geo = json.load(r)
        if not geo.get("results"):
            return f"Error: city '{city}' not found."
        loc = geo["results"][0]
        wx_url = ("https://api.open-meteo.com/v1/forecast?latitude="
                  f"{loc['latitude']}&longitude={loc['longitude']}"
                  "&current=temperature_2m,weather_code,wind_speed_10m")
        with urllib.request.urlopen(wx_url, timeout=15) as r:
            wx = json.load(r)["current"]
        return (f"Weather in {loc['name']}, {loc.get('country', '')}: "
                f"{wx['temperature_2m']}°C, wind {wx['wind_speed_10m']} km/h "
                f"(weather code {wx['weather_code']}).")
    except Exception as e:
        return f"Error fetching weather: {e}"

def _spent_budget():
    return str(budget)

def _list_files(path):
    try:
        return "\n".join(os.listdir(path))
    except FileNotFoundError:
        return f"Error: Directory '{path}' not found."
    except PermissionError:
        return f"Error: Permission denied for '{path}'."


def _read_file(file_path, offset=1, limit=2000):
    """Read lines [offset, offset+limit) (1-based). Returns a header with the
    total line count so the agent knows how much remains."""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            lines = f.readlines()
    except FileNotFoundError:
        return f"Error: File '{file_path}' not found."
    except PermissionError:
        return f"Error: Permission denied for '{file_path}'."
    except UnicodeError:
        return f"Error: '{file_path}' is not readable as text."

    total = len(lines)
    start = max(offset, 1) - 1
    end = start + max(limit, 1)
    window = lines[start:end]
    if not window:
        return f"Error: offset {offset} is beyond end of file ({total} lines)."
    numbered = "".join(f"{start + i + 1}: {line}" for i, line in enumerate(window))
    remaining = total - end
    tail = f"\n[{remaining} more lines. Use offset={end + 1} to continue.]" if remaining > 0 else ""
    return f"[file has {total} lines]\n{numbered}{tail}"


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


def _glob_to_regex(glob: str) -> re.Pattern:
    """Translate a shell glob like '*.py' into a regex."""
    parts = [re.escape(c) if c not in "*?" else ("[^/]*" if c == "*" else ".") for c in glob]
    return re.compile("".join(parts) + r"\Z", re.IGNORECASE)


def _search_text(pattern, path=".", glob="*", max_results=50):
    """Regex search across files under path. Read-only; skips binary files,
    protected paths (.gitignore), and oversized matches."""
    try:
        regex = re.compile(pattern)
    except re.error as e:
        return f"Error: invalid regex pattern: {e}"
    glob_re = _glob_to_regex(glob)

    if _denied_path(path):
        return f"Error: '{path}' is protected (listed in .gitignore)."

    hits, scanned = [], 0
    for root, dirs, files in os.walk(path):
        rel_root = os.path.relpath(root)
        dirs[:] = [d for d in dirs if _denied_path(os.path.join(rel_root, d)) is None]
        for name in files:
            full = os.path.join(root, name)
            rel = os.path.relpath(full)
            if _denied_path(rel) is not None: continue
            if not glob_re.match(name): continue
            try:
                if os.path.getsize(full) > 1_000_000: continue  # skip binaries/large files
                with open(full, 'r', encoding='utf-8', errors='replace') as f:
                    text = f.read()
            except OSError: continue
            scanned += 1
            if '\x00' in text: continue  # binary
            for i, line in enumerate(text.splitlines(), 1):
                if regex.search(line):
                    hits.append(f"{rel}:{i}: {line.strip()[:200]}")
                    if len(hits) >= max_results:
                        hits.append(f"[stopped at {max_results} matches - refine the pattern]")
                        return f"[scanned {scanned} files]\n" + "\n".join(hits)
    if not hits:
        return f"[scanned {scanned} files] No matches for '{pattern}'."
    return f"[scanned {scanned} files]\n" + "\n".join(hits)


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
        description="Read the contents of a file, paged by line numbers. Returns numbered lines with the total line count.",
        fields={
            "file_path": {"type": "string", "description": "The path of the file to read."},
            "offset": {"type": "integer", "description": "1-based line number to start reading from. Defaults to 1.", "optional": True},
            "limit": {"type": "integer", "description": "Number of lines to read. Defaults to 2000.", "optional": True}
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
        name="search_text",
        description="Search for a regex pattern across files in a directory tree. Read-only, no confirmation needed.",
        fields={
            "pattern": {"type": "string", "description": "The regex pattern to search for."},
            "path": {"type": "string", "description": "Directory to search in. Defaults to the working directory.", "optional": True},
            "glob": {"type": "string", "description": "Filename filter, e.g. '*.py'. Defaults to all files.", "optional": True},
            "max_results": {"type": "integer", "description": "Maximum number of matching lines to return. Defaults to 50.", "optional": True}
        },
        run=_search_text,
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