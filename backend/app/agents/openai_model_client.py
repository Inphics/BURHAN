
from openai import OpenAI

from backend.app.agents.model_tools import MODEL_TOOLS


class OpenAIModelClient:
    """
    Request model responses with BURHAN's approved tool definition.

    This class does not execute tools or access files.
    Tool execution is handled separately by BURHAN.
    """

    def __init__(self, client=None, model="gpt-4.1-mini"):
        # Dependency injection lets tests use a fake API client.
        # A real OpenAI client is created only when needed.
        self.client = client
        self.model = model

    def request_response(self, prompt: str):
        """
        Ask the model for a response.

        The model may return a read_file function call.
        This method does not execute that call.
        """
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Prompt must be a non-empty string.")

        if self.client is None:
            self.client = OpenAI()

        return self.client.responses.create(
            model=self.model,
            instructions=(
                "You are a file-reading assistant integrated with "
                "BURHAN. Use the read_file tool only when a file "
                "read is needed. Do not assume a tool request has "
                "been approved or executed until BURHAN returns "
                "the actual result."
            ),
            input=prompt,
            tools=MODEL_TOOLS,
            tool_choice="auto",
            max_output_tokens=300,
        )

    def continue_with_tool_results(
        self,
        response_id: str,
        tool_outputs: list[dict],
    ):
        """
        Continue a model conversation using BURHAN tool results.

        This method sends already-formatted tool outputs to the
        OpenAI Responses API. It does not execute tools itself.
        """
        if not isinstance(response_id, str) or not response_id:
            raise ValueError("Response ID must be a non-empty string.")

        if not isinstance(tool_outputs, list) or not tool_outputs:
            raise ValueError("Tool outputs must be a non-empty list.")

        for output in tool_outputs:
            if not isinstance(output, dict):
                raise ValueError("Invalid tool output.")

            if output.get("type") != "function_call_output":
                raise ValueError("Invalid tool output type.")

            if not isinstance(output.get("call_id"), str):
                raise ValueError("Invalid tool call ID.")

            if not isinstance(output.get("output"), str):
                raise ValueError("Invalid tool output content.")

        if self.client is None:
            self.client = OpenAI()

        return self.client.responses.create(
            model=self.model,
            previous_response_id=response_id,
            input=tool_outputs,
            tools=MODEL_TOOLS,
            tool_choice="none",
            instructions=(
                "You are an assistant integrated with BURHAN. "
                "Use the supplied tool results to answer the user. "
                "If BURHAN denied or failed an operation, explain "
                "that it was not completed. Never claim that a "
                "denied tool request succeeded."
            ),
            max_output_tokens=300,
        )
