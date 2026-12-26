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
    found = next(tool for tool in tools if tool['definition']['name'] == name)
    return found['run'](**input)
