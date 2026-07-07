"""
Unit tests for Error Handler plugin
Tests individual functions and methods
"""

import pytest
from error_handler import Inlet, Filter
import error_handler.error_handler as eh


class TestInletRateLimitDetection:
    """Test rate limit detection in Inlet class"""

    def setup_method(self):
        self.inlet = Inlet()

    def test_is_rate_limit_user_id(self):
        """Should detect rate limit with user ID"""
        text = "Rate limit exceeded for end_user: 55110a23-f0d7-4a3f-9ea1-c2f25819a388. Limit type: tokens. Current limit: 10000, Remaining: 0. Limit resets at: 2026-04-27 21:16:00 UTC"
        assert self.inlet._is_rate_limit_error(text) is True

    def test_is_rate_limit_pattern(self):
        """Should detect rate_limit_exceeded"""
        text = "rate_limit_exceeded"
        assert self.inlet._is_rate_limit_error(text) is True

    def test_is_rate_limit_simple(self):
        """Should detect 'Rate limit'"""
        text = "Rate limit exceeded"
        assert self.inlet._is_rate_limit_error(text) is True

    def test_is_rate_limit_tokens(self):
        """Should detect 'tokens.*limit' pattern"""
        text = "You exceeded your tokens limit"
        assert self.inlet._is_rate_limit_error(text) is True

    def test_is_rate_limit_quota(self):
        """Should detect 'quota exceeded'"""
        text = "API quota exceeded"
        assert self.inlet._is_rate_limit_error(text) is True

    def test_is_not_rate_limit(self):
        """Should return False for generic errors"""
        text = "Connection refused to API"
        assert self.inlet._is_rate_limit_error(text) is False

    def test_is_not_rate_limit_auth(self):
        """Should return False for auth errors"""
        text = "Invalid API key"
        assert self.inlet._is_rate_limit_error(text) is False

    def test_is_not_rate_limit_404(self):
        """Should return False for not found errors"""
        text = "404 Not Found"
        assert self.inlet._is_rate_limit_error(text) is False


class TestInletMessages:
    """Test error message formatting in Inlet class"""

    def setup_method(self):
        self.inlet = Inlet()

    def test_rate_limit_message_content(self):
        """Rate limit message should contain both languages"""
        text = "Rate limit exceeded for end_user: 123"
        result = self.inlet._format_error_message(text)
        assert "Désolé" in result
        assert "سَمْحْنِي" in result
        assert "journée" in result
        assert "يَوْم" in result

    def test_generic_message_content(self):
        """Generic message should contain both languages"""
        text = "Connection refused"
        result = self.inlet._format_error_message(text)
        assert "Désolé" in result
        assert "سَمْحْنِي" in result

    def test_rate_limit_message_contains_privilege(self):
        """Rate limit message should mention Privilège offer"""
        text = "Rate limit exceeded"
        result = self.inlet._format_error_message(text)
        assert "Privilège" in result or "امتياز" in result

    def test_custom_rate_limit_message(self):
        """Should use custom rate limit message"""
        inlet = Inlet()
        inlet.valves.rate_limit_message = "Custom rate limit message"
        text = "Rate limit exceeded"
        result = inlet._format_error_message(text)
        assert result == "Custom rate limit message"

    def test_custom_generic_message(self):
        """Should use custom generic message"""
        inlet = Inlet()
        inlet.valves.generic_error_message = "Custom generic message"
        text = "Some error"
        result = inlet._format_error_message(text)
        assert result == "Custom generic message"


class TestInletDetection:
    """Test rate limit detection in Inlet class"""

    def setup_method(self):
        self.inlet = Inlet()

    def test_is_rate_limit_user_id(self):
        """Should detect rate limit with user ID"""
        text = "Rate limit exceeded for end_user: 55110a23-f0d7-4a3f-9ea1-c2f25819a388. Limit type: tokens. Current limit: 10000, Remaining: 0."
        assert self.inlet._is_rate_limit_error(text) is True

    def test_is_not_rate_limit_generic(self):
        """Should return False for generic errors"""
        text = "Internal server error"
        assert self.inlet._is_rate_limit_error(text) is False


class TestDefaultMessages:
    """Test default message constants"""

    def test_rate_limit_message_not_empty(self):
        """RATE_LIMIT_MESSAGE should not be empty"""
        assert eh.RATE_LIMIT_MESSAGE
        assert len(eh.RATE_LIMIT_MESSAGE) > 10

    def test_generic_error_message_not_empty(self):
        """GENERIC_ERROR_MESSAGE should not be empty"""
        assert eh.GENERIC_ERROR_MESSAGE
        assert len(eh.GENERIC_ERROR_MESSAGE) > 10


