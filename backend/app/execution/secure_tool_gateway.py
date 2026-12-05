
import os
import stat
import uuid
from pathlib import Path
from backend.app.policies.policy_engine import PolicyEngine
from backend.app.security.agent_auth import authenticate_agent
from backend.app.evaluation.audit_logger import AuditLogger


class SecureToolGateway:
    """
    Security boundary for controlled agent tool execution.

    Real tool execution remains disabled until authentication,
    authorization, argument validation, and auditing are integrated.
    """

    MAX_FILE_BYTES = 64 * 1024

    def __init__(
        self,
        sandbox_directory: Path,
        policy_engine=None,
        audit_logger=None,
    ):
        self.sandbox_directory = Path(sandbox_directory)

        self.policy_engine = (
            policy_engine if policy_engine is not None else PolicyEngine()
        )

        self.audit_logger = (
            audit_logger if audit_logger is not None else AuditLogger()
        )

    def validate_relative_path(self, path: str) -> bool:
        """
        Perform preliminary validation of a requested file path.
        """
        if not isinstance(path, str) or not path:
            return False

        if "\x00" in path:
            return False

        requested_path = Path(path)

        if requested_path.is_absolute():
            return False

        if ".." in requested_path.parts:
            return False

        if requested_path == Path("."):
            return False

        return True

    def _read_sandbox_file(self, path: str) -> str:
        """
        Read a small UTF-8 regular file inside the sandbox.

        Uses descriptor-relative file access on Linux to reject
        symbolic links in the requested path and reduce
        file-replacement race risks.

        This is an internal helper, not an authenticated tool API.
        """
        if not self.validate_relative_path(path):
            raise ValueError("Invalid sandbox file path.")

        parts = Path(path).parts
        opened_fds = []

        try:
            directory_fd = os.open(
                self.sandbox_directory,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
            )
            opened_fds.append(directory_fd)

            # Open each intermediate directory without following links.
            for part in parts[:-1]:
                directory_fd = os.open(
                    part,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                    dir_fd=directory_fd,
                )
                opened_fds.append(directory_fd)

            # Open the final file without following symbolic links.
            file_fd = os.open(
                parts[-1],
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                dir_fd=directory_fd,
            )
            opened_fds.append(file_fd)

            file_info = os.fstat(file_fd)

            if not stat.S_ISREG(file_info.st_mode):
                raise ValueError("Only regular files may be read.")

            if file_info.st_size > self.MAX_FILE_BYTES:
                raise ValueError("Sandbox file exceeds the size limit.")

            # Read at most one byte beyond the limit to detect overflow.
            with os.fdopen(os.dup(file_fd), "rb") as stream:
                content = stream.read(self.MAX_FILE_BYTES + 1)

            if len(content) > self.MAX_FILE_BYTES:
                raise ValueError("Sandbox file exceeds the size limit.")

            return content.decode("utf-8")

        finally:
            for fd in reversed(opened_fds):
                os.close(fd)

    def authenticate_request(self, api_key: str | None) -> str | None:
        """
        Resolve a verified agent identity from an API key.

        Never trust an agent name supplied by an external caller.
        """
        return authenticate_agent(api_key)  

    def record_execution_intent(
        self,
        agent: str,
        tool: str,
        reason: str,
        request_id: str,
    ):
        """
        Record an authorized tool request before execution.

        Audit failures must propagate to the caller so that
        execution can be blocked.
        """
        return self.audit_logger.log(
            agent=agent,
            action=tool,
            allowed=True,
            reason=reason,
            execution_status="not_attempted",
            request_id=request_id,
        )

    def record_execution_outcome(
        self,
        agent: str,
        tool: str,
        reason: str,
        request_id: str,
        succeeded: bool,
    ):
        """
        Record the outcome of an attempted tool execution.

        The allowed field represents policy authorization,
        while execution_status represents the actual outcome.
        """
        return self.audit_logger.log(
            agent=agent,
            action=tool,
            allowed=True,
            reason=reason,
            execution_status=(
                "executed" if succeeded else "failed"
            ),
            request_id=request_id,
        )

    def audit_signing_ready(self) -> bool:
        """
        Require strict audit signing for controlled execution.

        This checks configuration only. Successful audit writes
        must still be verified by the execution flow.
        """
        return (
            bool(os.getenv("BURHAN_AUDIT_HMAC_KEY"))
            and os.getenv("BURHAN_REQUIRE_AUDIT_SIGNING") == "true"
        )

    def execute_controlled(
        self,
        api_key: str | None,
        tool: str,
        arguments: dict,
    ) -> dict:
        """
        Prepare a controlled tool request.

        Authentication, argument validation, authorization,
        and pre-execution auditing are required.

        Real file execution remains disabled.
        """
        agent = self.authenticate_request(api_key)

        if agent is None:
            return {
                "allowed": False,
                "executed": False,
                "tool": tool,
                "error": "Authentication failed.",
            }

        if tool != "read_file":
            return {
                "allowed": False,
                "executed": False,
                "tool": tool,
                "error": "Unsupported tool.",
            }

        if not self.validate_tool_arguments(tool, arguments):
            return {
                "allowed": False,
                "executed": False,
                "tool": tool,
                "error": "Invalid tool arguments.",
            }

        decision = self.policy_engine.evaluate(
            agent=agent,
            action="read",
        )

        if not decision.allowed:
            return {
                "allowed": False,
                "executed": False,
                "tool": tool,
                "reason": decision.reason,
                "error": "Tool execution denied by policy.",
            }

        if not self.audit_signing_ready():
            return {
                "allowed": True,
                "executed": False,
                "tool": tool,
                "reason": decision.reason,
                "error": "Required audit signing is not configured.",
            }

        request_id = str(uuid.uuid4())

        try:
            self.record_execution_intent(
                agent=agent,
                tool=tool,
                reason=decision.reason,
                request_id=request_id,
            )
        except Exception:
            return {
                "allowed": True,
                "executed": False,
                "tool": tool,
                "request_id": request_id,
                "error": "Required pre-execution audit failed.",
            }

     
        # Execute only after the required intent audit succeeds.
        try:
            content = self._read_sandbox_file(arguments["path"])
        except (OSError, ValueError, UnicodeError):
            try:
                self.record_execution_outcome(
                    agent=agent,
                    tool=tool,
                    reason=decision.reason,
                    request_id=request_id,
                    succeeded=False,
                )
            except Exception:
                return {
                    "allowed": True,
                    "executed": False,
                    "tool": tool,
                    "request_id": request_id,
                    "error": "File read failed; outcome audit also failed.",
                }

            return {
                "allowed": True,
                "executed": False,
                "tool": tool,
                "request_id": request_id,
                "error": "Sandbox file read failed.",
            }

        # The file was read successfully. Record that outcome
        # before releasing its contents to the caller.
        try:
            self.record_execution_outcome(
                agent=agent,
                tool=tool,
                reason=decision.reason,
                request_id=request_id,
                succeeded=True,
            )
        except Exception:
            return {
                "allowed": True,
                "executed": True,
                "tool": tool,
                "request_id": request_id,
                "error": "File was read, but outcome audit failed.",
            }

        return {
            "allowed": True,
            "executed": True,
            "tool": tool,
            "request_id": request_id,
            "reason": decision.reason,
            "content": content,
        }

    def execute_authenticated(
        self,
        api_key: str | None,
        tool: str,
        arguments: dict,
    ) -> dict:
        """
        Authenticate a tool request before checking permissions.

        Real execution remains disabled.
        """
        agent = self.authenticate_request(api_key)

        if agent is None:
            return {
                "allowed": False,
                "executed": False,
                "tool": tool,
                "error": "Authentication failed.",
            }

        return self.execute(
            agent=agent,
            tool=tool,
            arguments=arguments,
        )

    def validate_tool_arguments(self, tool: str, arguments: dict) -> bool:
        """
        Validate the structure and path of a read_file request.

        This checks request arguments only. Filesystem safety
        is handled separately by the sandbox-reading helper.
        """
        if tool != "read_file":
            return False

        if not isinstance(arguments, dict):
            return False

        if set(arguments.keys()) != {"path"}:
            return False

        return self.validate_relative_path(arguments["path"])

    def execute(self, agent: str, tool: str, arguments: dict) -> dict:
        """
        Check tool authorization without performing real execution.

        Real execution remains disabled until authentication,
        argument validation, and audit integration are complete.
        """

        if tool != "read_file":
            return {
                "allowed": False,
                "executed": False,
                "tool": tool,
                "error": "Unsupported tool.",
            }

        if not self.validate_tool_arguments(tool, arguments):
            return {
                "allowed": False,
                "executed": False,
                "tool": tool,
                "error": "Invalid tool arguments.",
            }

        decision = self.policy_engine.evaluate(
            agent=agent,
            action="read",
        )

        if not decision.allowed:
            return {
                "allowed": False,
                "executed": False,
                "tool": tool,
                "reason": decision.reason,
                "error": "Tool execution denied by policy.",
            }

        return {
            "allowed": True,
            "executed": False,
            "tool": tool,
            "reason": decision.reason,
            "error": "Real tool execution is not implemented yet.",
        }