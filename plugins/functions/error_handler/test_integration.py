"""
Integration tests for Error Handler plugin
Tests full workflows with simulated API responses
"""

import pytest
from error_handler import Pipe, Inlet


class TestOutletTransformation:
    """Test outlet response transformation"""

    def setup_method(self):
        self.inlet = Inlet()

    def test_outlet_transforms_rate_limit_response_string(self):
        """Outlet should transform rate limit error response (string)"""
        response_text = "Rate limit exceeded for end_user: 55110a23-f0d7-4a3f-9ea1-c2f25819a388. Limit type: tokens. Current limit: 10000, Remaining: 0."

        result = self.inlet.outlet(
            body={"messages": []},
            __user__={"id": "test"},
            __response__=response_text
        )

        assert "content" in result
        assert "Désolé" in result["content"]

    def test_outlet_preserves_normal_response(self):
        """Outlet should preserve normal response without error"""
        response_text = "Here's a normal response from the model."

        result = self.inlet.outlet(
            body={"messages": []},
            __user__={"id": "test"},
            __response__=response_text
        )

        assert "content" not in result or result.get("content") == response_text

    def test_outlet_handles_dict_response(self):
        """Outlet should handle dict response format"""
        response_dict = {
            "content": "Rate limit exceeded for end_user: 123",
            "model": "llama3"
        }

        result = self.inlet.outlet(
            body={"messages": []},
            __user__={"id": "test"},
            __response__=response_dict
        )

        assert "content" in result

    def test_outlet_handles_none_response(self):
        """Outlet should handle None response"""
        result = self.inlet.outlet(
            body={"messages": []},
            __user__={"id": "test"},
            __response__=None
        )

        assert result is not None

    def test_outlet_handles_empty_response(self):
        """Outlet should handle empty string response"""
        result = self.inlet.outlet(
            body={"messages": []},
            __user__={"id": "test"},
            __response__=""
        )

        assert result is not None


class TestInletPassthrough:
    """Test inlet message passing"""

    def setup_method(self):
        self.inlet = Inlet()

    def test_inlet_returns_body(self):
        """Inlet should return body unchanged"""
        body = {
            "messages": [
                {"role": "user", "content": "Hello"}
            ],
            "model": "llama3"
        }

        result = self.inlet.inlet(body, __user__={"id": "test"})

        assert result == body

    def test_inlet_handles_empty_body(self):
        """Inlet should handle empty body"""
        result = self.inlet.inlet({}, __user__={"id": "test"})
        assert result == {}


class TestPipePipeMethod:
    """Test main pipe method"""

    def setup_method(self):
        self.pipe = Pipe()

    def test_pipe_returns_ready_status(self):
        """Pipe should return ready status"""
        body = {"messages": [{"role": "user", "content": "test"}]}
        result = self.pipe.pipe(body, __user__={"id": "test"})

        assert isinstance(result, dict)
        assert result.get("status") == "ready"


class TestFullErrorWorkflow:
    """Test complete error transformation workflow"""

    def setup_method(self):
        self.inlet = Inlet()

    def test_full_workflow_rate_limit(self):
        """Complete workflow: rate limit error -> friendly message"""
        error_response = "Rate limit exceeded for end_user: 55110a23-f0d7-4a3f-9ea1-c2f25819a388. Limit type: tokens. Current limit: 10000, Remaining: 0."

        result = self.inlet.outlet(
            body={"messages": []},
            __user__={"id": "test"},
            __response__=error_response
        )

        assert "content" in result
        message = result["content"]
        assert "Désolé" in message
        assert "journée" in message or "اليوم" in message

    def test_full_workflow_generic_error(self):
        """Complete workflow: generic error -> friendly message"""
        error_response = "Connection timeout after 30 seconds"

        result = self.inlet.outlet(
            body={"messages": []},
            __user__={"id": "test"},
            __response__=error_response
        )

        assert result is not None

    def test_full_workflow_quota_exceeded(self):
        """Complete workflow: quota exceeded -> friendly message"""
        error_response = "API quota exceeded for this month"

        result = self.inlet.outlet(
            body={"messages": []},
            __user__={"id": "test"},
            __response__=error_response
        )

        assert "content" in result

    def test_full_workflow_tokens_limit(self):
        """Complete workflow: tokens limit -> friendly message"""
        error_response = "You have reached your tokens limit. Current: 10000, Limit: 10000"

        result = self.inlet.outlet(
            body={"messages": []},
            __user__={"id": "test"},
            __response__=error_response
        )

        assert "content" in result
        assert "Désolé" in result["content"]


class TestCustomValves:
    """Test custom valve configuration"""

    def test_custom_rate_limit_valve(self):
        """Should use custom rate limit message from valves"""
        inlet = Inlet()
        inlet.valves.rate_limit_message = "Custom rate limit: pay more!"

        result = inlet.outlet(
            body={},
            __user__={"id": "test"},
            __response__="Rate limit exceeded"
        )

        assert result["content"] == "Custom rate limit: pay more!"

    def test_custom_generic_valve(self):
        """Should use custom generic message from valves"""
        inlet = Inlet()
        inlet.valves.generic_error_message = "Custom error: try again"

        result = inlet.outlet(
            body={},
            __user__={"id": "test"},
            __response__="Something went wrong"
        )

        assert result.get("content") == "Custom error: try again"


class TestArabicContent:
    """Test Arabic message content"""

    def setup_method(self):
        self.inlet = Inlet()

    def test_rate_limit_contains_arabic(self):
        """Rate limit message should contain Arabic"""
        result = self.inlet.outlet(
            body={},
            __user__={"id": "test"},
            __response__="Rate limit exceeded for end_user: 123"
        )

        assert "سَمْحْنِي" in result["content"] or "اليوم" in result["content"]

    def test_generic_contains_arabic(self):
        """Generic message should contain Arabic"""
        result = self.inlet.outlet(
            body={},
            __user__={"id": "test"},
            __response__="Internal error"
        )

        assert "سَمْحْنِي" in result.get("content", "")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])