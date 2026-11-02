"""Regression tests for auxiliary model registration (m3llm-vision, m3llm-reasoning).

Bug: vision_router filter rewrites body["model"] to "m3llm-vision", but that
model had no DB row in OpenWebUI (only a LiteLLM-discovered proxy with
is_active=None). OWUI's model registry omits models with falsy is_active
(utils/models.py:163), so chat.py:196 raised "Model not found" after the
filter rewrite. sync_auxiliary_model() now ensures these models get a DB row
with is_active=True + the same filters/tools/skills/capabilities as m3llm.

Implementation note: sync_auxiliary_model uses get_base_models (which queries
/api/v1/models/base and works) rather than get_model_by_id_with_retry (which
queries /api/v1/models/list — workspace models only — and returns None for
LiteLLM-discovered proxies). m3llm's base model is used as the template.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _mock_public_grant(monkeypatch, calls=None):
    """Mock ensure_model_public as succeeding; optionally record model ids."""
    import sync_plugins

    def fake_public(token, model_id):
        if calls is not None:
            calls.append(model_id)
        return True

    monkeypatch.setattr(sync_plugins, "ensure_model_public", fake_public)


def _m3llm_template():
    """A base-model dict for m3llm with the full config (used as template)."""
    return {
        "id": "m3llm",
        "name": "m3llm",
        "base_model_id": None,
        "is_active": True,
        "meta": {
            "capabilities": {"vision": True, "citations": True, "code_interpreter": True},
            "toolIds": ["t1", "t2"],
            "defaultFilterIds": ["vision_router", "error_handler"],
            "skillIds": ["s1"],
            "profile_image_url": "/icon.png",
        },
        "params": {"temperature": 0.7},
        "info": {"params": {"temperature": 0.7}},
    }


def test_auxiliary_models_constant_includes_vision_and_reasoning():
    """M3LLM_AUXILIARY_MODELS must list both vision and reasoning groups."""
    import sync_plugins

    assert "m3llm-vision" in sync_plugins.M3LLM_AUXILIARY_MODELS, (
        "m3llm-vision must be in M3LLM_AUXILIARY_MODELS — without a DB row, "
        "vision_router's model rewrite hits 'Model not found' at chat.py:196."
    )
    assert "m3llm-reasoning" in sync_plugins.M3LLM_AUXILIARY_MODELS


def test_sync_auxiliary_model_creates_with_is_active_true(monkeypatch):
    """When no DB row exists, sync_auxiliary_model must create one with is_active=True."""
    import sync_plugins

    create_payload_captured = {}

    def fake_get_base_models(token):
        return [_m3llm_template()]  # m3llm exists, but no auxiliary row

    def fake_create_model(token, payload):
        create_payload_captured.update(payload)
        return 200, {"id": payload["id"]}

    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    _mock_public_grant(monkeypatch)
    monkeypatch.setattr(sync_plugins, "create_model", fake_create_model)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is True, "sync_auxiliary_model should return True on success"
    assert create_payload_captured.get("id") == "m3llm-vision"
    assert create_payload_captured.get("is_active") is True, (
        "is_active must be True — a falsy value (None/False) causes OWUI to "
        "omit the model from request.app.state.MODELS (utils/models.py:163)."
    )
    assert create_payload_captured.get("base_model_id") is None, (
        "base_model_id should be None (base model pattern, same as m3llm) so "
        "OpenWebUI merges this DB row with the LiteLLM-discovered proxy."
    )


def test_sync_auxiliary_model_create_applies_full_config(monkeypatch):
    """Created auxiliary model must inherit m3llm's filters/tools/skills/capabilities."""
    import sync_plugins

    create_payload_captured = {}

    def fake_get_base_models(token):
        return [_m3llm_template()]

    def fake_create_model(token, payload):
        create_payload_captured.update(payload)
        return 200, {"id": payload["id"]}

    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    _mock_public_grant(monkeypatch)
    monkeypatch.setattr(sync_plugins, "create_model", fake_create_model)

    sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    meta = create_payload_captured.get("meta", {})
    assert meta.get("toolIds") == sync_plugins.M3LLM_REQUIRED_TOOL_IDS
    assert meta.get("defaultFilterIds") == sync_plugins.M3LLM_REQUIRED_FILTER_IDS
    assert meta.get("skillIds") == sync_plugins.M3LLM_REQUIRED_SKILL_IDS
    caps = meta.get("capabilities", {})
    assert caps.get("vision") is True


