
from backend.app.agents.tool_result_formatter import ToolResultFormatter


class AgentRunner:
    """
    Coordinate AI model responses and BURHAN tool execution.

    All file operations must pass through BURHAN's secure gateway.
    The runner never reads files directly.
    """

    def __init__(self, model_client, dispatcher, formatter=None):
        self.model_client = model_client
        self.dispatcher = dispatcher
        self.formatter = (
            formatter if formatter is not None else ToolResultFormatter()
        )

    def run(self, prompt: str, api_key: str | None) -> dict:
        """
        Run one bounded model interaction with approved tools.

        Tool results are returned to the model for a final answer.
        No additional model tool calls are permitted during continuation.
        """
        response = self.model_client.request_response(prompt)

        tool_results = []
        tool_outputs = []

        for item in response.output:
            if getattr(item, "type", None) != "function_call":
                continue

            dispatched = self.dispatcher.dispatch(
                api_key=api_key,
                function_call=item,
            )

            tool_results.append(dispatched)

            # Only valid dispatched calls can be sent back to the model.
            if (
                isinstance(dispatched, dict)
                and "call_id" in dispatched
                and "result" in dispatched
            ):
                tool_outputs.append(
                    self.formatter.format_result(dispatched)
                )

        final_text = response.output_text
        final_response_id = response.id

        if tool_outputs:
            continuation = self.model_client.continue_with_tool_results(
                response_id=response.id,
                tool_outputs=tool_outputs,
            )

            final_text = continuation.output_text
            final_response_id = continuation.id

        return {
            "response_id": final_response_id,
            "text": final_text,
            "tool_results": tool_results,
        }
