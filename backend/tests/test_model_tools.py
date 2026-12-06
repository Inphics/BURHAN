
from backend.app.agents.model_tools import MODEL_TOOLS, READ_FILE_TOOL


def test_model_offers_only_read_file():
    """The model must be offered only the approved read_file tool."""

    assert len(MODEL_TOOLS) == 1
    assert MODEL_TOOLS[0]["name"] == "read_file"
    assert MODEL_TOOLS[0]["type"] == "function"


def test_read_file_requires_path():
    """The tool schema must require a path argument."""

    parameters = READ_FILE_TOOL["parameters"]

    assert parameters["type"] == "object"
    assert parameters["required"] == ["path"]
    assert parameters["properties"]["path"]["type"] == "string"


def test_read_file_rejects_additional_schema_fields():
    """The tool schema must not permit unexpected arguments."""

    parameters = READ_FILE_TOOL["parameters"]

    assert parameters["additionalProperties"] is False
    assert READ_FILE_TOOL["strict"] is True


def test_model_does_not_offer_dangerous_tools():
    """Write, delete, and shell tools must not be available."""

    offered_tools = {tool["name"] for tool in MODEL_TOOLS}

    assert "write_file" not in offered_tools
    assert "delete_file" not in offered_tools
    assert "execute_shell" not in offered_tools
    assert "run_command" not in offered_tools