def test_sync_auxiliary_model_skips_when_already_configured(monkeypatch):
    """sync_auxiliary_model should early-return True when config is up-to-date."""
    import sync_plugins

    create_called = []
    update_called = []

    def fake_get_base_models(token):
        return [
            _m3llm_template(),
            {
                "id": "m3llm-vision",
                "name": "m3llm-vision",
                "base_model_id": None,
                "is_active": True,
                "meta": {
                    "capabilities": dict(sync_plugins.M3LLM_REQUIRED_CAPABILITIES),
                    "toolIds": list(sync_plugins.M3LLM_REQUIRED_TOOL_IDS),
                    "defaultFilterIds": list(sync_plugins.M3LLM_REQUIRED_FILTER_IDS),
                    "skillIds": list(sync_plugins.M3LLM_REQUIRED_SKILL_IDS),
                    "profile_image_url": sync_plugins.M3LLM_ICON_PATH,
                },
            },
        ]

    def fake_create_model(token, payload):
        create_called.append(payload.get("id"))
        return 200, {"id": payload["id"]}

    def fake_update_model(token, model_id, payload):
        update_called.append(model_id)
        return 200, {"id": model_id}

    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    _mock_public_grant(monkeypatch)
    monkeypatch.setattr(sync_plugins, "create_model", fake_create_model)
    monkeypatch.setattr(sync_plugins, "update_model", fake_update_model)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is True
    assert create_called == [], "create_model should NOT be called when DB row exists and is up-to-date"
    assert update_called == [], "update_model should NOT be called when config is already up-to-date"


def test_sync_auxiliary_model_updates_existing_stale_row(monkeypatch):
    """When a DB row exists but config is stale, sync_auxiliary_model must update it."""
    import sync_plugins

    update_payload_captured = {}

    def fake_get_base_models(token):
        return [
            _m3llm_template(),
            {
                "id": "m3llm-vision",
                "name": "m3llm-vision",
                "base_model_id": None,
                "is_active": False,  # stale: should be True
                "meta": {
                    "capabilities": {},
                    "toolIds": [],
                    "defaultFilterIds": [],
                    "skillIds": [],
                    "profile_image_url": "/old.png",
                },
                "params": {},
                "info": {"params": {}},
            },
        ]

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
        update_payload_captured.update(payload)
        return 200, {"id": model_id}

    def fake_create_model(token, payload):
        return 500, {"error": "should not be called"}

    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    _mock_public_grant(monkeypatch)
    monkeypatch.setattr(sync_plugins, "_full_model_payload", fake_full_payload)
    monkeypatch.setattr(sync_plugins, "update_model", fake_update_model)
    monkeypatch.setattr(sync_plugins, "create_model", fake_create_model)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is True
    assert update_payload_captured.get("is_active") is True, "stale is_active=False must be corrected to True"
    meta = update_payload_captured.get("meta", {})
    assert meta.get("toolIds") == sync_plugins.M3LLM_REQUIRED_TOOL_IDS
    assert meta.get("defaultFilterIds") == sync_plugins.M3LLM_REQUIRED_FILTER_IDS


def test_sync_auxiliary_model_retries_as_workspace_proxy_on_reject(monkeypatch):
    """If create with base_model_id=None is rejected, retry as workspace proxy."""
    import sync_plugins

    create_calls = []

    def fake_get_base_models(token):
        return [_m3llm_template()]

    def fake_create_model(token, payload):
        create_calls.append(dict(payload))
        if payload.get("base_model_id") is None:
            return 400, {"error": "base_model_id None not allowed"}
        return 200, {"id": payload["id"]}

    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    _mock_public_grant(monkeypatch)
    monkeypatch.setattr(sync_plugins, "create_model", fake_create_model)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is True
    assert len(create_calls) == 2, "should retry once with base_model_id=model_id"
    assert create_calls[0]["base_model_id"] is None
    assert create_calls[1]["base_model_id"] == "m3llm-vision"
    assert create_calls[1]["is_active"] is True


