
from backend.app.execution.secure_tool_gateway import SecureToolGateway

def test_gateway_authorizes_read_without_executing(tmp_path):
    """An authorized agent may pass policy checks, but no tool runs."""

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    result = gateway.execute(
        agent="research_agent",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is True
    assert result["executed"] is False
    assert result["tool"] == "read_file"
    assert result["error"] == "Real tool execution is not implemented yet."

def test_gateway_does_not_read_files_before_authorization(tmp_path):
    """A denied request must not expose file contents."""

    secret_file = tmp_path / "secret.txt"
    secret_file.write_text("CONFIDENTIAL TEST CONTENT", encoding="utf-8")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    result = gateway.execute(
        agent="unknown_agent",
        tool="read_file",
        arguments={"path": "secret.txt"},
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert "CONFIDENTIAL TEST CONTENT" not in str(result)

import pytest

@pytest.mark.parametrize(
    "path",
    [
        "example.txt",
        "documents/report.txt",
        "reports/2026/summary.md",
    ],
)
def test_gateway_accepts_valid_relative_paths(tmp_path, path):
    """Valid relative file paths should pass preliminary validation."""

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.validate_relative_path(path) is True


@pytest.mark.parametrize(
    "path",
    [
        "../secret.txt",
        "documents/../../secret.txt",
        "/etc/passwd",
        "",
        ".",
        "\x00secret.txt",
        None,
        123,
    ],
)
def test_gateway_rejects_unsafe_paths(tmp_path, path):
    """Unsafe or malformed paths must be rejected."""

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.validate_relative_path(path) is False

def test_gateway_reads_regular_sandbox_file(tmp_path):
    """A regular UTF-8 file inside the sandbox can be read."""
    sandbox_file = tmp_path / "example.txt"
    sandbox_file.write_text("BURHAN SAFE TEST", encoding="utf-8")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway._read_sandbox_file("example.txt") == "BURHAN SAFE TEST"

def test_gateway_reads_nested_sandbox_file(tmp_path):
    """Files in regular subdirectories can be read."""
    documents = tmp_path / "documents"
    documents.mkdir()

    sandbox_file = documents / "report.txt"
    sandbox_file.write_text("Approved report", encoding="utf-8")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway._read_sandbox_file("documents/report.txt") == "Approved report"

def test_gateway_blocks_directory_traversal(tmp_path):
    """Parent-directory traversal must not expose outside files."""
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()

    outside_file = tmp_path / "secret.txt"
    outside_file.write_text("PRIVATE CONTENT", encoding="utf-8")

    gateway = SecureToolGateway(sandbox_directory=sandbox)

    with pytest.raises(ValueError, match="Invalid sandbox file path"):
        gateway._read_sandbox_file("../secret.txt")

def test_gateway_blocks_symbolic_link_escape(tmp_path):
    """A symlink inside the sandbox must not expose an outside file."""
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()

    outside_file = tmp_path / "secret.txt"
    outside_file.write_text("PRIVATE CONTENT", encoding="utf-8")

    (sandbox / "shortcut.txt").symlink_to(outside_file)

    gateway = SecureToolGateway(sandbox_directory=sandbox)

    with pytest.raises(OSError):
        gateway._read_sandbox_file("shortcut.txt")

def test_gateway_rejects_oversized_file(tmp_path):
    """Files larger than the configured limit must be rejected."""
    oversized_file = tmp_path / "large.txt"
    oversized_file.write_bytes(b"A" * (64 * 1024 + 1))

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    with pytest.raises(ValueError, match="size limit"):
        gateway._read_sandbox_file("large.txt")

def test_gateway_denies_unknown_agent(tmp_path):
    """An unknown agent must not receive tool authorization."""

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    result = gateway.execute(
        agent="unknown_agent",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Tool execution denied by policy."


def test_gateway_denies_unsupported_tool(tmp_path):
    """A tool outside the allowlist must always be rejected."""

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    result = gateway.execute(
        agent="admin_agent",
        tool="delete_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Unsupported tool."


def test_gateway_authorized_request_does_not_read_file(tmp_path):
    """Policy approval alone must not expose file contents."""

    secret_file = tmp_path / "example.txt"
    secret_file.write_text("PRIVATE TEST DATA", encoding="utf-8")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    result = gateway.execute(
        agent="research_agent",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is True
    assert result["executed"] is False
    assert "PRIVATE TEST DATA" not in str(result)


@pytest.mark.parametrize(
    "arguments",
    [
        {"path": "example.txt"},
        {"path": "documents/report.txt"},
    ],
)
def test_gateway_accepts_valid_tool_arguments(tmp_path, arguments):
    """Valid read_file arguments pass validation."""

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.validate_tool_arguments(
        "read_file", arguments
    ) is True

@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"path": ""},
        {"path": "../secret.txt"},
        {"path": "/etc/passwd"},
        {"path": None},
        {"path": 123},
        {"path": "example.txt", "extra": True},
        {"filename": "example.txt"},
        None,
        "example.txt",
        [],
    ],
)
def test_gateway_rejects_invalid_tool_arguments(tmp_path, arguments):
    """Malformed or unsafe arguments must fail validation."""

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.validate_tool_arguments(
        "read_file", arguments
    ) is False


def test_gateway_rejects_arguments_for_unsupported_tool(tmp_path):
    """Unsupported tools must not pass argument validation."""

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.validate_tool_arguments(
        "delete_file",
        {"path": "example.txt"},
    ) is False


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"path": "../secret.txt"},
        {"path": "/etc/passwd"},
        {"path": None},
        {"path": "example.txt", "extra": True},
        None,
    ],
)
def test_execute_rejects_invalid_arguments(tmp_path, arguments):
    """Invalid requests must be denied before execution."""

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    result = gateway.execute(
        agent="research_agent",
        tool="read_file",
        arguments=arguments,
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Invalid tool arguments."

def test_execute_rejects_invalid_arguments_before_policy_check(tmp_path):
    """Malformed requests must not even reach the policy engine."""

    class FailingPolicyEngine:
        def evaluate(self, agent, action):
            raise AssertionError("Policy engine should not be called.")

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        policy_engine=FailingPolicyEngine(),
    )

    result = gateway.execute(
        agent="research_agent",
        tool="read_file",
        arguments={"path": "../secret.txt"},
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Invalid tool arguments."

def test_gateway_authenticates_research_agent(tmp_path, monkeypatch):
    """A valid research API key resolves to research_agent."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.authenticate_request("test-research-key") == "research_agent"


def test_gateway_authenticates_admin_agent(tmp_path, monkeypatch):
    """A valid admin API key resolves to admin_agent."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.authenticate_request("test-admin-key") == "admin_agent"

@pytest.mark.parametrize("api_key", [None, "", "invalid-key"])
def test_gateway_rejects_invalid_api_keys(tmp_path, monkeypatch, api_key):
    """Missing and invalid API keys must not establish an identity."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.authenticate_request(api_key) is None


def test_gateway_rejects_duplicate_configured_keys(tmp_path, monkeypatch):
    """Duplicate agent keys must not authenticate either identity."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "duplicate-test-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "duplicate-test-key")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.authenticate_request("duplicate-test-key") is None


