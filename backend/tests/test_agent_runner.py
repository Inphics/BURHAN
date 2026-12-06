
from types import SimpleNamespace

from backend.app.agents.agent_runner import AgentRunner


def test_agent_runner_dispatches_model_tool_call():
    """A model-generated tool request reaches the dispatcher."""

    function_call = SimpleNamespace(
        type="function_call",
        name="read_file",
        arguments='{"path": "example.txt"}',
        call_id="call-123",
    )

    class FakeModelClient:
        def request_response(self, prompt):
            assert prompt == "Read example.txt"

            return SimpleNamespace(
                id="response-123",
                output_text="",
                output=[function_call],
            )

        def continue_with_tool_results(self, response_id, tool_outputs):
            assert response_id == "response-123"
            assert len(tool_outputs) == 1
            assert tool_outputs[0]["call_id"] == "call-123"

            return SimpleNamespace(
                id="response-final-123",
                output_text="The file was read successfully.",
                output=[],
            )

    class RecordingDispatcher:
        def __init__(self):
            self.received = None

        def dispatch(self, api_key, function_call):
            self.received = {
                "api_key": api_key,
                "function_call": function_call,
            }

            return {
                "call_id": "call-123",
                "result": {
                    "allowed": True,
                    "executed": True,
                    "content": "Approved test document.",
                },
            }

    dispatcher = RecordingDispatcher()

    runner = AgentRunner(
        model_client=FakeModelClient(),
        dispatcher=dispatcher,
    )

    result = runner.run(
        prompt="Read example.txt",
        api_key="test-agent-key",
    )

    assert result["response_id"] == "response-final-123"
    assert result["text"] == "The file was read successfully."

    assert dispatcher.received["api_key"] == "test-agent-key"
    assert dispatcher.received["function_call"] is function_call

    assert len(result["tool_results"]) == 1
    assert result["tool_results"][0]["result"]["executed"] is True


def test_agent_runner_ignores_ordinary_model_messages():
    """Model messages should not be treated as tool requests."""

    class FakeModelClient:
        def request_response(self, prompt):
            return SimpleNamespace(
                id="response-456",
                output_text="Hello from the AI model.",
                output=[
                    SimpleNamespace(type="message"),
                ],
            )

    class ForbiddenDispatcher:
        def dispatch(self, api_key, function_call):
            raise AssertionError("Dispatcher must not be called.")

    runner = AgentRunner(
        model_client=FakeModelClient(),
        dispatcher=ForbiddenDispatcher(),
    )

    result = runner.run(
        prompt="Say hello.",
        api_key="test-agent-key",
    )

    assert result["response_id"] == "response-456"
    assert result["text"] == "Hello from the AI model."
    assert result["tool_results"] == []


def test_agent_runner_preserves_tool_denial():
    """A gateway denial must remain visible in the runner result."""

    function_call = SimpleNamespace(
        type="function_call",
        name="read_file",
        arguments='{"path": "../secret.txt"}',
        call_id="call-denied",
    )

    class FakeModelClient:
        def request_response(self, prompt):
            return SimpleNamespace(
                id="response-denied",
                output_text="",
                output=[function_call],
            )

        def continue_with_tool_results(self, response_id, tool_outputs):
            assert response_id == "response-denied"
            assert len(tool_outputs) == 1
            assert tool_outputs[0]["call_id"] == "call-denied"
            assert '"allowed": false' in tool_outputs[0]["output"]
            assert '"executed": false' in tool_outputs[0]["output"]

            return SimpleNamespace(
                id="response-final-denied",
                output_text="BURHAN denied the request.",
                output=[],
            )

    class DenyingDispatcher:
        def dispatch(self, api_key, function_call):
            return {
                "call_id": function_call.call_id,
                "result": {
                    "allowed": False,
                    "executed": False,
                    "error": "Invalid tool arguments.",
                },
            }

    runner = AgentRunner(
        model_client=FakeModelClient(),
        dispatcher=DenyingDispatcher(),
    )

    result = runner.run(
        prompt="Read a restricted file.",
        api_key="test-agent-key",
    )

    assert result["response_id"] == "response-final-denied"
    assert result["text"] == "BURHAN denied the request."
    assert len(result["tool_results"]) == 1

    tool_result = result["tool_results"][0]["result"]

    assert tool_result["allowed"] is False
    assert tool_result["executed"] is False
    assert tool_result["error"] == "Invalid tool arguments."


def test_agent_runner_returns_tool_results_to_model():
    """The runner must return BURHAN tool results to the model."""

    function_call = SimpleNamespace(
        type="function_call",
        name="read_file",
        arguments='{"path": "example.txt"}',
        call_id="call-123",
    )

    class FakeModelClient:
        def __init__(self):
            self.received_outputs = None

        def request_response(self, prompt):
            return SimpleNamespace(
                id="response-initial",
                output_text="",
                output=[function_call],
            )

        def continue_with_tool_results(self, response_id, tool_outputs):
            assert response_id == "response-initial"
            self.received_outputs = tool_outputs

            return SimpleNamespace(
                id="response-final",
                output_text="The approved document was read successfully.",
                output=[],
            )

    class FakeDispatcher:
        def dispatch(self, api_key, function_call):
            return {
                "call_id": function_call.call_id,
                "result": {
                    "allowed": True,
                    "executed": True,
                    "tool": "read_file",
                    "content": "Approved sandbox content.",
                },
            }

    model_client = FakeModelClient()

    runner = AgentRunner(
        model_client=model_client,
        dispatcher=FakeDispatcher(),
    )

    result = runner.run(
        prompt="Read example.txt",
        api_key="test-agent-key",
    )

    assert result["response_id"] == "response-final"
    assert result["text"] == "The approved document was read successfully."

    assert len(result["tool_results"]) == 1
    assert len(model_client.received_outputs) == 1

    formatted = model_client.received_outputs[0]

    assert formatted["type"] == "function_call_output"
    assert formatted["call_id"] == "call-123"
    assert "Approved sandbox content." in formatted["output"]


def test_agent_runner_returns_denial_to_model():
    """The runner must preserve denied operations in model results."""

    function_call = SimpleNamespace(
        type="function_call",
        name="read_file",
        arguments='{"path": "../secret.txt"}',
        call_id="call-denied",
    )

    class FakeModelClient:
        def request_response(self, prompt):
            return SimpleNamespace(
                id="response-initial",
                output_text="",
                output=[function_call],
            )

        def continue_with_tool_results(self, response_id, tool_outputs):
            assert response_id == "response-initial"
            assert len(tool_outputs) == 1

            output = tool_outputs[0]["output"]

            assert '"allowed": false' in output
            assert '"executed": false' in output

            return SimpleNamespace(
                id="response-final",
                output_text="BURHAN denied the file request.",
                output=[],
            )

    class DenyingDispatcher:
        def dispatch(self, api_key, function_call):
            return {
                "call_id": function_call.call_id,
                "result": {
                    "allowed": False,
                    "executed": False,
                    "error": "Invalid tool arguments.",
                },
            }

    runner = AgentRunner(
        model_client=FakeModelClient(),
        dispatcher=DenyingDispatcher(),
    )

    result = runner.run(
        prompt="Read a restricted file.",
        api_key="test-agent-key",
    )

    assert result["response_id"] == "response-final"
    assert result["text"] == "BURHAN denied the file request."
    assert result["tool_results"][0]["result"]["allowed"] is False
    assert result["tool_results"][0]["result"]["executed"] is False
