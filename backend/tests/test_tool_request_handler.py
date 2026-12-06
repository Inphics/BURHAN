
import pytest

from backend.app.agents.tool_request_handler import ToolRequestHandler


def test_handler_forwards_valid_request():
    """Valid requests must reach the adapter unchanged."""

    class RecordingAdapter:
        def __init__(self):
            self.received = None

        def request_tool(self, api_key, tool, arguments):
            self.received = {
                "api_key": api_key,
                "tool": tool,
                "arguments": arguments,
            }
            return {
                "allowed": True,
                "executed": True,
                "content": "Approved test document.",
            }

    adapter = RecordingAdapter()
    handler = ToolRequestHandler(adapter=adapter)

    result = handler.handle(
        api_key="test-agent-key",
        request={
            "tool": "read_file",
            "arguments": {"path": "example.txt"},
        },
    )

    assert adapter.received == {
        "api_key": "test-agent-key",
        "tool": "read_file",
        "arguments": {"path": "example.txt"},
    }
    assert result["allowed"] is True
    assert result["executed"] is True
    assert result["content"] == "Approved test document."


@pytest.mark.parametrize(
    "tool_request",
    [
        None,
        "read_file",
        [],
        {},
        {"tool": "read_file"},
        {"arguments": {"path": "example.txt"}},
        {"tool": "", "arguments": {}},
        {"tool": 123, "arguments": {}},
        {"tool": "read_file", "arguments": None},
        {"tool": "read_file", "arguments": "example.txt"},
        {
            "tool": "read_file",
            "arguments": {"path": "example.txt"},
            "extra": True,
        },
    ],
)
def test_handler_rejects_malformed_requests(tool_request):
    """Malformed requests must never reach the adapter."""

    class ForbiddenAdapter:
        def request_tool(self, api_key, tool, arguments):
            raise AssertionError("Adapter must not be called.")

    handler = ToolRequestHandler(adapter=ForbiddenAdapter())

    result = handler.handle(
        api_key="test-agent-key",
        request=tool_request,
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Invalid tool request."


def test_handler_preserves_gateway_denial():
    """A denied operation must remain denied."""

    class DenyingAdapter:
        def request_tool(self, api_key, tool, arguments):
            return {
                "allowed": False,
                "executed": False,
                "error": "Tool execution denied by policy.",
            }

    handler = ToolRequestHandler(adapter=DenyingAdapter())

    result = handler.handle(
        api_key="test-agent-key",
        request={
            "tool": "read_file",
            "arguments": {"path": "secret.txt"},
        },
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Tool execution denied by policy."
