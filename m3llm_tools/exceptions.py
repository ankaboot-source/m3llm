"""Typed exceptions + exit-code taxonomy for m3llm_tools.

Exit codes (Contract, issue #244 AC-5): 0 success, 2 usage, 3 not found,
4 auth, 5 upstream API, 7 rate limited.
"""

from enum import IntEnum


class ExitCode(IntEnum):
    OK = 0
    USAGE = 2
    NOT_FOUND = 3
    AUTH = 4
    UPSTREAM = 5
    RATE_LIMITED = 7


class ToolError(Exception):
    """Base error carrying an exit code, an optional hint and the offending
    input (flag/param name) for actionable agent-facing messages."""

    exit_code: ExitCode = ExitCode.UPSTREAM

    def __init__(
        self,
        message: str,
        *,
        hint: str | None = None,
        offending: str | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.hint = hint
        self.offending = offending

    def to_dict(self) -> dict:
        return {
            "error": self.message,
            "hint": self.hint,
            "offending": self.offending,
            "exit_code": int(self.exit_code),
        }


class UsageError(ToolError):
    exit_code = ExitCode.USAGE


class NotFoundError(ToolError):
    exit_code = ExitCode.NOT_FOUND


class AuthError(ToolError):
    exit_code = ExitCode.AUTH


class UpstreamError(ToolError):
    exit_code = ExitCode.UPSTREAM


class RateLimitedError(ToolError):
    exit_code = ExitCode.RATE_LIMITED
