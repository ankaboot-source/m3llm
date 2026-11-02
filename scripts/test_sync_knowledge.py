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


def test_collect_knowledge_files_excludes_all_pdfs(tmp_path):
    """No PDF must be collected for RAG sync, regardless of text companions."""
    import sync_plugins

    (tmp_path / "Guide_Identification_Oiseaux.pdf").write_bytes(b"%PDF-fake")
    (tmp_path / "guide_identification_oiseaux.md").write_text("notes")
    (tmp_path / "other.pdf").write_bytes(b"%PDF-other")
    (tmp_path / "plain.txt").write_text("text")

    result = sync_plugins.collect_knowledge_files(tmp_path)
    names = {p.name for p in result}
    assert "Guide_Identification_Oiseaux.pdf" not in names
    assert "other.pdf" not in names
    assert "guide_identification_oiseaux.md" in names
    assert "plain.txt" in names


def test_sync_knowledge_files_directly_removes_stale_kb_files(monkeypatch, tmp_path):
    """KB files that are no longer in the local knowledge dir must be deleted."""
    import sync_plugins

    (tmp_path / "story.md").write_text("# Tunisia")

    # KB still has 'gone.md' (deleted from repo) plus 'story.md' (still local).
    monkeypatch.setattr(sync_plugins, "get_kb_files", lambda token, kb_id: [
        {"id": "f-stale", "filename": "gone.md", "size": 1, "created_at": 1},
        {"id": "f-keep", "filename": "story.md", "size": 2, "created_at": 2},
    ])

    deleted = []
    monkeypatch.setattr(
        sync_plugins, "delete_file", lambda token, file_id: deleted.append(file_id) or True
    )
    # No-op the other helpers so the test focuses on the deletion step.
    monkeypatch.setattr(sync_plugins, "dedup_kb_files", lambda token, kb_id: 0)
    monkeypatch.setattr(sync_plugins, "get_kb_filenames", lambda token, kb_id: {"story.md"})
    monkeypatch.setattr(sync_plugins, "upload_file", lambda *a, **k: None)
    monkeypatch.setattr(sync_plugins, "wait_for_file_processing", lambda *a, **k: True)
    monkeypatch.setattr(sync_plugins, "add_file_to_knowledge", lambda *a, **k: True)

    ok, _ = sync_plugins.sync_knowledge_files_directly("token", "kb-1", knowledge_dir=tmp_path)
    assert ok is True
    # Only the stale file is removed; the one that matches the local set stays.
    assert deleted == ["f-stale"]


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

    def fake_upload(token, file_path, **kwargs):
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
    # Dedup must run before upload; stub it to a no-op.
    monkeypatch.setattr(sync_plugins, "dedup_kb_files", lambda token, kb_id: 0)
    monkeypatch.setattr(sync_plugins, "get_kb_filenames", lambda token, kb_id: set())

    ok, kb_ids = sync_plugins.sync_knowledge_files_directly(
        "token", "kb-1", knowledge_dir=tmp_path
    )
    assert ok is True
    assert kb_ids == [{"id": "kb-1", "name": sync_plugins.OIKB_KB_NAME}]
    assert len(uploaded) == 1
    assert added == [("kb-1", "f1")]


def test_sync_knowledge_files_directly_skips_existing(monkeypatch, tmp_path):
    """Files already in the KB (by filename) must not be re-uploaded."""
    import sync_plugins

    (tmp_path / "story.md").write_text("# Tunisia")
    (tmp_path / "new.md").write_text("# New")

    uploaded = []

    def fake_upload(token, file_path, **kwargs):
        uploaded.append(Path(file_path).name)
        return "f-new"

    monkeypatch.setattr(sync_plugins, "upload_file", fake_upload)
    monkeypatch.setattr(sync_plugins, "wait_for_file_processing", lambda *a, **k: True)
    monkeypatch.setattr(sync_plugins, "add_file_to_knowledge", lambda *a: True)
    monkeypatch.setattr(sync_plugins, "dedup_kb_files", lambda token, kb_id: 0)
    # story.md already exists -> should be skipped
    monkeypatch.setattr(sync_plugins, "get_kb_filenames", lambda token, kb_id: {"story.md"})

    ok, kb_ids = sync_plugins.sync_knowledge_files_directly(
        "token", "kb-1", knowledge_dir=tmp_path
    )
    assert ok is True
    assert uploaded == ["new.md"]  # only the new file