def test_sync_auxiliary_model_returns_false_when_m3llm_template_missing(monkeypatch):
    """If m3llm base model is missing, sync_auxiliary_model cannot proceed."""
    import sync_plugins

    def fake_get_base_models(token):
        return []  # no m3llm template

    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    _mock_public_grant(monkeypatch)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is False, "should return False when m3llm template is unavailable"

def test_sync_auxiliary_model_grants_public_access(monkeypatch):
    """sync_auxiliary_model MUST make the model public via ensure_model_public.

    OpenWebUI v0.11 AccessGrants: access_control=None means private-to-owner.
    Without a public read grant, check_model_access() raises 'Model not found'
    for every role=user request that vision_router routes to this model.
    """
    import sync_plugins

    public_calls = []

    def fake_get_base_models(token):
        return [_m3llm_template()]  # no DB row -> create path

    def fake_create_model(token, payload):
        return 200, {"id": payload["id"]}

    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    monkeypatch.setattr(sync_plugins, "create_model", fake_create_model)

    def fake_public(token, model_id):
        public_calls.append(model_id)
        return True

    monkeypatch.setattr(sync_plugins, "ensure_model_public", fake_public)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is True
    assert "m3llm-vision" in public_calls, (
        "ensure_model_public must be called with the auxiliary model id — "
        "without the public read grant, role=user chats fail with 'Model not found'."
    )


def test_sync_auxiliary_model_reasserts_grant_when_up_to_date(monkeypatch):
    """The public grant must be re-asserted even when config is up-to-date
    (early-return path) — grants can be lost without config changing."""
    import sync_plugins

    public_calls = []

    def fake_get_base_models(token):
        return [
            _m3llm_template(),
            {
                "id": "m3llm-vision",
                "name": "m3llm-vision",
                "base_model_id": None,
                "is_active": True,
                "meta": {
                    "capabilities": dict(sync_plugins.M3LLM_REQUIRED_CAPABILITIES),
                    "toolIds": list(sync_plugins.M3LLM_REQUIRED_TOOL_IDS),
                    "defaultFilterIds": list(sync_plugins.M3LLM_REQUIRED_FILTER_IDS),
                    "skillIds": list(sync_plugins.M3LLM_REQUIRED_SKILL_IDS),
                    "profile_image_url": sync_plugins.M3LLM_ICON_PATH,
                },
            },
        ]

    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)

    def fake_public(token, model_id):
        public_calls.append(model_id)
        return True

    monkeypatch.setattr(sync_plugins, "ensure_model_public", fake_public)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is True
    assert "m3llm-vision" in public_calls, (
        "grant must be re-asserted on the early-return path too"
    )


def test_sync_auxiliary_model_fails_hard_when_public_grant_fails(monkeypatch):
    """If the model cannot be made public, sync must FAIL — a private
    auxiliary model breaks every user image chat with 'Model not found'."""
    import sync_plugins

    create_calls = []

    def fake_get_base_models(token):
        return [_m3llm_template()]

    def fake_create_model(token, payload):
        create_calls.append(payload.get("id"))
        return 200, {"id": payload["id"]}

    def fake_public(token, model_id):
        return False

    monkeypatch.setattr(sync_plugins, "get_base_models", fake_get_base_models)
    monkeypatch.setattr(sync_plugins, "create_model", fake_create_model)
    monkeypatch.setattr(sync_plugins, "ensure_model_public", fake_public)

    ok = sync_plugins.sync_auxiliary_model("token", "m3llm-vision")

    assert ok is False, "sync must fail hard when the public grant cannot be set"
    assert create_calls == [], "create must not proceed when the model cannot be made public"
