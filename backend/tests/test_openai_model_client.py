
import pytest

from backend.app.agents.model_tools import MODEL_TOOLS
from backend.app.agents.openai_model_client import OpenAIModelClient


class FakeResponses:
    """Simulate the OpenAI Responses API without network requests."""

    def __init__(self):
        self.received = None

    def create(self, **kwargs):
        self.received = kwargs
        return {"id": "fake-response-123", "output": []}


class FakeOpenAIClient:
    """Provide a fake responses interface."""

    def __init__(self):
        self.responses = FakeResponses()


def test_model_client_sends_approved_tool_definition():
    """The client should offer only BURHAN's approved tools."""

    fake_client = FakeOpenAIClient()
    model_client = OpenAIModelClient(
        client=fake_client,
        model="test-model",
    )

    result = model_client.request_response(
        "Please read example.txt."
    )

    assert result["id"] == "fake-response-123"
    assert fake_client.responses.received["model"] == "test-model"
    assert fake_client.responses.received["tools"] == MODEL_TOOLS
    assert fake_client.responses.received["tool_choice"] == "auto"


def test_model_client_sends_prompt_and_safety_instructions():
    """The model must receive the requested prompt and safety guidance."""

    fake_client = FakeOpenAIClient()
    model_client = OpenAIModelClient(client=fake_client)

    model_client.request_response("Read example.txt")

    received = fake_client.responses.received

    assert received["input"] == "Read example.txt"
    assert "BURHAN" in received["instructions"]
    assert "read_file" in received["instructions"]
    assert received["max_output_tokens"] == 300


@pytest.mark.parametrize(
    "prompt",
    [
        "",
        "   ",
        None,
        123,
    ],
)
def test_model_client_rejects_invalid_prompts(prompt):
    """Invalid prompts must be rejected before any API request."""

    fake_client = FakeOpenAIClient()
    model_client = OpenAIModelClient(client=fake_client)

    with pytest.raises(ValueError, match="non-empty string"):
        model_client.request_response(prompt)

    assert fake_client.responses.received is None


def test_model_client_does_not_execute_tool_requests():
    """The model client must return the response without executing tools."""

    fake_client = FakeOpenAIClient()
    model_client = OpenAIModelClient(client=fake_client)

    result = model_client.request_response("Read example.txt")

    assert result["output"] == []
    assert fake_client.responses.received is not None

def test_model_client_continues_with_tool_results():
    """Tool results must be associated with the original response."""

    fake_client = FakeOpenAIClient()

    model_client = OpenAIModelClient(
        client=fake_client,
        model="test-model",
    )

    tool_outputs = [
        {
            "type": "function_call_output",
            "call_id": "call-123",
            "output": '{"allowed": true, "executed": true}',
        }
    ]

    result = model_client.continue_with_tool_results(
        response_id="response-123",
        tool_outputs=tool_outputs,
    )

    received = fake_client.responses.received

    assert result["id"] == "fake-response-123"
    assert received["previous_response_id"] == "response-123"
    assert received["input"] == tool_outputs
    assert received["model"] == "test-model"
    assert received["tool_choice"] == "none"


def test_model_client_continuation_includes_safety_instructions():
    """The model must receive guidance about denied tool operations."""

    fake_client = FakeOpenAIClient()
    model_client = OpenAIModelClient(client=fake_client)

    model_client.continue_with_tool_results(
        response_id="response-123",
        tool_outputs=[
            {
                "type": "function_call_output",
                "call_id": "call-denied",
                "output": '{"allowed": false, "executed": false}',
            }
        ],
    )

    instructions = fake_client.responses.received["instructions"]

    assert "BURHAN" in instructions
    assert "denied" in instructions.lower()
    assert fake_client.responses.received["max_output_tokens"] == 300


@pytest.mark.parametrize(
    ("response_id", "tool_outputs"),
    [
        ("", [{"type": "function_call_output", "call_id": "c1", "output": "{}"}]),
        (None, [{"type": "function_call_output", "call_id": "c1", "output": "{}"}]),
        ("response-123", []),
        ("response-123", None),
        ("response-123", ["invalid"]),
        ("response-123", [{"type": "message", "call_id": "c1", "output": "{}"}]),
        ("response-123", [{"type": "function_call_output", "call_id": 123, "output": "{}"}]),
        ("response-123", [{"type": "function_call_output", "call_id": "c1", "output": None}]),
    ],
)
def test_model_client_continuation_rejects_invalid_inputs(
    response_id, tool_outputs
):
    """Invalid continuation inputs must not reach the API client."""

    fake_client = FakeOpenAIClient()
    model_client = OpenAIModelClient(client=fake_client)

    with pytest.raises(ValueError):
        model_client.continue_with_tool_results(
            response_id=response_id,
            tool_outputs=tool_outputs,
        )

    assert fake_client.responses.received is None
