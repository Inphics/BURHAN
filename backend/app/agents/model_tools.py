
"""
Tool definitions offered to an AI model.

The model can request a tool, but BURHAN must approve
and execute that request through its secure gateway.
"""

READ_FILE_TOOL = {
    "type": "function",
    "name": "read_file",
    "description": (
        "Read a UTF-8 text file from BURHAN's approved sandbox. "
        "Use a relative path such as example.txt. "
        "Do not request absolute paths or parent-directory traversal."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": (
                    "Relative path to a text file inside "
                    "the approved sandbox."
                ),
            }
        },
        "required": ["path"],
        "additionalProperties": False,
    },
    "strict": True,
}


MODEL_TOOLS = [READ_FILE_TOOL]