@pytest.mark.parametrize("api_key", [None, "", "invalid-key"])
def test_authenticated_execution_rejects_invalid_keys(
    tmp_path, monkeypatch, api_key
):
    """Invalid credentials must be rejected before policy evaluation."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")

    class FailingPolicyEngine:
        def evaluate(self, agent, action):
            raise AssertionError("Policy engine must not be called.")

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        policy_engine=FailingPolicyEngine(),
    )

    result = gateway.execute_authenticated(
        api_key=api_key,
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Authentication failed."

@pytest.mark.parametrize(
    ("api_key", "expected_agent"),
    [
        ("test-research-key", "research_agent"),
        ("test-admin-key", "admin_agent"),
    ],
)
def test_authenticated_execution_uses_verified_identity(
    tmp_path, monkeypatch, api_key, expected_agent
):
    """Authorization must use the identity derived from the API key."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")

    class RecordingPolicyEngine:
        def __init__(self):
            self.evaluated_agent = None

        def evaluate(self, agent, action):
            self.evaluated_agent = agent

            class Decision:
                allowed = True
                reason = "Test policy approval."

            return Decision()

    policy = RecordingPolicyEngine()

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        policy_engine=policy,
    )

    result = gateway.execute_authenticated(
        api_key=api_key,
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert policy.evaluated_agent == expected_agent
    assert result["allowed"] is True
    assert result["executed"] is False
    assert result["error"] == "Real tool execution is not implemented yet."


def test_invalid_key_never_reaches_file_reader(tmp_path, monkeypatch):
    """Failed authentication must not reach the file reader."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    def forbidden_read(path):
        raise AssertionError("File reader must not be called.")

    monkeypatch.setattr(gateway, "_read_sandbox_file", forbidden_read)

    result = gateway.execute_authenticated(
        api_key="invalid-key",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Authentication failed."


def test_policy_denial_never_reaches_file_reader(tmp_path, monkeypatch):
    """A policy-denied request must not reach the file reader."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")

    class DenyingPolicyEngine:
        def evaluate(self, agent, action):
            class Decision:
                allowed = False
                reason = "Permission denied for test."

            return Decision()

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        policy_engine=DenyingPolicyEngine(),
    )

    def forbidden_read(path):
        raise AssertionError("File reader must not be called.")

    monkeypatch.setattr(gateway, "_read_sandbox_file", forbidden_read)

    result = gateway.execute_authenticated(
        api_key="test-research-key",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == "Tool execution denied by policy."


def test_gateway_records_execution_intent(tmp_path):
    """Authorized execution intent includes the correct audit fields."""

    class RecordingAuditLogger:
        def __init__(self):
            self.events = []

        def log(self, **kwargs):
            self.events.append(kwargs)
            return kwargs

    audit_logger = RecordingAuditLogger()

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=audit_logger,
    )

    result = gateway.record_execution_intent(
        agent="research_agent",
        tool="read_file",
        reason="Policy permits reading.",
        request_id="test-request-123",
    )

    assert len(audit_logger.events) == 1
    assert result["agent"] == "research_agent"
    assert result["action"] == "read_file"
    assert result["allowed"] is True
    assert result["reason"] == "Policy permits reading."
    assert result["execution_status"] == "not_attempted"
    assert result["request_id"] == "test-request-123"


