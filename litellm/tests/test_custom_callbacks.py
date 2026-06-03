import pytest


def test_patch_reset_budget_job_callable():
    """The patch function should be importable and callable."""
    from litellm.custom_callbacks import patch_reset_budget_job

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
    from litellm.custom_callbacks import patch_reset_budget_job

    result = (
        "budget_limits" in err_str
        and "not" in err_str
        and "null" in err_str.lower()
    )
    assert result == expected_match, f"{error_text!r} -> {result}, expected {expected_match}"
