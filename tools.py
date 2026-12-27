def tool(name, description, fields, run):
    return {
        'definition': {
            "name": name,
            "description": description,
            "input_schema": {
                "type": "object",
                "properties": fields,
                "required": list(fields.keys())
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