# --- dedup + response shape handling ---


def test_get_kb_files_handles_dict_response(monkeypatch):
    """OWUI /files endpoint returns {"items": [...], "total": N}."""
    import sync_plugins

    def fake_api_request(url, method, token, data=None, timeout=30, _retries=None):
        assert "/files" in url, f"expected /files endpoint, got {url}"
        return 200, {"items": [
            {"id": "f1", "filename": "a.md", "size": 10, "created_at": 100},
            {"id": "f2", "filename": "b.md", "size": 20, "created_at": 200},
        ], "total": 2}

    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)
    files = sync_plugins.get_kb_files("token", "kb-1")
    assert len(files) == 2
    assert files[0]["id"] == "f1"
    assert files[0]["filename"] == "a.md"


def test_get_kb_files_handles_list_response(monkeypatch):
    """Defensive: some versions may return a bare list of files."""
    import sync_plugins

    def fake_api_request(url, method, token, data=None, timeout=30, _retries=None):
        assert "/files" in url
        return 200, [{"id": "f1", "filename": "a.md", "size": 10, "created_at": 1}]

    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)
    files = sync_plugins.get_kb_files("token", "kb-1")
    assert len(files) == 1
    assert files[0]["filename"] == "a.md"


def test_get_kb_files_returns_empty_on_error(monkeypatch):
    import sync_plugins

    monkeypatch.setattr(sync_plugins, "api_request", lambda *a, **k: (500, {"detail": "err"}))
    assert sync_plugins.get_kb_files("token", "kb-1") == []


def test_get_kb_files_paginates(monkeypatch):
    """When total > page_size, get_kb_files must fetch all pages."""
    import sync_plugins

    pages = []

    def fake_api_request(url, method, token, data=None, timeout=30, _retries=None):
        # page_size is 100; return 100 items on page 1, 50 on page 2
        if "page=1" in url:
            pages.append(1)
            return 200, {"items": [{"id": f"f{i}", "filename": f"file{i}.md", "size": 1, "created_at": i} for i in range(100)], "total": 150}
        elif "page=2" in url:
            pages.append(2)
            return 200, {"items": [{"id": f"f{i}", "filename": f"file{i}.md", "size": 1, "created_at": i} for i in range(100, 150)], "total": 150}
        return 404, {}

    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)
    files = sync_plugins.get_kb_files("token", "kb-1")
    assert pages == [1, 2]
    assert len(files) == 150


def test_dedup_kb_files_keeps_oldest_deletes_rest(monkeypatch):
    """When a filename appears N times, keep the oldest, delete the rest."""
    import sync_plugins

    deleted = []

    def fake_get_kb_files(token, kb_id):
        return [
            {"id": "f-new", "filename": "dup.md", "size": 10, "created_at": 300},
            {"id": "f-old", "filename": "dup.md", "size": 10, "created_at": 100},
            {"id": "f-mid", "filename": "dup.md", "size": 10, "created_at": 200},
            {"id": "f-uniq", "filename": "uniq.md", "size": 5, "created_at": 50},
        ]

    def fake_delete(token, file_id):
        deleted.append(file_id)
        return True

    monkeypatch.setattr(sync_plugins, "get_kb_files", fake_get_kb_files)
    monkeypatch.setattr(sync_plugins, "delete_file", fake_delete)

    removed = sync_plugins.dedup_kb_files("token", "kb-1")
    assert removed == 2
    # f-old (created_at=100) is kept; f-mid and f-new are deleted
    assert "f-old" not in deleted
    assert set(deleted) == {"f-mid", "f-new"}