class TestCaseInsensitive:
    """Test case insensitive detection"""

    def setup_method(self):
        self.inlet = Inlet()

    def test_lowercase(self):
        """Should detect lowercase"""
        text = "rate limit exceeded"
        assert self.inlet._is_rate_limit_error(text) is True

    def test_uppercase(self):
        """Should detect uppercase"""
        text = "RATE LIMIT EXCEEDED"
        assert self.inlet._is_rate_limit_error(text) is True

    def test_mixed_case(self):
        """Should detect mixed case"""
        text = "Rate Limit Exceeded for end_user"
        assert self.inlet._is_rate_limit_error(text) is True


class TestFilterOutlet:
    """Test the new Filter class outlet with choices-based body"""

    def setup_method(self):
        self.filter = Filter()

    def _make_choice_body(self, content):
        return {
            "choices": [
                {"message": {"role": "assistant", "content": content}}
            ]
        }

    @pytest.mark.asyncio
    async def test_rate_limit_in_choices(self):
        body = self._make_choice_body(
            "Rate limit exceeded for end_user: 55110a23-f0d7-4a3f-9ea1-c2f25819a388."
        )
        result = await self.filter.outlet(body)
        assert "Désolé" in result["choices"][0]["message"]["content"]

    @pytest.mark.asyncio
    async def test_generic_error_in_choices(self):
        body = self._make_choice_body("Something went wrong with the API")
        result = await self.filter.outlet(body)
        assert "Désolé" in result["choices"][0]["message"]["content"]

    @pytest.mark.asyncio
    async def test_provider_unavailable_in_choices(self):
        body = self._make_choice_body("Service Unavailable (503)")
        result = await self.filter.outlet(body)
        assert "machine à café" in result["choices"][0]["message"]["content"]

    @pytest.mark.asyncio
    async def test_normal_response_preserved(self):
        body = self._make_choice_body("Voici la réponse à votre question.")
        result = await self.filter.outlet(body)
        assert result["choices"][0]["message"]["content"] == "Voici la réponse à votre question."

    @pytest.mark.asyncio
    async def test_arabic_rate_limit(self):
        body = self._make_choice_body("Rate limit exceeded for end_user: 123")
        result = await self.filter.outlet(body)
        assert "سَمْحْنِي" in result["choices"][0]["message"]["content"]

    @pytest.mark.asyncio
    async def test_inlet_returns_body(self):
        body = {"messages": [{"role": "user", "content": "Hello"}]}
        result = await self.filter.inlet(body)
        assert result == body

    @pytest.mark.asyncio
    async def test_stream_returns_event(self):
        event = {"choices": [{"delta": {"content": "Hello"}}]}
        result = await self.filter.stream(event)
        assert result == event

    @pytest.mark.asyncio
    async def test_no_choices_preserved(self):
        body = {"messages": [{"role": "assistant", "content": "Bonjour"}]}
        result = await self.filter.outlet(body)
        assert result == body

    @pytest.mark.asyncio
    async def test_custom_rate_limit_valve_filter(self):
        f = Filter()
        f.valves.rate_limit_message = "Custom rate filter"
        body = self._make_choice_body("Rate limit exceeded")
        result = await f.outlet(body)
        assert result["choices"][0]["message"]["content"] == "Custom rate filter"


class TestInletErrorBody:
    """Test _transform_error_body in Inlet class"""

    def setup_method(self):
        self.inlet = Inlet()

    def test_transform_error_body_rate_limit(self):
        """Should transform rate limit error dict body"""
        body = {
            "error": {
                "message": "Rate limit exceeded for end_user: 0f125695-f0a0-41cb-99af-7473a195daec. Limit type: requests. Current limit: 500, Remaining: 0. Limit resets at: 2026-06-09 22:36:44 UTC"
            }
        }
        result = self.inlet._transform_error_body(body)
        assert "Désolé" in result["error"]["message"]
        assert "سَمْحْنِي" in result["error"]["message"]

    def test_transform_error_body_provider_unavailable(self):
        """Should transform provider unavailable error dict body"""
        body = {"error": {"message": "Service Unavailable (503)"}}
        result = self.inlet._transform_error_body(body)
        assert "Désolé" in result["error"]["message"]

    def test_transform_error_body_normal_preserved(self):
        """Should preserve normal body with error key but no recognized pattern"""
        body = {"error": {"message": "Everything is fine here"}}
        result = self.inlet._transform_error_body(body)
        assert result == body

    def test_transform_error_body_string_error(self):
        """Should transform string-type error"""
        body = {"error": "Rate limit exceeded"}
        result = self.inlet._transform_error_body(body)
        assert "Désolé" in result["error"]


