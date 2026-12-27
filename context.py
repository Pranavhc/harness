MAX_RESULT = 12_000         # chars (not tokens) kept per tool result
COMPACT_FRACTION = 0.6      # trigger server-side compaction at 60% of the model's window

# Keep in sync with `Models` in agent.py. Only used for cloud providers today
# (local ollama endpoints get no server-side compaction since they may reject
# the beta params); the entries still document each model's real window.
CONTEXT_WINDOWS = {
    "qwen3:1.7b":                      32_768,
    "qwen3.5:9b":                     262_144,
    "hf/zai-org/glm-5.3-flash:wafer": 10_000_000,
}

def build_request_kwargs(model: str, provider: str) -> dict:
    """Request-level extras sent to client.beta.messages.create(**kwargs).

    cache_control is a per-content-block annotation (see agent.stamp_cache). 
    Compaction is only sent to cloud providers, since local ollama endpoints 
    may reject the beta params.
    """
    if provider != "cloud":
        return {}
    return {
        "betas": ["compact-2026-01-12"],
        "context_management": {
            "edits": [
                {
                    "type": "compact_20260112",
                    "trigger": {
                        "type": "input_tokens",
                        "value": int(CONTEXT_WINDOWS[model] * COMPACT_FRACTION),
                    },
                    "keep": 20_000,           # always retain the most recent tokens
                    "clear_at_least": 10_000, # don't churn the cache for tiny savings
                }
            ]
        },
    }

def fit(output) -> str:
    """Middle-out truncate any oversized tool result to MAX_RESULT chars,
    keeping both the start (usually the important part) and the end."""
    if not isinstance(output, str):
        output = str(output)
    if len(output) <= MAX_RESULT:
        return output
    head, tail = MAX_RESULT - MAX_RESULT // 4, MAX_RESULT // 4
    omitted = len(output) - head - tail
    return f"{output[:head]}\n[...{omitted} chars omitted. Ask for a shorter result...]\n{output[-tail:]}"
