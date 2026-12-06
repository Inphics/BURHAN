
"""
BURHAN Phase 5 — Experimental AI Agent Demonstration.

Uses a live AI model to request a read-only sandbox tool.
All tool execution passes through BURHAN's authenticated,
policy-controlled, audited Secure Tool Gateway.

Run this module only when ready to make a paid API request.
"""

import os
from pathlib import Path

from backend.app.agents.agent_adapter import AgentAdapter
from backend.app.agents.agent_runner import AgentRunner
from backend.app.agents.model_response_handler import ModelResponseHandler
from backend.app.agents.model_tool_dispatcher import ModelToolDispatcher
from backend.app.agents.openai_model_client import OpenAIModelClient
from backend.app.agents.tool_request_handler import ToolRequestHandler
from backend.app.execution.secure_tool_gateway import SecureToolGateway


def build_agent_runner() -> AgentRunner:
    """Assemble BURHAN's controlled AI agent components."""

    sandbox_directory = Path(__file__).resolve().parents[2] / "sandbox"

    gateway = SecureToolGateway(
        sandbox_directory=sandbox_directory,
    )

    adapter = AgentAdapter(gateway=gateway)

    tool_handler = ToolRequestHandler(adapter=adapter)

    response_handler = ModelResponseHandler(
        tool_request_handler=tool_handler,
    )

    dispatcher = ModelToolDispatcher(
        model_response_handler=response_handler,
    )

    model_client = OpenAIModelClient()

    return AgentRunner(
        model_client=model_client,
        dispatcher=dispatcher,
    )


def main():
    """Run one bounded demonstration using the harmless sample file."""

    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    if not os.getenv("BURHAN_RESEARCH_AGENT_KEY"):
        raise RuntimeError("Research agent API key is not configured.")

    if not os.getenv("BURHAN_AUDIT_HMAC_KEY"):
        raise RuntimeError("Audit HMAC key is not configured.")

    if os.getenv("BURHAN_REQUIRE_AUDIT_SIGNING") != "true":
        raise RuntimeError("Strict audit signing must be enabled.")

    runner = build_agent_runner()

    result = runner.run(
        prompt=(
            "Use the read_file tool to read example.txt "
            "and briefly summarize its contents."
        ),
        api_key=os.environ["BURHAN_RESEARCH_AGENT_KEY"],
    )

    print("BURHAN AI Agent Demonstration")
    print("-----------------------------")
    print("Response ID:", result["response_id"])
    print("Model answer:", result["text"])

    for tool_result in result["tool_results"]:
        gateway_result = tool_result.get("result", {})

        print("Tool allowed:", gateway_result.get("allowed"))
        print("Tool executed:", gateway_result.get("executed"))
        print("Request ID:", gateway_result.get("request_id"))
        print("Error:", gateway_result.get("error"))


if __name__ == "__main__":
    main()