class TestFilterErrorBody:
    """Test outlet with error body in Filter class"""

    def setup_method(self):
        self.filter = Filter()

    @pytest.mark.asyncio
    async def test_filter_outlet_error_dict(self):
        """Should transform rate limit error dict via outlet"""
        body = {
            "error": {
                "message": "Rate limit exceeded for end_user: 0f125695-f0a0-41cb-99af-7473a195daec. Limit type: requests. Current limit: 500, Remaining: 0."
            }
        }
        result = await self.filter.outlet(body)
        assert "Désolé" in result["error"]["message"]

    @pytest.mark.asyncio
    async def test_filter_outlet_error_string(self):
        """Should transform string error via outlet"""
        body = {"error": "Rate limit exceeded"}
        result = await self.filter.outlet(body)
        assert "Désolé" in result["error"]

    @pytest.mark.asyncio
    async def test_filter_outlet_normal_preserved(self):
        """Should preserve normal body through outlet"""
        body = {"id": "chatcmpl-123", "choices": [{"message": {"content": "Bonjour"}}]}
        result = await self.filter.outlet(body)
        assert result == body


class TestInletEnrichedEvents:
    """Test enriched events emission in Inlet.outlet"""

    def setup_method(self):
        self.inlet = Inlet()

    def test_inlet_emits_events_on_rate_limit_error(self):
        """Should emit execute, notification and status events on rate limit"""
        emitted = []
        def mock_emitter(payload):
            emitted.append(payload)
        body = {
            "error": {
                "message": "Rate limit exceeded for end_user: 0f125695-f0a0-41cb-99af-7473a195daec. Limit type: requests. Current limit: 500, Remaining: 0."
            }
        }
        result = self.inlet.outlet(body, __event_emitter__=mock_emitter)
        assert "Désolé" in result["error"]["message"]
        assert len(emitted) == 3
        types = [e["type"] for e in emitted]
        assert "execute" in types
        assert "notification" in types
        assert "status" in types
        # Notification payload
        notif = next(e for e in emitted if e["type"] == "notification")
        assert notif["data"]["type"] == "error"
        assert "Désolé" in notif["data"]["content"]
        # Status payload
        status = next(e for e in emitted if e["type"] == "status")
        assert status["data"]["description"] == "Erreur : Limite atteinte"
        assert status["data"]["done"] is True

    def test_inlet_emits_events_on_provider_unavailable(self):
        """Should emit enriched events on provider unavailable"""
        emitted = []
        def mock_emitter(payload):
            emitted.append(payload)
        body = {"error": {"message": "Service Unavailable (503)"}}
        result = self.inlet.outlet(body, __event_emitter__=mock_emitter)
        assert "Désolé" in result["error"]["message"]
        types = [e["type"] for e in emitted]
        assert "notification" in types
        status = next(e for e in emitted if e["type"] == "status")
        assert status["data"]["description"] == "Erreur : Service indisponible"

    def test_inlet_no_events_without_error(self):
        """Should not emit events when there's no error"""
        emitted = []
        def mock_emitter(payload):
            emitted.append(payload)
        body = {"choices": [{"message": {"content": "Hello"}}]}
        result = self.inlet.outlet(body, __event_emitter__=mock_emitter)
        assert result == body
        assert len(emitted) == 0

    def test_inlet_no_events_with_none_emitter(self):
        """Should not crash when emitter is None"""
        body = {"error": {"message": "Rate limit exceeded"}}
        result = self.inlet.outlet(body, __event_emitter__=None)
        assert "Désolé" in result["error"]["message"]


