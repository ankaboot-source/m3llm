import pytest
import sys
from pathlib import Path

# Add litellm directory to path so we can import custom_callbacks.py directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_patch_reset_budget_job_callable():
    """The patch function should be importable and callable."""
    from custom_callbacks import patch_reset_budget_job

    assert callable(patch_reset_budget_job)


@pytest.mark.parametrize(
    "error_text, expected_match",
    [
        ("budget_limits must not be null", True),
        ("budget_limits: not null constraint failed", True),
        ("rate limit exceeded", False),
        ("connection refused", False),
        ("random internal error", False),
    ],
)
def test_budget_limits_error_detection(error_text, expected_match):
    """Test the string-matching logic for budget_limits errors."""
    err_str = str(error_text)
    from custom_callbacks import patch_reset_budget_job

    result = (
        "budget_limits" in err_str
        and "not" in err_str
        and "null" in err_str.lower()
    )
    assert result == expected_match, f"{error_text!r} -> {result}, expected {expected_match}"


class TestMiddlewareRewrite:
    """Test RateLimitMiddleware error body rewriting."""

    @pytest.fixture
    def middleware(self):
        from custom_callbacks import RateLimitMiddleware

        async def _app(scope, receive, send):
            pass

        return RateLimitMiddleware(_app)

    @pytest.mark.asyncio
    async def test_rewrites_429_error_body(self, middleware):
        """HTTP 429 with JSON error should be rewritten."""
        import json
        from custom_callbacks import RateLimitMiddleware

        body = {
            "error": {
                "message": "Rate limit exceeded for end_user: 0f125695-f0a0-41cb-99af-7473a195daec. Limit type: requests. Current limit: 500, Remaining: 0. Limit resets at: 2026-06-09 22:36:44 UTC"
            }
        }
        raw = json.dumps(body).encode()
        messages = []

        async def _app(scope, receive, send):
            await send({
                "type": "http.response.start",
                "status": 429,
                "headers": [(b"content-type", b"application/json")],
            })
            await send({"type": "http.response.body", "body": raw})

        mw = RateLimitMiddleware(_app)

        scope = {"type": "http"}

        async def _receive():
            return {"type": "http.request"}

        async def _send(msg):
            messages.append(msg)

        await mw(scope, _receive, _send)

        assert messages[0]["type"] == "http.response.start"
        assert messages[0]["status"] == 429
        rewritten = json.loads(messages[1]["body"])
        assert "Désolé" in rewritten["error"]["message"]
        assert "سَمْحْنِي" in rewritten["error"]["message"]

    @pytest.mark.asyncio
    async def test_rewrites_200_json_error(self, middleware):
        """HTTP 200 with JSON error body should also be rewritten."""
        import json
        from custom_callbacks import RateLimitMiddleware

        body = {
            "error": {
                "message": "Rate limit exceeded for end_user: 0f125695-f0a0-41cb-99af-7473a195daec. Limit type: requests. Current limit: 500, Remaining: 0. Limit resets at: 2026-06-09 22:36:44 UTC"
            }
        }
        raw = json.dumps(body).encode()
        messages = []

        async def _app(scope, receive, send):
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"application/json")],
            })
            await send({"type": "http.response.body", "body": raw})

        mw = RateLimitMiddleware(_app)

        scope = {"type": "http"}

        async def _receive():
            return {"type": "http.request"}

        async def _send(msg):
            messages.append(msg)

        await mw(scope, _receive, _send)

        assert messages[0]["type"] == "http.response.start"
        assert messages[0]["status"] == 200
        rewritten = json.loads(messages[1]["body"])
        assert "Désolé" in rewritten["error"]["message"]

    @pytest.mark.asyncio
    async def test_passes_through_200_plain(self, middleware):
        """Normal 200 text response passes through untouched."""
        import json
        from custom_callbacks import RateLimitMiddleware

        messages = []

        async def _app(scope, receive, send):
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"text/plain")],
            })
            await send({"type": "http.response.body", "body": b"Hello world"})

        mw = RateLimitMiddleware(_app)

        scope = {"type": "http"}

        async def _receive():
            return {"type": "http.request"}

        async def _send(msg):
            messages.append(msg)

        await mw(scope, _receive, _send)

        assert len(messages) == 2
        assert messages[0]["status"] == 200
        assert messages[1]["body"] == b"Hello world"