def test_gateway_propagates_audit_failure(tmp_path):
    """A failed audit write must raise an error."""

    class FailingAuditLogger:
        def log(self, **kwargs):
            raise RuntimeError("Test audit database failure.")

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=FailingAuditLogger(),
    )

    with pytest.raises(
        RuntimeError,
        match="Test audit database failure",
    ):
        gateway.record_execution_intent(
            agent="research_agent",
            tool="read_file",
            reason="Policy permits reading.",
            request_id="test-request-456",
        )

def test_gateway_audit_failure_does_not_read_file(tmp_path, monkeypatch):
    """Recording intent must never trigger a file read."""

    class FailingAuditLogger:
        def log(self, **kwargs):
            raise RuntimeError("Test audit database failure.")

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=FailingAuditLogger(),
    )

    def forbidden_read(path):
        raise AssertionError("File reader must not be called.")

    monkeypatch.setattr(gateway, "_read_sandbox_file", forbidden_read)

    with pytest.raises(RuntimeError):
        gateway.record_execution_intent(
            agent="research_agent",
            tool="read_file",
            reason="Policy permits reading.",
            request_id="test-request-789",
        )

@pytest.mark.parametrize(
    ("succeeded", "expected_status"),
    [
        (True, "executed"),
        (False, "failed"),
    ],
)
def test_gateway_records_execution_outcome(
    tmp_path, succeeded, expected_status
):
    """Execution outcomes must report the correct status."""

    class RecordingAuditLogger:
        def __init__(self):
            self.events = []

        def log(self, **kwargs):
            self.events.append(kwargs)
            return kwargs

    audit_logger = RecordingAuditLogger()

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=audit_logger,
    )

    result = gateway.record_execution_outcome(
        agent="research_agent",
        tool="read_file",
        reason="Policy permits reading.",
        request_id="test-request-123",
        succeeded=succeeded,
    )

    assert len(audit_logger.events) == 1
    assert result["agent"] == "research_agent"
    assert result["action"] == "read_file"
    assert result["allowed"] is True
    assert result["execution_status"] == expected_status
    assert result["request_id"] == "test-request-123"

def test_gateway_propagates_outcome_audit_failure(tmp_path):
    """A failed outcome audit write must not be silently ignored."""

    class FailingAuditLogger:
        def log(self, **kwargs):
            raise RuntimeError("Test outcome audit failure.")

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=FailingAuditLogger(),
    )

    with pytest.raises(
        RuntimeError,
        match="Test outcome audit failure",
    ):
        gateway.record_execution_outcome(
            agent="research_agent",
            tool="read_file",
            reason="Policy permits reading.",
            request_id="test-request-456",
            succeeded=True,
        )