class TestFilterEnrichedEvents:
    """Test enriched events emission in Filter.outlet"""

    def setup_method(self):
        self.filter = Filter()

    @pytest.mark.asyncio
    async def test_filter_emits_events_on_rate_limit_error(self):
        """Should emit execute, notification and status events on rate limit"""
        emitted = []
        async def mock_emitter(payload):
            emitted.append(payload)
        body = {
            "error": {
                "message": "Rate limit exceeded for end_user: 0f125695-f0a0-41cb-99af-7473a195daec. Limit type: requests. Current limit: 500, Remaining: 0."
            }
        }
        result = await self.filter.outlet(body, __event_emitter__=mock_emitter)
        assert "Désolé" in result["error"]["message"]
        assert len(emitted) == 3
        types = [e["type"] for e in emitted]
        assert "execute" in types
        assert "notification" in types
        assert "status" in types
        notif = next(e for e in emitted if e["type"] == "notification")
        assert notif["data"]["type"] == "error"
        status = next(e for e in emitted if e["type"] == "status")
        assert status["data"]["description"] == "Erreur : Limite atteinte"

    @pytest.mark.asyncio
    async def test_filter_emits_events_on_provider_unavailable(self):
        """Should emit enriched events on provider unavailable"""
        emitted = []
        async def mock_emitter(payload):
            emitted.append(payload)
        body = {"error": {"message": "Service Unavailable (503)"}}
        result = await self.filter.outlet(body, __event_emitter__=mock_emitter)
        types = [e["type"] for e in emitted]
        assert "notification" in types
        status = next(e for e in emitted if e["type"] == "status")
        assert status["data"]["description"] == "Erreur : Service indisponible"

    @pytest.mark.asyncio
    async def test_filter_no_events_without_error(self):
        """Should not emit events when there's no error"""
        emitted = []
        async def mock_emitter(payload):
            emitted.append(payload)
        body = {"choices": [{"message": {"content": "Hello"}}]}
        result = await self.filter.outlet(body, __event_emitter__=mock_emitter)
        assert result == body
        assert len(emitted) == 0

    @pytest.mark.asyncio
    async def test_filter_no_events_with_none_emitter(self):
        """Should not crash when emitter is None"""
        body = {"error": {"message": "Rate limit exceeded"}}
        result = await self.filter.outlet(body, __event_emitter__=None)
        assert "Désolé" in result["error"]["message"]


class TestStripReasoningFields:
    """Test stripping of reasoning fields from messages (preventive fix)."""

    def setup_method(self):
        self.filter = Filter()

    def test_strip_reasoning_details_from_assistant(self):
        from error_handler import strip_reasoning_fields
        body = {
            "messages": [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi", "reasoning_details": [{"type": "reasoning.text", "text": "secret"}]},
                {"role": "user", "content": "Again"},
            ]
        }
        result = strip_reasoning_fields(body)
        assert "reasoning_details" not in result["messages"][1]
        assert result["messages"][1]["content"] == "Hi"
        assert result["messages"][0]["content"] == "Hello"

    def test_strip_reasoning_content(self):
        from error_handler import strip_reasoning_fields
        body = {
            "messages": [
                {"role": "assistant", "content": "Hi", "reasoning_content": "thinking..."},
            ]
        }
        result = strip_reasoning_fields(body)
        assert "reasoning_content" not in result["messages"][0]

    def test_no_messages_returns_body(self):
        from error_handler import strip_reasoning_fields
        body = {"model": "m3llm"}
        assert strip_reasoning_fields(body) is body

    def test_no_reasoning_fields_preserves_body(self):
        from error_handler import strip_reasoning_fields
        body = {"messages": [{"role": "user", "content": "Hi"}]}
        result = strip_reasoning_fields(body)
        assert result == body

    @pytest.mark.asyncio
    async def test_filter_inlet_strips_reasoning(self):
        body = {
            "messages": [
                {"role": "assistant", "content": "Hi", "reasoning_details": [{"text": "leak"}]},
            ]
        }
        result = await self.filter.inlet(body)
        assert "reasoning_details" not in result["messages"][0]


class TestBadRequestDetection:
    """Test detection of 400 / extra_forbidden errors."""

    def setup_method(self):
        self.filter = Filter()

    def test_is_bad_request_extra_forbidden(self):
        text = 'litellm.BadRequestError: MistralException - {"detail":[{"type":"extra_forbidden","loc":["body","messages",2,"assistant","reasoning_details"],"msg":"Extra inputs are not permitted"}]}'
        assert self.filter._is_bad_request_error(text) is True

    def test_is_bad_request_400(self):
        text = "400 Bad Request"
        assert self.filter._is_bad_request_error(text) is True

    def test_is_not_bad_request(self):
        text = "Rate limit exceeded"
        assert self.filter._is_bad_request_error(text) is False

    @pytest.mark.asyncio
    async def test_outlet_rewrites_bad_request_to_generic(self):
        body = {
            "error": {
                "message": 'litellm.BadRequestError: MistralException - {"detail":[{"type":"extra_forbidden","loc":["body","messages",2,"assistant","reasoning_details"],"msg":"Extra inputs are not permitted","input":[{"type":"reasoning.text","text":"LEAKED REASONING"}]}]}'
            }
        }
        result = await self.filter.outlet(body)
        assert "LEAKED REASONING" not in result["error"]["message"]
        assert "Désolé" in result["error"]["message"]


