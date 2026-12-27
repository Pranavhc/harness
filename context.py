MAX_RESULT = 12_000
COMPACT_AT = 90_000

CONTEX = {
    'cache_control': {'type': 'ephemeral'}, # cache 
    'betas': ["compact-2026-01-12"],
    'context_management': {
        'edits': [
            {
                'type': 'compact_20260112', 
                'trigger':{'type': 'input_tokens', 'value': COMPACT_AT}
            }
        ]
    }
}

def fit(output:str):
    out_size = len(output)
    if out_size <= MAX_RESULT: return output
    return f"{output[:MAX_RESULT]}\n[cut: {out_size - MAX_RESULT} more characters. Ask for a shorter result.]"