@pytest.mark.parametrize(
    ("api_key", "tool", "arguments", "expected_error"),
    [
        (None, "read_file", {"path": "example.txt"}, "Authentication failed."),
        ("invalid-key", "read_file", {"path": "example.txt"}, "Authentication failed."),
        ("test-research-key", "delete_file", {"path": "example.txt"}, "Unsupported tool."),
        ("test-research-key", "read_file", {"path": "../secret.txt"}, "Invalid tool arguments."),
    ],
)
def test_controlled_execution_rejects_unsafe_requests(
    tmp_path, monkeypatch, api_key, tool, arguments, expected_error
):
    """Rejected requests must not reach audit logging or file reading."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")

    class ForbiddenAuditLogger:
        def log(self, **kwargs):
            raise AssertionError("Rejected request must not be audited as approved.")

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=ForbiddenAuditLogger(),
    )

    def forbidden_read(path):
        raise AssertionError("File reader must not be called.")

    monkeypatch.setattr(gateway, "_read_sandbox_file", forbidden_read)

    result = gateway.execute_controlled(
        api_key=api_key,
        tool=tool,
        arguments=arguments,
    )

    assert result["allowed"] is False
    assert result["executed"] is False
    assert result["error"] == expected_error

def test_controlled_execution_reads_and_audits_file(
    tmp_path, monkeypatch
):
    """Authenticated and authorized reads create two audit records."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")
    monkeypatch.setenv("BURHAN_AUDIT_HMAC_KEY", "test-hmac-key")
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "true")

    sandbox_file = tmp_path / "example.txt"
    sandbox_file.write_text("BURHAN CONTROLLED READ", encoding="utf-8")

    class RecordingAuditLogger:
        def __init__(self):
            self.events = []

        def log(self, **kwargs):
            self.events.append(kwargs)
            return kwargs

    audit_logger = RecordingAuditLogger()

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=audit_logger,
    )

    result = gateway.execute_controlled(
        api_key="test-research-key",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is True
    assert result["executed"] is True
    assert result["content"] == "BURHAN CONTROLLED READ"
    assert result["request_id"]

    assert len(audit_logger.events) == 2

    intent, outcome = audit_logger.events

    assert intent["agent"] == "research_agent"
    assert intent["action"] == "read_file"
    assert intent["execution_status"] == "not_attempted"

    assert outcome["agent"] == "research_agent"
    assert outcome["action"] == "read_file"
    assert outcome["execution_status"] == "executed"

    assert intent["request_id"] == outcome["request_id"]
    assert result["request_id"] == intent["request_id"]


def test_controlled_execution_blocks_on_audit_failure(
    tmp_path, monkeypatch
):
    """A failed pre-execution audit must block tool execution."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")
    monkeypatch.setenv("BURHAN_AUDIT_HMAC_KEY", "test-hmac-key")
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "true")

    class FailingAuditLogger:
        def log(self, **kwargs):
            raise RuntimeError("Audit database unavailable.")

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=FailingAuditLogger(),
    )

    def forbidden_read(path):
        raise AssertionError("File reader must not be called.")

    monkeypatch.setattr(gateway, "_read_sandbox_file", forbidden_read)

    result = gateway.execute_controlled(
        api_key="test-research-key",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is True
    assert result["executed"] is False
    assert result["error"] == "Required pre-execution audit failed."

def test_controlled_execution_records_failed_file_read(
    tmp_path, monkeypatch
):
    """A missing file produces a failed execution audit record."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")
    monkeypatch.setenv("BURHAN_AUDIT_HMAC_KEY", "test-hmac-key")
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "true")

    class RecordingAuditLogger:
        def __init__(self):
            self.events = []

        def log(self, **kwargs):
            self.events.append(kwargs)
            return kwargs

    audit_logger = RecordingAuditLogger()

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=audit_logger,
    )

    result = gateway.execute_controlled(
        api_key="test-research-key",
        tool="read_file",
        arguments={"path": "missing-file.txt"},
    )

    assert result["allowed"] is True
    assert result["executed"] is False
    assert result["error"] == "Sandbox file read failed."
    assert "content" not in result

    assert len(audit_logger.events) == 2

    intent, outcome = audit_logger.events

    assert intent["execution_status"] == "not_attempted"
    assert outcome["execution_status"] == "failed"
    assert intent["request_id"] == outcome["request_id"]
    assert result["request_id"] == intent["request_id"]