class TestFilterStreamErrorInterception:
    """Test mid-stream error interception in Filter.stream (SSE error chunks)."""

    def setup_method(self):
        self.filter = Filter()

    @pytest.mark.asyncio
    async def test_stream_passes_normal_chunk(self):
        """Normal SSE chunks (with choices) should pass through unchanged."""
        event = {"choices": [{"delta": {"content": "Hello"}, "finish_reason": None}]}
        result = await self.filter.stream(event)
        assert result == event

    @pytest.mark.asyncio
    async def test_stream_intercepts_rate_limit_error_dict(self):
        """Mid-stream rate-limit error chunk should be rewritten to friendly message."""
        event = {
            "error": {
                "message": "litellm.MidStreamFallbackError: litellm.RateLimitError: RateLimitError: OpenrouterException - rate_limit_exceeded"
            }
        }
        result = await self.filter.stream(event)
        assert "Désolé" in result["error"]["message"]
        assert "سَمْحْنِي" in result["error"]["message"]
        # Original technical text must be gone
        assert "MidStreamFallbackError" not in result["error"]["message"]

    @pytest.mark.asyncio
    async def test_stream_intercepts_provider_unavailable(self):
        """Mid-stream provider-unavailable error should be rewritten."""
        event = {"error": {"message": "MidStreamFallbackError: Connection timed out"}}
        result = await self.filter.stream(event)
        assert "machine à café" in result["error"]["message"]

    @pytest.mark.asyncio
    async def test_stream_intercepts_string_error(self):
        """String-type error should be rewritten."""
        event = {"error": "Rate limit exceeded for end_user: 123"}
        result = await self.filter.stream(event)
        assert "Désolé" in result["error"]

    @pytest.mark.asyncio
    async def test_stream_emits_enriched_events_on_rate_limit(self):
        """Should emit sound + notification + status on mid-stream rate limit."""
        emitted = []
        async def mock_emitter(payload):
            emitted.append(payload)
        event = {"error": {"message": "rate_limit_exceeded"}}
        await self.filter.stream(event, __event_emitter__=mock_emitter)
        types = [e["type"] for e in emitted]
        assert "execute" in types
        assert "notification" in types
        assert "status" in types
        status = next(e for e in emitted if e["type"] == "status")
        assert status["data"]["description"] == "Erreur : Limite atteinte"

    @pytest.mark.asyncio
    async def test_stream_no_events_without_error(self):
        """Normal chunks should not emit any events."""
        emitted = []
        async def mock_emitter(payload):
            emitted.append(payload)
        event = {"choices": [{"delta": {"content": "Hi"}}]}
        await self.filter.stream(event, __event_emitter__=mock_emitter)
        assert len(emitted) == 0

    @pytest.mark.asyncio
    async def test_stream_no_crash_with_none_emitter(self):
        """Should not crash when __event_emitter__ is None."""
        event = {"error": {"message": "Rate limit exceeded"}}
        result = await self.filter.stream(event, __event_emitter__=None)
        assert "Désolé" in result["error"]["message"]

    @pytest.mark.asyncio
    async def test_stream_unrecognized_error_passes_through(self):
        """Errors that don't match any pattern should pass through unchanged."""
        event = {"error": {"message": "Some unknown weird thing"}}
        result = await self.filter.stream(event)
        assert result == event

    @pytest.mark.asyncio
    async def test_stream_empty_error_message_passes_through(self):
        """Empty error message should pass through."""
        event = {"error": {"message": ""}}
        result = await self.filter.stream(event)
        assert result == event

    @pytest.mark.asyncio
    async def test_stream_real_midstream_fallback_error(self):
        """Reproduce the exact error from the user report."""
        real_error = (
            "litellm.MidStreamFallbackError: litellm.RateLimitError: RateLimitError: "
            "OpenrouterException - Message: JSON error injected into SSE stream, "
            "Metadata: {'error_type': 'rate_limit_exceeded'}, User ID: No fallback "
            "model group found for original model_group=m3llm-vision. "
            "Fallbacks=[{'m3llm': ['m3llm-vision']}]. Received Model Group=m3llm-vision"
        )
        event = {"error": {"message": real_error}}
        result = await self.filter.stream(event)
        assert "MidStreamFallbackError" not in result["error"]["message"]
        assert "OpenrouterException" not in result["error"]["message"]
        assert "Désolé" in result["error"]["message"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])