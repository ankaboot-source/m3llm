"""Regression tests for auxiliary model registration (m3llm-vision, m3llm-reasoning).

Bug: vision_router filter rewrites body["model"] to "m3llm-vision", but that
model had no DB row in OpenWebUI (only a LiteLLM-discovered proxy with
is_active=None). OWUI's model registry omits models with falsy is_active
(utils/models.py:163), so chat.py:196 raised "Model not found" after the
filter rewrite. sync_auxiliary_model() now ensures these models get a DB row
with is_active=True + the same filters/tools/skills/capabilities as m3llm.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def test_auxiliary_models_constant_includes_vision_and_reasoning():
    """M3LLM_AUXILIARY_MODELS must list both vision and reasoning groups."""
    import sync_plugins

    assert "m3llm-vision" in sync_plugins.M3LLM_AUXILIARY_MODELS, (
        "m3llm-vision must be in M3LLM_AUXILIARY_MODELS — without a DB row, "
        "vision_router's model rewrite hits 'Model not found' at chat.py:196."
    )
    assert "m3llm-reasoning" in sync_plugins.M3LLM_AUXILIARY_MODELS


def test_sync_auxiliary_model_sets_is_active_true(monkeypatch):
    """sync_auxiliary_model must set is_active=True on the model DB row."""
    import sync_plugins

    captured = {}

    def fake_get_model(token, model_id, max_retries=3, delay=3):
        return {
            "id": model_id,
            "name": model_id,
            "meta": {},
            "is_active": None,  # the bug: falsy → omitted from MODELS
            "base_model_id": None,
        }

    def fake_get_base_models(token):
        return []  # no DB row exists yet

    def fake_full_payload(model, overrides=None):
        return {
            "id": model["id"],
            "base_model_id": model.get("base_model_id"),
            "name": model.get("name", model["id"]),
            "meta": (model.get("meta") or {}).copy(),
            "params": {},
            "access_grants": [],
            "is_active": model.get("is_active", True),
        }

    def fake_update_model(token, model_id, payload):
        captured.update(payload)
        return 200, {"id": model_id}

    monkeypatch.setattr(sync_plugins, "get_model_by_id_with_retry", fake_get_model)
    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    monkeypatch.setattr(sync_plugins, "_full_model_payload", fake_full_payload)
    monkeypatch.setattr(sync_plugins, "update_model", fake_update_model)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is True, "sync_auxiliary_model should return True on success"
    assert captured.get("is_active") is True, (
        "is_active must be True — a falsy value (None/False) causes OWUI to "
        "omit the model from request.app.state.MODELS (utils/models.py:163)."
    )


def test_sync_auxiliary_model_applies_full_config(monkeypatch):
    """sync_auxiliary_model must apply m3llm's filters/tools/skills/capabilities."""
    import sync_plugins

    captured_meta = {}

    def fake_get_model(token, model_id, max_retries=3, delay=3):
        return {"id": model_id, "name": model_id, "meta": {}, "is_active": None}

    def fake_get_base_models(token):
        return []

    def fake_full_payload(model, overrides=None):
        return {
            "id": model["id"],
            "base_model_id": None,
            "name": model["id"],
            "meta": (model.get("meta") or {}).copy(),
            "params": {},
            "access_grants": [],
            "is_active": True,
        }

    def fake_update_model(token, model_id, payload):
        captured_meta.update(payload.get("meta", {}))
        return 200, {"id": model_id}

    monkeypatch.setattr(sync_plugins, "get_model_by_id_with_retry", fake_get_model)
    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    monkeypatch.setattr(sync_plugins, "_full_model_payload", fake_full_payload)
    monkeypatch.setattr(sync_plugins, "update_model", fake_update_model)

    sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    # Must inherit the same filters/tools/skills/capabilities as m3llm.
    assert captured_meta.get("toolIds") == sync_plugins.M3LLM_REQUIRED_TOOL_IDS
    assert captured_meta.get("defaultFilterIds") == sync_plugins.M3LLM_REQUIRED_FILTER_IDS
    assert captured_meta.get("skillIds") == sync_plugins.M3LLM_REQUIRED_SKILL_IDS
    caps = captured_meta.get("capabilities", {})
    assert caps.get("vision") is True


def test_sync_auxiliary_model_skips_when_already_configured(monkeypatch):
    """sync_auxiliary_model should early-return True when config is up-to-date."""
    import sync_plugins

    update_called = []

    def fake_get_model(token, model_id, max_retries=3, delay=3):
        return {"id": model_id, "name": model_id, "meta": {}, "is_active": None}

    def fake_get_base_models(token):
        return [{
            "id": "m3llm-vision",
            "name": "m3llm-vision",
            "is_active": True,
            "meta": {
                "capabilities": dict(sync_plugins.M3LLM_REQUIRED_CAPABILITIES),
                "toolIds": list(sync_plugins.M3LLM_REQUIRED_TOOL_IDS),
                "defaultFilterIds": list(sync_plugins.M3LLM_REQUIRED_FILTER_IDS),
                "skillIds": list(sync_plugins.M3LLM_REQUIRED_SKILL_IDS),
            },
        }]

    def fake_update_model(token, model_id, payload):
        update_called.append(model_id)
        return 200, {"id": model_id}

    monkeypatch.setattr(sync_plugins, "get_model_by_id_with_retry", fake_get_model)
    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    monkeypatch.setattr(sync_plugins, "update_model", fake_update_model)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is True
    assert update_called == [], (
        "update_model should NOT be called when config is already up-to-date"
    )


def test_sync_auxiliary_model_creates_via_models_create_on_401(monkeypatch):
    """When update returns 401 (no DB row), sync_auxiliary_model must create it."""
    import sync_plugins

    create_payload_captured = {}

    def fake_get_model(token, model_id, max_retries=3, delay=3):
        return {"id": model_id, "name": model_id, "meta": {}, "is_active": None}

    def fake_get_base_models(token):
        return []

    def fake_full_payload(model, overrides=None):
        return {
            "id": model["id"],
            "base_model_id": None,
            "name": model["id"],
            "meta": {"capabilities": {}, "toolIds": [], "defaultFilterIds": [], "skillIds": []},
            "params": {},
            "access_grants": [],
            "is_active": True,
        }

    def fake_update_model(token, model_id, payload):
        return 401, {"error": "not found"}

    def fake_api_request(url, method, token, payload):
        create_payload_captured.update(payload)
        return 200, {"id": "m3llm-vision"}

    monkeypatch.setattr(sync_plugins, "get_model_by_id_with_retry", fake_get_model)
    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    monkeypatch.setattr(sync_plugins, "_full_model_payload", fake_full_payload)
    monkeypatch.setattr(sync_plugins, "update_model", fake_update_model)
    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is True
    assert create_payload_captured.get("id") == "m3llm-vision"
    assert create_payload_captured.get("is_active") is True