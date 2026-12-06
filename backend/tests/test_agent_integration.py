
from backend.app.agents.agent_adapter import AgentAdapter
from backend.app.agents.tool_request_handler import ToolRequestHandler
from backend.app.execution.secure_tool_gateway import SecureToolGateway


class RecordingAuditLogger:
    """Capture audit records without modifying the real database."""

    def __init__(self):
        self.events = []

    def log(self, **kwargs):
        self.events.append(kwargs)
        return kwargs


def test_agent_integration_reads_approved_file(tmp_path, monkeypatch):
    """An authenticated tool request completes the full gateway flow."""

    # Use temporary test credentials and signing configuration.
    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")
    monkeypatch.setenv("BURHAN_AUDIT_HMAC_KEY", "test-hmac-key")
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "true")

    # Create a harmless file inside the temporary sandbox.
    sample_file = tmp_path / "example.txt"
    sample_file.write_text("BURHAN AGENT INTEGRATION TEST", encoding="utf-8")

    audit_logger = RecordingAuditLogger()

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=audit_logger,
    )

    adapter = AgentAdapter(gateway=gateway)
    handler = ToolRequestHandler(adapter=adapter)

    result = handler.handle(
        api_key="test-research-key",
        request={
            "tool": "read_file",
            "arguments": {"path": "example.txt"},
        },
    )

    # Confirm actual file execution.
    assert result["allowed"] is True
    assert result["executed"] is True
    assert result["content"] == "BURHAN AGENT INTEGRATION TEST"

    # Confirm the audit trail records intent and outcome.
    assert len(audit_logger.events) == 2

    intent, outcome = audit_logger.events

    assert intent["agent"] == "research_agent"
    assert intent["execution_status"] == "not_attempted"
    assert outcome["execution_status"] == "executed"

    assert intent["request_id"] == outcome["request_id"]
    assert result["request_id"] == intent["request_id"]


def test_agent_integration_rejects_invalid_credentials(
    tmp_path, monkeypatch
):
    """An unauthenticated request cannot access sandbox contents."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")
    monkeypatch.setenv("BURHAN_AUDIT_HMAC_KEY", "test-hmac-key")
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "true")

    sample_file = tmp_path / "example.txt"
    sample_file.write_text("PRIVATE SANDBOX CONTENT", encoding="utf-8")

    audit_logger = RecordingAuditLogger()

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=audit_logger,
    )

    adapter = AgentAdapter(gateway=gateway)
    handler = ToolRequestHandler(adapter=adapter)

    result = handler.handle(
        api_key="invalid-key",
        request={
            "tool": "read_file",
            "arguments": {"path": "example.txt"},
        },
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Authentication failed."
    assert "PRIVATE SANDBOX CONTENT" not in str(result)

    # Authentication failed, so no authorized execution intent was recorded.
    assert audit_logger.events == []
