
import json


class ModelResponseHandler:
    """
    Translate AI model function calls into BURHAN tool requests.

    This handler never executes files directly.
    Tool execution must go through the existing handler,
    adapter, and secure gateway.
    """

    def __init__(self, tool_request_handler):
        self.tool_request_handler = tool_request_handler

    def handle_function_call(
        self,
        api_key: str | None,
        function_name: str,
        arguments_json: str,
    ) -> dict:
        """
        Validate and forward a model-generated function call.
        """

        if function_name != "read_file":
            return {
                "allowed": False,
                "executed": False,
                "error": "Unsupported model tool.",
            }

        if not isinstance(arguments_json, str):
            return {
                "allowed": False,
                "executed": False,
                "error": "Invalid model tool arguments.",
            }

        try:
            arguments = json.loads(arguments_json)
        except (ValueError, TypeError):
            return {
                "allowed": False,
                "executed": False,
                "error": "Invalid model tool arguments.",
            }

        if not isinstance(arguments, dict):
            return {
                "allowed": False,
                "executed": False,
                "error": "Invalid model tool arguments.",
            }

        return self.tool_request_handler.handle(
            api_key=api_key,
            request={
                "tool": function_name,
                "arguments": arguments,
            },
        )
