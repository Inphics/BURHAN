
class ModelToolDispatcher:
    """
    Dispatch model-generated tool calls through BURHAN.

    The dispatcher does not execute tools directly.
    The model response handler and secure gateway enforce
    the supported tool interface and security checks.
    """

    def __init__(self, model_response_handler):
        self.model_response_handler = model_response_handler

    def dispatch(self, api_key: str | None, function_call) -> dict:
        """
        Process an OpenAI Responses API function-call item.

        The API key is supplied by the trusted application,
        never taken from model-generated arguments.
        """

        if getattr(function_call, "type", None) != "function_call":
            return {
                "allowed": False,
                "executed": False,
                "error": "Invalid model function call.",
            }

        name = getattr(function_call, "name", None)
        arguments = getattr(function_call, "arguments", None)
        call_id = getattr(function_call, "call_id", None)

        if (
            not isinstance(name, str)
            or not name
            or not isinstance(arguments, str)
            or not isinstance(call_id, str)
            or not call_id
        ):
            return {
                "allowed": False,
                "executed": False,
                "error": "Invalid model function call.",
            }

        result = self.model_response_handler.handle_function_call(
            api_key=api_key,
            function_name=name,
            arguments_json=arguments,
        )

        return {
            "call_id": call_id,
            "result": result,
        }
