import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def test_knowledge_dir_defaults_to_project_local():
    # When KNOWLEDGE_DIR env var is unset, sync_plugins should default to the
    # project root knowledge/ folder, not /knowledge.
    import importlib
    import sync_plugins

    original = os.environ.pop("KNOWLEDGE_DIR", None)
    try:
        importlib.reload(sync_plugins)
        expected = str(Path(__file__).resolve().parent.parent / "knowledge")
        assert sync_plugins.KNOWLEDGE_DIR == expected, (
            f"Expected KNOWLEDGE_DIR={expected}, got {sync_plugins.KNOWLEDGE_DIR}"
        )
    finally:
        if original is not None:
            os.environ["KNOWLEDGE_DIR"] = original
        importlib.reload(sync_plugins)


# --- direct (oikb-less) knowledge sync helpers ---


def test_collect_knowledge_files_filters(tmp_path):
    import sync_plugins

    # Included
    (tmp_path / "history.md").write_text("tunisia")
    (tmp_path / "data.csv").write_text("x")
    # Excluded by extension (png not in include globs)
    (tmp_path / "image.png").write_text("x")
    # Excluded explicitly
    (tmp_path / "knowledge_descriptions.json").write_text("[]")
    # Hidden / swap / editor backup files
    (tmp_path / ".secret.txt").write_text("x")
    (tmp_path / "file.txt.kate-swp").write_text("x")
    (tmp_path / ".book.md.swp").write_text("x")
    (tmp_path / "chapter.md~").write_text("x")
    (tmp_path / "#draft.md#").write_text("x")

    result = sync_plugins.collect_knowledge_files(tmp_path)
    names = {p.name for p in result}
    assert names == {"history.md", "data.csv"}


def test_add_file_to_knowledge_calls_api(monkeypatch):
    import sync_plugins

    calls = []

    def fake_api_request(url, method, token, data=None, timeout=30, _retries=None):
        calls.append((url, method, token, data))
        return 200, {"id": "file-123", "status": "completed"}

    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)
    ok = sync_plugins.add_file_to_knowledge("token-abc", "kb-1", "file-123")
    assert ok is True
    assert len(calls) == 1
    url, method, token, data = calls[0]
    assert url == f"{sync_plugins.OPENWEBUI_URL}/api/v1/knowledge/kb-1/file/add"
    assert method == "POST"
    assert data == {"file_id": "file-123"}


def test_wait_for_file_processing_polls_until_done(monkeypatch):
    import sync_plugins

    responses = iter([
        (200, {"id": "f1", "status": "processing"}),
        (200, {"id": "f1", "status": "pending"}),
        (200, {"id": "f1", "status": "completed"}),
    ])

    def fake_api_request(url, method, token, data=None, timeout=30, _retries=None):
        return next(responses)

    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)
    ok = sync_plugins.wait_for_file_processing("token", "f1", timeout=2, interval=0.1)
    assert ok is True


def test_wait_for_file_processing_times_out(monkeypatch):
    import sync_plugins

    def fake_api_request(url, method, token, data=None, timeout=30, _retries=None):
        return 200, {"id": "f1", "status": "processing"}

    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)
    ok = sync_plugins.wait_for_file_processing("token", "f1", timeout=0.2, interval=0.1)
    assert ok is False


def test_sync_knowledge_files_directly_uploads_and_links(monkeypatch, tmp_path):
    import sync_plugins

    (tmp_path / "story.md").write_text("# Tunisia")

    uploaded = []
    added = []

    def fake_upload(token, file_path):
        uploaded.append(file_path)
        return "f1"

    def fake_wait(token, file_id, **kwargs):
        return True

    def fake_add(token, kb_id, file_id):
        added.append((kb_id, file_id))
        return True

    monkeypatch.setattr(sync_plugins, "upload_file", fake_upload)
    monkeypatch.setattr(sync_plugins, "wait_for_file_processing", fake_wait)
    monkeypatch.setattr(sync_plugins, "add_file_to_knowledge", fake_add)

    ok, kb_ids = sync_plugins.sync_knowledge_files_directly(
        "token", "kb-1", knowledge_dir=tmp_path
    )
    assert ok is True
    assert kb_ids == [{"id": "kb-1", "name": sync_plugins.OIKB_KB_NAME}]
    assert len(uploaded) == 1
    assert added == [("kb-1", "f1")]


def test_sync_oikb_knowledge_falls_back_when_oikb_missing(monkeypatch, tmp_path):
    import sync_plugins
    import shutil

    (tmp_path / "book.md").write_text("text")

    monkeypatch.setattr(shutil, "which", lambda cmd: None)
    monkeypatch.setattr(sync_plugins, "ensure_oikb_kb", lambda token, name: "kb-123")

    direct_calls = []

    def fake_direct(token, kb_id, knowledge_dir=None):
        direct_calls.append((token, kb_id, knowledge_dir))
        return True, [{"id": kb_id, "name": sync_plugins.OIKB_KB_NAME}]

    monkeypatch.setattr(sync_plugins, "sync_knowledge_files_directly", fake_direct)
    monkeypatch.setattr(sync_plugins, "KNOWLEDGE_DIR", str(tmp_path))

    result = sync_plugins.sync_oikb_knowledge("my-token")
    assert result == (True, [{"id": "kb-123", "name": sync_plugins.OIKB_KB_NAME}])
    assert direct_calls == [("my-token", "kb-123", None)]


# --- link_knowledge_to_model regression ---


def test_link_knowledge_to_model_uses_collection_type(monkeypatch):
    """Regression: meta.knowledge items must use type='collection' (not 'knowledge').

    OpenWebUI builtin tools (query_knowledge_files, list_knowledge, kb_exec) only
    recognise items with type=='collection' when scoping to model-attached KBs.
    Using type='knowledge' silently breaks all knowledge tool queries.
    """
    import sync_plugins

    captured_payload = {}

    def fake_ensure(token):
        return {"id": sync_plugins.M3LLM_MODEL_ID, "name": "m3llm", "meta": {}}

    def fake_update_model(token, model_id, payload):
        captured_payload.update(payload)
        return 200, {"id": model_id}

    monkeypatch.setattr(sync_plugins, "ensure_m3llm_workspace_model", fake_ensure)
    monkeypatch.setattr(sync_plugins, "update_model", fake_update_model)
    monkeypatch.setattr(sync_plugins, "_full_model_payload", lambda target, meta: meta)

    kb_ids = [{"id": "kb-abc", "name": "m3llm-knowledge"}]
    ok = sync_plugins.link_knowledge_to_model("token", kb_ids)

    assert ok is True
    knowledge = captured_payload["meta"]["knowledge"]
    assert len(knowledge) == 1
    assert knowledge[0]["id"] == "kb-abc"
    assert knowledge[0]["name"] == "m3llm-knowledge"
    # The critical assertion: type must be 'collection', NOT 'knowledge'
    assert knowledge[0]["type"] == "collection", (
        "meta.knowledge type must be 'collection' — OpenWebUI builtin tools only "
        "scope to items with type=='collection'. Using 'knowledge' breaks all "
        "knowledge queries silently."
    )