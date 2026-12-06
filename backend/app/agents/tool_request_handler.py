
class ToolRequestHandler:
    """
    Process structured tool requests through BURHAN.

    The handler does not execute tools directly.
    All requests are delegated to the agent adapter.
    """

    def __init__(self, adapter):
        self.adapter = adapter

    def handle(
        self,
        api_key: str | None,
        request: dict,
    ) -> dict:
        """
        Forward a structured tool request to BURHAN.
        """

        if not isinstance(request, dict):
            return {
                "allowed": False,
                "executed": False,
                "error": "Invalid tool request.",
            }

        if set(request.keys()) != {"tool", "arguments"}:
            return {
                "allowed": False,
                "executed": False,
                "error": "Invalid tool request.",
            }

        tool = request["tool"]
        arguments = request["arguments"]

        if not isinstance(tool, str) or not tool:
            return {
                "allowed": False,
                "executed": False,
                "error": "Invalid tool request.",
            }

        if not isinstance(arguments, dict):
            return {
                "allowed": False,
                "executed": False,
                "error": "Invalid tool request.",
            }

        return self.adapter.request_tool(
            api_key=api_key,
            tool=tool,
            arguments=arguments,
        )
