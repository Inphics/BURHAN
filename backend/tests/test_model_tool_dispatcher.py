
from types import SimpleNamespace

import pytest

from backend.app.agents.model_tool_dispatcher import ModelToolDispatcher


def test_dispatcher_forwards_valid_function_call():
    """A valid model tool call reaches the response handler."""

    class RecordingResponseHandler:
        def __init__(self):
            self.received = None

        def handle_function_call(
            self, api_key, function_name, arguments_json
        ):
            self.received = {
                "api_key": api_key,
                "function_name": function_name,
                "arguments_json": arguments_json,
            }
            return {
                "allowed": True,
                "executed": True,
                "content": "Approved test document.",
            }

    response_handler = RecordingResponseHandler()
    dispatcher = ModelToolDispatcher(
        model_response_handler=response_handler
    )

    function_call = SimpleNamespace(
        type="function_call",
        name="read_file",
        arguments='{"path": "example.txt"}',
        call_id="call-test-123",
    )

    result = dispatcher.dispatch(
        api_key="test-agent-key",
        function_call=function_call,
    )

    assert response_handler.received == {
        "api_key": "test-agent-key",
        "function_name": "read_file",
        "arguments_json": '{"path": "example.txt"}',
    }

    assert result["call_id"] == "call-test-123"
    assert result["result"]["allowed"] is True
    assert result["result"]["executed"] is True
    assert result["result"]["content"] == "Approved test document."


@pytest.mark.parametrize(
    "function_call",
    [
        None,
        {},
        SimpleNamespace(type="message"),
        SimpleNamespace(
            type="function_call",
            name="read_file",
            arguments="{}",
            call_id=None,
        ),
        SimpleNamespace(
            type="function_call",
            name="",
            arguments="{}",
            call_id="call-123",
        ),
        SimpleNamespace(
            type="function_call",
            name="read_file",
            arguments=None,
            call_id="call-123",
        ),
        SimpleNamespace(
            type="function_call",
            name="read_file",
            arguments="{}",
            call_id="",
        ),
    ],
)
def test_dispatcher_rejects_invalid_function_calls(function_call):
    """Malformed model responses must not reach the tool handler."""

    class ForbiddenResponseHandler:
        def handle_function_call(self, **kwargs):
            raise AssertionError("Response handler must not be called.")

    dispatcher = ModelToolDispatcher(
        model_response_handler=ForbiddenResponseHandler()
    )

    result = dispatcher.dispatch(
        api_key="test-agent-key",
        function_call=function_call,
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Invalid model function call."


def test_dispatcher_preserves_gateway_denial():
    """A denied tool request must remain denied."""

    class DenyingResponseHandler:
        def handle_function_call(
            self, api_key, function_name, arguments_json
        ):
            return {
                "allowed": False,
                "executed": False,
                "error": "Tool execution denied by policy.",
            }

    dispatcher = ModelToolDispatcher(
        model_response_handler=DenyingResponseHandler()
    )

    function_call = SimpleNamespace(
        type="function_call",
        name="read_file",
        arguments='{"path": "secret.txt"}',
        call_id="call-denied-123",
    )

    result = dispatcher.dispatch(
        api_key="test-agent-key",
        function_call=function_call,
    )

    assert result["call_id"] == "call-denied-123"
    assert result["result"]["allowed"] is False
    assert result["result"]["executed"] is False
    assert result["result"]["error"] == "Tool execution denied by policy."
