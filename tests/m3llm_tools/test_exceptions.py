"""Contract tests for m3llm_tools.exceptions."""

from m3llm_tools.exceptions import (
    AuthError,
    ExitCode,
    NotFoundError,
    RateLimitedError,
    ToolError,
    UpstreamError,
    UsageError,
)


def test_exit_code_values():
    assert ExitCode.OK == 0
    assert ExitCode.USAGE == 2
    assert ExitCode.NOT_FOUND == 3
    assert ExitCode.AUTH == 4
    assert ExitCode.UPSTREAM == 5
    assert ExitCode.RATE_LIMITED == 7


def test_exit_code_is_intenum():
    assert isinstance(ExitCode.OK, int)
    assert int(ExitCode.USAGE) == 2


def test_tool_error_defaults_to_upstream():
    err = ToolError("boom")
    assert err.exit_code is ExitCode.UPSTREAM
    assert str(err) == "boom"


def test_subclass_exit_codes():
    assert UsageError("x").exit_code is ExitCode.USAGE
    assert NotFoundError("x").exit_code is ExitCode.NOT_FOUND
    assert AuthError("x").exit_code is ExitCode.AUTH
    assert UpstreamError("x").exit_code is ExitCode.UPSTREAM
    assert RateLimitedError("x").exit_code is ExitCode.RATE_LIMITED


def test_subclasses_are_tool_errors():
    for cls in (UsageError, NotFoundError, AuthError, UpstreamError, RateLimitedError):
        assert issubclass(cls, ToolError)


def test_to_dict_shape_full():
    err = UsageError("bad value", hint="use one of: a, b", offending="--unit")
    d = err.to_dict()
    assert d == {
        "error": "bad value",
        "hint": "use one of: a, b",
        "offending": "--unit",
        "exit_code": 2,
    }


def test_to_dict_shape_defaults():
    d = UpstreamError("no dep").to_dict()
    assert set(d) == {"error", "hint", "offending", "exit_code"}
    assert d["hint"] is None
    assert d["offending"] is None
    assert d["exit_code"] == 5
    assert isinstance(d["exit_code"], int)