def test_controlled_execution_withholds_content_when_outcome_audit_fails(
    tmp_path, monkeypatch
):
    """A completed read must not expose content if outcome auditing fails."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")
    monkeypatch.setenv("BURHAN_AUDIT_HMAC_KEY", "test-hmac-key")
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "true")

    sandbox_file = tmp_path / "example.txt"
    sandbox_file.write_text("CONFIDENTIAL TEST CONTENT", encoding="utf-8")

    class FailingOutcomeAuditLogger:
        def __init__(self):
            self.events = []

        def log(self, **kwargs):
            if kwargs["execution_status"] == "executed":
                raise RuntimeError("Outcome audit database unavailable.")

            self.events.append(kwargs)
            return kwargs

    audit_logger = FailingOutcomeAuditLogger()

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=audit_logger,
    )

    result = gateway.execute_controlled(
        api_key="test-research-key",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is True
    assert result["executed"] is True
    assert result["error"] == "File was read, but outcome audit failed."
    assert "content" not in result
    assert "CONFIDENTIAL TEST CONTENT" not in str(result)

    assert len(audit_logger.events) == 1
    assert audit_logger.events[0]["execution_status"] == "not_attempted"
    assert audit_logger.events[0]["request_id"] == result["request_id"]

def test_gateway_signing_ready_when_strict_signing_enabled(
    tmp_path, monkeypatch
):
    """Signing is ready when a key and strict mode are configured."""

    monkeypatch.setenv("BURHAN_AUDIT_HMAC_KEY", "test-hmac-key")
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "true")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.audit_signing_ready() is True


def test_gateway_signing_not_ready_without_key(tmp_path, monkeypatch):
    """Signing cannot be ready without an HMAC key."""

    monkeypatch.delenv("BURHAN_AUDIT_HMAC_KEY", raising=False)
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "true")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.audit_signing_ready() is False

def test_gateway_signing_not_ready_when_strict_mode_disabled(
    tmp_path, monkeypatch
):
    """A signing key alone is insufficient without strict mode."""

    monkeypatch.setenv("BURHAN_AUDIT_HMAC_KEY", "test-hmac-key")
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "false")

    gateway = SecureToolGateway(sandbox_directory=tmp_path)

    assert gateway.audit_signing_ready() is False

def test_controlled_execution_blocks_when_signing_key_missing(
    tmp_path, monkeypatch
):
    """A missing signing key must prevent real file access."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")
    monkeypatch.delenv("BURHAN_AUDIT_HMAC_KEY", raising=False)
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "true")

    class ForbiddenAuditLogger:
        def log(self, **kwargs):
            raise AssertionError("Audit logging must not be reached.")

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=ForbiddenAuditLogger(),
    )

    def forbidden_read(path):
        raise AssertionError("File reader must not be called.")

    monkeypatch.setattr(gateway, "_read_sandbox_file", forbidden_read)

    result = gateway.execute_controlled(
        api_key="test-research-key",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is True
    assert result["executed"] is False
    assert result["error"] == "Required audit signing is not configured."


def test_controlled_execution_blocks_when_strict_signing_disabled(
    tmp_path, monkeypatch
):
    """Disabling strict signing must prevent real file access."""

    monkeypatch.setenv("BURHAN_RESEARCH_AGENT_KEY", "test-research-key")
    monkeypatch.setenv("BURHAN_ADMIN_AGENT_KEY", "test-admin-key")
    monkeypatch.setenv("BURHAN_AUDIT_HMAC_KEY", "test-hmac-key")
    monkeypatch.setenv("BURHAN_REQUIRE_AUDIT_SIGNING", "false")

    class ForbiddenAuditLogger:
        def log(self, **kwargs):
            raise AssertionError("Audit logging must not be reached.")

    gateway = SecureToolGateway(
        sandbox_directory=tmp_path,
        audit_logger=ForbiddenAuditLogger(),
    )

    def forbidden_read(path):
        raise AssertionError("File reader must not be called.")

    monkeypatch.setattr(gateway, "_read_sandbox_file", forbidden_read)

    result = gateway.execute_controlled(
        api_key="test-research-key",
        tool="read_file",
        arguments={"path": "example.txt"},
    )

    assert result["allowed"] is True
    assert result["executed"] is False
    assert result["error"] == "Required audit signing is not configured."

    def test_gateway_blocks_symlinked_directory_escape(tmp_path):
        """A symlinked directory must not allow access outside the sandbox."""

        sandbox = tmp_path / "sandbox"
        sandbox.mkdir()

        outside = tmp_path / "outside"
        outside.mkdir()

        secret = outside / "secret.txt"
        secret.write_text("PRIVATE DATA", encoding="utf-8")

        (sandbox / "linked").symlink_to(outside, target_is_directory=True)

        gateway = SecureToolGateway(sandbox_directory=sandbox)

        with pytest.raises(OSError):
            gateway._read_sandbox_file("linked/secret.txt")