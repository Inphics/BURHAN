
import pytest

from backend.app.agents.model_response_handler import ModelResponseHandler


def test_model_response_handler_forwards_valid_tool_call():
    """A valid model function call must reach the tool request handler."""

    class RecordingToolRequestHandler:
        def __init__(self):
            self.received = None

        def handle(self, api_key, request):
            self.received = {
                "api_key": api_key,
                "request": request,
            }
            return {
                "allowed": True,
                "executed": True,
                "content": "Approved sandbox document.",
            }

    tool_handler = RecordingToolRequestHandler()

    handler = ModelResponseHandler(
        tool_request_handler=tool_handler,
    )

    result = handler.handle_function_call(
        api_key="test-agent-key",
        function_name="read_file",
        arguments_json='{"path": "example.txt"}',
    )

    assert tool_handler.received == {
        "api_key": "test-agent-key",
        "request": {
            "tool": "read_file",
            "arguments": {"path": "example.txt"},
        },
    }

    assert result["allowed"] is True
    assert result["executed"] is True
    assert result["content"] == "Approved sandbox document."


def test_model_response_handler_rejects_unsupported_tool():
    """Unsupported model tools must never reach the tool handler."""

    class ForbiddenToolRequestHandler:
        def handle(self, api_key, request):
            raise AssertionError("Tool handler must not be called.")

    handler = ModelResponseHandler(
        tool_request_handler=ForbiddenToolRequestHandler(),
    )

    result = handler.handle_function_call(
        api_key="test-agent-key",
        function_name="delete_file",
        arguments_json='{"path": "example.txt"}',
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Unsupported model tool."


@pytest.mark.parametrize(
    "arguments_json",
    [
        "",
        "{invalid json}",
        "null",
        "[]",
        '"example.txt"',
        "123",
        None,
    ],
)
def test_model_response_handler_rejects_invalid_arguments(arguments_json):
    """Invalid tool arguments must not reach BURHAN's tool handler."""

    class ForbiddenToolRequestHandler:
        def handle(self, api_key, request):
            raise AssertionError("Tool handler must not be called.")

    handler = ModelResponseHandler(
        tool_request_handler=ForbiddenToolRequestHandler(),
    )

    result = handler.handle_function_call(
        api_key="test-agent-key",
        function_name="read_file",
        arguments_json=arguments_json,
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Invalid model tool arguments."


def test_model_response_handler_preserves_gateway_denial():
    """A gateway denial must remain a denial."""

    class DenyingToolRequestHandler:
        def handle(self, api_key, request):
            return {
                "allowed": False,
                "executed": False,
                "error": "Tool execution denied by policy.",
            }

    handler = ModelResponseHandler(
        tool_request_handler=DenyingToolRequestHandler(),
    )

    result = handler.handle_function_call(
        api_key="test-agent-key",
        function_name="read_file",
        arguments_json='{"path": "secret.txt"}',
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Tool execution denied by policy."
