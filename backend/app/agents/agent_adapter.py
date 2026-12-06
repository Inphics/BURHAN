
class AgentAdapter:
    """
    Connect an AI agent's tool requests to BURHAN.

    The adapter does not execute tools directly.
    All requests must pass through the secure gateway.
    """

    def __init__(self, gateway):
        self.gateway = gateway

    def request_tool(
        self,
        api_key: str | None,
        tool: str,
        arguments: dict,
    ) -> dict:
        """
        Forward an agent's tool request to BURHAN.

        The gateway handles authentication, authorization,
        auditing, and controlled execution.
        """
        return self.gateway.execute_controlled(
            api_key=api_key,
            tool=tool,
            arguments=arguments,
        )