def test_dedup_kb_files_no_duplicates(monkeypatch):
    """No duplicates -> no deletions."""
    import sync_plugins

    deleted = []

    monkeypatch.setattr(sync_plugins, "get_kb_files", lambda t, k: [
        {"id": "f1", "filename": "a.md", "size": 1, "created_at": 1},
        {"id": "f2", "filename": "b.md", "size": 1, "created_at": 2},
    ])
    monkeypatch.setattr(sync_plugins, "delete_file", lambda t, f: deleted.append(f) or True)

    assert sync_plugins.dedup_kb_files("token", "kb-1") == 0
    assert deleted == []


def test_dedup_kb_files_empty_kb(monkeypatch):
    import sync_plugins

    monkeypatch.setattr(sync_plugins, "get_kb_files", lambda t, k: [])
    monkeypatch.setattr(sync_plugins, "delete_file", lambda t, f: True)
    assert sync_plugins.dedup_kb_files("token", "kb-1") == 0


def test_delete_file_calls_api(monkeypatch):
    import sync_plugins

    calls = []

    def fake_api_request(url, method, token, data=None, timeout=30, _retries=None):
        calls.append((url, method))
        return 200, {}

    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)
    ok = sync_plugins.delete_file("token", "f-123")
    assert ok is True
    assert calls == [(f"{sync_plugins.OPENWEBUI_URL}/api/v1/files/f-123", "DELETE")]


def test_sync_oikb_knowledge_falls_back_when_oikb_missing(monkeypatch, tmp_path):
    import sync_plugins
    import shutil

    (tmp_path / "book.md").write_text("text")

    monkeypatch.setattr(shutil, "which", lambda cmd: None)
    monkeypatch.setattr(sync_plugins, "ensure_oikb_kb", lambda token, name: "kb-123")
    monkeypatch.setattr(sync_plugins, "ensure_kb_public", lambda token, kb_id: True)
    monkeypatch.setattr(sync_plugins, "test_embedding", lambda token: True)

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


# --- content-hash based sync skip ---


def test_compute_knowledge_hash_deterministic(tmp_path):
    """Same files + content → same hash."""
    import sync_plugins

    (tmp_path / "a.md").write_text("hello")
    (tmp_path / "b.txt").write_text("world")

    h1 = sync_plugins.compute_knowledge_hash(tmp_path)
    h2 = sync_plugins.compute_knowledge_hash(tmp_path)
    assert h1 is not None
    assert h1 == h2


def test_compute_knowledge_hash_changes_on_content_edit(tmp_path):
    import sync_plugins

    (tmp_path / "a.md").write_text("hello")
    h1 = sync_plugins.compute_knowledge_hash(tmp_path)

    (tmp_path / "a.md").write_text("hello world")
    h2 = sync_plugins.compute_knowledge_hash(tmp_path)
    assert h1 != h2


def test_compute_knowledge_hash_changes_on_file_addition(tmp_path):
    import sync_plugins

    (tmp_path / "a.md").write_text("hello")
    h1 = sync_plugins.compute_knowledge_hash(tmp_path)

    (tmp_path / "b.md").write_text("new")
    h2 = sync_plugins.compute_knowledge_hash(tmp_path)
    assert h1 != h2


def test_compute_knowledge_hash_empty_dir(tmp_path):
    import sync_plugins
    assert sync_plugins.compute_knowledge_hash(tmp_path) is None


def test_save_and_load_sync_state(tmp_path, monkeypatch):
    import sync_plugins

    monkeypatch.setattr(sync_plugins, "SYNC_STATE_DIR", str(tmp_path))
    sync_plugins.save_sync_state({"knowledge_hash": "abc123", "kb_id": "kb-1"})

    state = sync_plugins.load_sync_state()
    assert state["knowledge_hash"] == "abc123"
    assert state["kb_id"] == "kb-1"


def test_load_sync_state_missing_file(monkeypatch, tmp_path):
    import sync_plugins
    monkeypatch.setattr(sync_plugins, "SYNC_STATE_DIR", str(tmp_path))
    assert sync_plugins.load_sync_state() == {}


