import json
import os

MAX_STEPS = 25
MAX_TOKENS = 300_000
ASK_FIRST = set(['write_file', 'edit_file', 'powershell_command'])

def _load_gitignore() -> set[str]:
    """Protected paths (secrets, caches, scratch files) synced from .gitignore."""
    try:
        with open('.gitignore', 'r', encoding='utf-8') as f:
            return {line.strip() for line in f
                    if line.strip() and not line.strip().startswith('#')}
    except FileNotFoundError:
        return set()

DENY_READ = _load_gitignore()

def _denied_path(path: str) -> str | None:
    """Return the protected entry if any path component matches it, else None."""
    parts = [p for p in os.path.normpath(path).replace('\\', '/').split('/') if p not in ('', '.')]
    for part in parts:
        if part in DENY_READ:
            return part
    return None

class Budget:
    def __init__(self):
        self.steps = 0
        self.tokens = 0

    def count(self, used: int) -> None:
        self.steps += 1
        self.tokens += used

    def spent(self) -> bool:
        return self.steps >= MAX_STEPS or self.tokens >= MAX_TOKENS

    def __str__(self) -> str:
        return f"{self.steps}/{MAX_STEPS} steps and {self.tokens}/{MAX_TOKENS} tokens"
budget = Budget()

def gate(name, args):
    if name == 'read_file':
        denied = _denied_path(args.get('file_path', ''))
        if denied:
            return (f"Access denied: '{denied}' is protected (listed in .gitignore). "
                    "Do not read its contents; ask the user for anything needed from it.")
    if name == 'powershell_command':
        # PowerShell can read any file, so the read_file deny-list is only
        # enforced if the command text is also checked against it.
        hit = _denied_path(args.get('command', ''))
        if hit:
            if not confirm(f"WARNING: command references protected path '{hit}'. Allow anyway?"):
                return (f"User denied a command referencing protected path '{hit}'. "
                        "Do not attempt to read protected files; ask the user instead.")
    if name not in ASK_FIRST: return
    if not confirm(f"Allow '{name}' '{json.dumps(args)}'?"):
        return f"User denied the permission to execute '{name}'. Ask them what to do instead."
    

def confirm(question:str) -> bool:
    """Ask the user a yes/no question and return True for yes and False for no.
    Falls back to False (denied) on EOF/Ctrl+C instead of raising."""
    while True:
        try:
            answer = input(f"{question} (y/n): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if answer in ['y', 'yes']:
            return True
        elif answer in ['n', 'no']:
            return False
        else:
            print("Please answer with 'y' or 'n'.")