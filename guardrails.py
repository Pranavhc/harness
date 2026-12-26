import json

MAX_STEPS = 25
MAX_TOKENS = 300_000
ASK_FIRST = set(['write_file', 'edit_file', 'powershell_command'])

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

def gate(name, input):
    if name not in ASK_FIRST: return 
    if not confirm(f"Allow '{name}' '{json.dumps(input)}'?"):
        return f"User denied the permission to execute '{name}'. Ask them what to do instead."
    

def confirm(question:str) -> bool:
    """Ask the user a yes/no question and return True for yes and False for no."""
    while True:
        answer = input(f"{question} (y/n): ").strip().lower()
        if answer in ['y', 'yes']:
            return True
        elif answer in ['n', 'no']:
            return False
        else:
            print("Please answer with 'y' or 'n'.")