def test_sync_oikb_knowledge_skips_when_hash_unchanged(monkeypatch, tmp_path):
    """When knowledge content hasn't changed, upload must be skipped but
    dedup + stale-removal still run (to clean duplicates from prior syncs)."""
    import sync_plugins

    # Keep knowledge dir and state dir SEPARATE — otherwise the state JSON
    # file (matching **/*.json) would change the knowledge hash on every save.
    knowledge_dir = tmp_path / "knowledge"
    knowledge_dir.mkdir()
    (knowledge_dir / "book.md").write_text("text")

    monkeypatch.setattr(sync_plugins, "ensure_oikb_kb", lambda token, name: "kb-1")
    monkeypatch.setattr(sync_plugins, "ensure_kb_public", lambda token, kb_id: True)
    monkeypatch.setattr(sync_plugins, "test_embedding", lambda token: True)
    monkeypatch.setattr(sync_plugins, "KNOWLEDGE_DIR", str(knowledge_dir))
    monkeypatch.setattr(sync_plugins, "OIKB_FORCE_RESET", False)
    monkeypatch.setattr(sync_plugins, "SYNC_STATE_DIR", str(tmp_path / "state"))

    # Pre-seed the state with a matching hash
    h = sync_plugins.compute_knowledge_hash(knowledge_dir)
    sync_plugins.save_sync_state({"knowledge_hash": h, "kb_id": "kb-1"})

    # dedup + stale-removal must still run even on hash-skip
    dedup_called = []
    stale_called = []
    monkeypatch.setattr(sync_plugins, "dedup_kb_files",
                        lambda t, k: dedup_called.append(1) or 0)
    monkeypatch.setattr(sync_plugins, "remove_stale_kb_files",
                        lambda t, k, **kw: stale_called.append(1) or 0)

    # If sync_knowledge_files_directly is called, the test fails
    def fail_if_called(*a, **k):
        raise AssertionError("upload should be skipped when hash matches")

    monkeypatch.setattr(sync_plugins, "sync_knowledge_files_directly", fail_if_called)

    result = sync_plugins.sync_oikb_knowledge("token")
    assert result == (True, [{"id": "kb-1", "name": sync_plugins.OIKB_KB_NAME}])
    assert dedup_called == [1]  # dedup ran despite hash-skip
    assert stale_called == [1]  # stale-removal ran despite hash-skip


def test_sync_oikb_knowledge_syncs_when_hash_changed(monkeypatch, tmp_path):
    """When knowledge content changed, sync must run + dedup + save new hash."""
    import sync_plugins

    # Keep knowledge dir and state dir SEPARATE — otherwise the state JSON
    # file (matching **/*.json) would change the knowledge hash on every save.
    knowledge_dir = tmp_path / "knowledge"
    knowledge_dir.mkdir()
    (knowledge_dir / "book.md").write_text("new content")

    monkeypatch.setattr(sync_plugins, "ensure_oikb_kb", lambda token, name: "kb-1")
    monkeypatch.setattr(sync_plugins, "ensure_kb_public", lambda token, kb_id: True)
    monkeypatch.setattr(sync_plugins, "test_embedding", lambda token: True)
    monkeypatch.setattr(sync_plugins, "KNOWLEDGE_DIR", str(knowledge_dir))
    monkeypatch.setattr(sync_plugins, "OIKB_FORCE_RESET", False)
    monkeypatch.setattr(sync_plugins, "SYNC_STATE_DIR", str(tmp_path / "state"))

    # State has a stale hash → sync must run
    sync_plugins.save_sync_state({"knowledge_hash": "old-hash", "kb_id": "kb-1"})

    dedup_called = []
    stale_called = []
    monkeypatch.setattr(sync_plugins, "dedup_kb_files",
                        lambda t, k: dedup_called.append(1) or 0)
    monkeypatch.setattr(sync_plugins, "remove_stale_kb_files",
                        lambda t, k, **kw: stale_called.append(1) or 0)
    monkeypatch.setattr(sync_plugins, "sync_knowledge_files_directly",
                        lambda t, k: (True, [{"id": k, "name": sync_plugins.OIKB_KB_NAME}]))

    result = sync_plugins.sync_oikb_knowledge("token")
    assert result[0] is True
    assert dedup_called == [1]  # dedup ran before sync
    assert stale_called == [1]  # stale-removal ran before sync

    # State must be updated with the new hash
    state = sync_plugins.load_sync_state()
    assert state["knowledge_hash"] == sync_plugins.compute_knowledge_hash(knowledge_dir)
    assert state["kb_id"] == "kb-1"


