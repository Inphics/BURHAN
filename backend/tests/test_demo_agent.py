
from pathlib import Path

from backend.app.agents.demo_agent import build_agent_runner
from backend.app.agents.agent_runner import AgentRunner
from backend.app.agents.openai_model_client import OpenAIModelClient
from backend.app.execution.secure_tool_gateway import SecureToolGateway


def test_demo_agent_uses_correct_sandbox():
    """The demo must use BURHAN's designated sandbox directory."""

    runner = build_agent_runner()

    assert isinstance(runner, AgentRunner)
    assert isinstance(runner.model_client, OpenAIModelClient)

    # Follow the assembled components to find the gateway.
    dispatcher = runner.dispatcher
    response_handler = dispatcher.model_response_handler
    tool_handler = response_handler.tool_request_handler
    adapter = tool_handler.adapter
    gateway = adapter.gateway

    assert isinstance(gateway, SecureToolGateway)

    expected_sandbox = (
        Path(__file__).resolve().parents[1] / "sandbox"
    )

    assert gateway.sandbox_directory == expected_sandbox
    assert gateway.audit_signing_ready() is not None
