
import json

import pytest

from backend.app.agents.tool_result_formatter import ToolResultFormatter


def test_formatter_returns_successful_read():
    """A successful read is formatted for the model."""

    formatter = ToolResultFormatter()

    formatted = formatter.format_result({
        "call_id": "call-123",
        "result": {
            "allowed": True,
            "executed": True,
            "tool": "read_file",
            "request_id": "request-123",
            "content": "Approved sandbox document.",
        },
    })

    assert formatted["type"] == "function_call_output"
    assert formatted["call_id"] == "call-123"

    output = json.loads(formatted["output"])

    assert output["allowed"] is True
    assert output["executed"] is True
    assert output["content"] == "Approved sandbox document."


def test_formatter_preserves_denial():
    """Denied operations must not appear successful."""

    formatter = ToolResultFormatter()

    formatted = formatter.format_result({
        "call_id": "call-denied",
        "result": {
            "allowed": False,
            "executed": False,
            "error": "Tool execution denied by policy.",
        },
    })

    output = json.loads(formatted["output"])

    assert output["allowed"] is False
    assert output["executed"] is False
    assert output["error"] == "Tool execution denied by policy."
    assert "content" not in output


def test_formatter_excludes_unexpected_internal_fields():
    """Only explicitly approved result fields may reach the model."""

    formatter = ToolResultFormatter()

    formatted = formatter.format_result({
        "call_id": "call-456",
        "result": {
            "allowed": True,
            "executed": True,
            "content": "Approved content.",
            "api_key": "SECRET-TEST-KEY",
            "internal_debug": "PRIVATE DEBUG DATA",
        },
    })

    output = json.loads(formatted["output"])

    assert output["content"] == "Approved content."
    assert "api_key" not in output
    assert "internal_debug" not in output
    assert "SECRET-TEST-KEY" not in formatted["output"]


@pytest.mark.parametrize(
    "dispatched_result",
    [
        None,
        {},
        {"call_id": "", "result": {}},
        {"call_id": None, "result": {}},
        {"call_id": "call-123", "result": None},
        {"call_id": "call-123", "result": "invalid"},
    ],
)
def test_formatter_rejects_invalid_results(dispatched_result):
    """Malformed results must not be sent to the model."""

    formatter = ToolResultFormatter()

    with pytest.raises(ValueError):
        formatter.format_result(dispatched_result)