def test_sync_oikb_knowledge_force_reset_bypasses_hash(monkeypatch, tmp_path):
    """OIKB_FORCE_RESET=true must force sync even when hash matches."""
    import sync_plugins

    # Keep knowledge dir and state dir SEPARATE — otherwise the state JSON
    # file (matching **/*.json) would change the knowledge hash on every save.
    knowledge_dir = tmp_path / "knowledge"
    knowledge_dir.mkdir()
    (knowledge_dir / "book.md").write_text("text")

    monkeypatch.setattr(sync_plugins, "ensure_oikb_kb", lambda token, name: "kb-1")
    monkeypatch.setattr(sync_plugins, "ensure_kb_public", lambda token, kb_id: True)
    monkeypatch.setattr(sync_plugins, "test_embedding", lambda token: True)
    monkeypatch.setattr(sync_plugins, "KNOWLEDGE_DIR", str(knowledge_dir))
    monkeypatch.setattr(sync_plugins, "OIKB_FORCE_RESET", True)
    monkeypatch.setattr(sync_plugins, "SYNC_STATE_DIR", str(tmp_path / "state"))

    # State has a matching hash — but FORCE_RESET should bypass it
    h = sync_plugins.compute_knowledge_hash(knowledge_dir)
    sync_plugins.save_sync_state({"knowledge_hash": h, "kb_id": "kb-1"})

    sync_called = []
    monkeypatch.setattr(sync_plugins, "sync_knowledge_files_directly",
                        lambda t, k: sync_called.append(k) or (True, [{"id": k, "name": sync_plugins.OIKB_KB_NAME}]))
    # Mock the reset API call
    monkeypatch.setattr(sync_plugins, "api_request",
                        lambda *a, **k: (200, {}))

    result = sync_plugins.sync_oikb_knowledge("token")
    assert result[0] is True
    assert sync_called == ["kb-1"]  # sync ran despite matching hash

def test_sync_knowledge_files_directly_fails_on_partial_failure(monkeypatch, tmp_path):
    """REGRESSION (2026-09-09, prod: 13/19 gazetteers never retried).

    Bug: an upload/embedding failure was treated as a silent SKIP, so the
    function returned (True, ...) whenever synced_files > 0, and the caller
    saved the content hash — the next run short-circuited as 'content
    unchanged' and the failed files were NEVER retried. With any failure,
    the sync must return False so the caller keeps the hash unsaved and
    retries only the missing files on the next run.
    """
    import sync_plugins

    (tmp_path / "ok.md").write_text("# ok")
    (tmp_path / "fail1.txt").write_text("a")
    (tmp_path / "fail2.txt").write_text("b")

    def fake_upload(token, file_path, **kwargs):
        if "fail" in str(file_path):
            return None  # upload/embed failure
        return f"f-{Path(file_path).name}"

    monkeypatch.setattr(sync_plugins, "upload_file", fake_upload)
    monkeypatch.setattr(sync_plugins, "wait_for_file_processing", lambda token, file_id, **k: True)
    monkeypatch.setattr(sync_plugins, "add_file_to_knowledge", lambda token, kb_id, file_id: True)
    monkeypatch.setattr(sync_plugins, "dedup_kb_files", lambda token, kb_id: 0)
    monkeypatch.setattr(sync_plugins, "get_kb_filenames", lambda token, kb_id: set())

    ok, kb_ids = sync_plugins.sync_knowledge_files_directly(
        "token", "kb-1", knowledge_dir=tmp_path
    )

    assert ok is False, (
        "partial failure must return False so the content hash is NOT saved "
        "— otherwise the next sync short-circuits as 'content unchanged' and "
        "failed files are never retried (prod: 13/19 gazetteers stuck)."
    )
    assert kb_ids == [{"id": "kb-1", "name": sync_plugins.OIKB_KB_NAME}]
