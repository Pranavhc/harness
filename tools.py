def tool(name, description, fields, run):
    required = [key for key, spec in fields.items() if not spec.get("optional")]
    for spec in fields.values():
        spec.pop("optional", None)  # harness-internal flag, not part of the JSON schema
    return {
        'definition': {
            "name": name,
            "description": description,
            "input_schema": {
                "type": "object",
                "properties": fields,
                "required": required
            }
        },
        'run': run
    }


def run_tool(tools, name, input):
    try:
        found = next(tool for tool in tools if tool['definition']['name'] == name)
    except StopIteration:
        raise ValueError(f"Unknown tool: '{name}'. Available tools: "
                         f"{', '.join(t['definition']['name'] for t in tools)}")
    return found['run'](**input)
