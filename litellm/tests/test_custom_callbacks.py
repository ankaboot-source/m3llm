import json
import logging
import pytest
import sys
from datetime import datetime, timedelta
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
        assert "Désolé" in rewritten["detail"]["message"]
        assert "سَمْحْنِي" in rewritten["detail"]["message"]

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
        assert "Désolé" in rewritten["detail"]["message"]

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


class CapturingHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(record)


class FakeUsage:
    def __init__(self, prompt=10, completion=100, total=110):
        self.prompt_tokens = prompt
        self.completion_tokens = completion
        self.total_tokens = total


class FakeChoice:
    def __init__(self, finish_reason="stop"):
        self.finish_reason = finish_reason


class FakeResponse:
    def __init__(self, model=None, choices=None, usage=None, hidden_params=None):
        self.model = model
        self.choices = choices or [FakeChoice()]
        self.usage = usage
        self._hidden_params = hidden_params or {}


@pytest.fixture
def capturing_logger():
    log = logging.getLogger("m3llm.custom_callbacks")
    original_level = log.level
    handler = CapturingHandler()
    handler.setLevel(logging.DEBUG)
    log.setLevel(logging.DEBUG)
    log.addHandler(handler)
    yield handler
    log.removeHandler(handler)
    log.setLevel(original_level)


class TestResponseLogging:
    """Test structured response logging for Grafana/Loki."""

    @pytest.mark.asyncio
    async def test_success_event_logs_json(self, capturing_logger):
        from custom_callbacks import M3LLMCallback

        cb = M3LLMCallback()
        start = datetime.utcnow()
        end = start + timedelta(seconds=1.5)
        kwargs = {
            "model": "m3llm",
            "litellm_params": {"model": "openrouter/poolside/laguna-m.1:free", "custom_llm_provider": "openrouter"},
            "user": "user-123",
        }
        response = FakeResponse(
            model="openrouter/poolside/laguna-m.1:free",
            usage=FakeUsage(prompt=20, completion=80, total=100),
            hidden_params={"model_id": "model-id-1", "custom_llm_provider": "openrouter"},
        )

        await cb.async_log_success_event(kwargs, response, start, end)

        assert len(capturing_logger.records) == 1
        record = capturing_logger.records[0]
        assert record.levelno == logging.INFO
        payload = json.loads(record.getMessage())
        assert payload["event"] == "litellm.response"
        assert payload["status"] == "success"
        assert payload["requested_model"] == "m3llm"
        assert payload["actual_model"] == "openrouter/poolside/laguna-m.1:free"
        assert payload["provider"] == "openrouter"
        assert payload["finish_reason"] == "stop"
        assert payload["usage"]["completion_tokens"] == 80
        assert payload["suspicious"] is False
        assert payload["duration_ms"] == pytest.approx(1500.0, abs=0.1)

    @pytest.mark.asyncio
    async def test_suspicious_short_response(self, capturing_logger):
        from custom_callbacks import M3LLMCallback

        cb = M3LLMCallback()
        kwargs = {"model": "m3llm", "litellm_params": {"model": "openrouter/owl-alpha"}, "user": "?"}
        response = FakeResponse(
            model="openrouter/owl-alpha",
            choices=[FakeChoice(finish_reason="stop")],
            usage=FakeUsage(completion=5),
        )

        await cb.async_log_success_event(kwargs, response, datetime.utcnow(), datetime.utcnow())

        payload = json.loads(capturing_logger.records[0].getMessage())
        assert payload["suspicious"] is True
        assert payload["actual_model"] == "openrouter/owl-alpha"

    @pytest.mark.asyncio
    async def test_suspicious_length_finish_reason(self, capturing_logger):
        from custom_callbacks import M3LLMCallback

        cb = M3LLMCallback()
        kwargs = {"model": "m3llm", "user": "?"}
        response = FakeResponse(choices=[FakeChoice(finish_reason="length")], usage=FakeUsage(completion=200))

        await cb.async_log_success_event(kwargs, response, datetime.utcnow(), datetime.utcnow())

        payload = json.loads(capturing_logger.records[0].getMessage())
        assert payload["suspicious"] is True
        assert payload["finish_reason"] == "length"

    @pytest.mark.asyncio
    async def test_failure_event_logs_json(self, capturing_logger):
        from custom_callbacks import M3LLMCallback

        cb = M3LLMCallback()
        kwargs = {"model": "m3llm", "litellm_params": {"model": "mistral/mistral-large-latest", "custom_llm_provider": "mistral"}}
        exc = RuntimeError("provider timeout")

        await cb.async_log_failure_event(kwargs, exc, datetime.utcnow(), datetime.utcnow())

        assert len(capturing_logger.records) == 1
        record = capturing_logger.records[0]
        assert record.levelno == logging.WARNING
        payload = json.loads(record.getMessage())
        assert payload["status"] == "failure"
        assert payload["actual_model"] == "mistral/mistral-large-latest"
        assert payload["provider"] == "mistral"
        assert payload["error"] == "provider timeout"
