
import json


class ToolResultFormatter:
    """
    Format BURHAN gateway results for an AI model.

    Only the controlled gateway result is returned.
    API keys and other credentials must never be included.
    """

    def format_result(self, dispatched_result: dict) -> dict:
        """
        Build an OpenAI Responses API function_call_output item.
        """
        if not isinstance(dispatched_result, dict):
            raise ValueError("Invalid dispatched tool result.")

        call_id = dispatched_result.get("call_id")
        result = dispatched_result.get("result")

        if not isinstance(call_id, str) or not call_id:
            raise ValueError("Invalid function call ID.")

        if not isinstance(result, dict):
            raise ValueError("Invalid gateway result.")

        # Return only explicitly permitted fields.
        safe_result = {
            key: result[key]
            for key in (
                "allowed",
                "executed",
                "tool",
                "request_id",
                "reason",
                "error",
                "content",
            )
            if key in result
        }

        return {
            "type": "function_call_output",
            "call_id": call_id,
            "output": json.dumps(safe_result),
        }
