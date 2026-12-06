
from backend.app.agents.agent_adapter import AgentAdapter


def test_adapter_forwards_tool_request_to_gateway():
    """The adapter forwards credentials and tool arguments unchanged."""

    class RecordingGateway:
        def __init__(self):
            self.received = None

        def execute_controlled(self, api_key, tool, arguments):
            self.received = {
                "api_key": api_key,
                "tool": tool,
                "arguments": arguments,
            }
            return {"allowed": True, "executed": True}

    gateway = RecordingGateway()
    adapter = AgentAdapter(gateway=gateway)

    result = adapter.request_tool(
        api_key="test-agent-key",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert gateway.received == {
        "api_key": "test-agent-key",
        "tool": "read_file",
        "arguments": {"path": "example.txt"},
    }
    assert result == {"allowed": True, "executed": True}


def test_adapter_preserves_gateway_denial():
    """The adapter must not override a denied tool request."""

    class DenyingGateway:
        def execute_controlled(self, api_key, tool, arguments):
            return {
                "allowed": False,
                "executed": False,
                "error": "Tool execution denied by policy.",
            }

    adapter = AgentAdapter(gateway=DenyingGateway())

    result = adapter.request_tool(
        api_key="test-agent-key",
        tool="read_file",
        arguments={"path": "secret.txt"},
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Tool execution denied by policy."


def test_adapter_propagates_gateway_failure():
    """The adapter must not hide security gateway failures."""

    class FailingGateway:
        def execute_controlled(self, api_key, tool, arguments):
            raise RuntimeError("Gateway unavailable.")

    adapter = AgentAdapter(gateway=FailingGateway())

    try:
        adapter.request_tool(
            api_key="test-agent-key",
            tool="read_file",
            arguments={"path": "example.txt"},
        )
    except RuntimeError as error:
        assert str(error) == "Gateway unavailable."
    else:
        raise AssertionError("Gateway failure was unexpectedly suppressed.")
