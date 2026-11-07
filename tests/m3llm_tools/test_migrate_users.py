"""Offline unit tests for ``librechat/migrate_users.py``.

The migration module is loaded by file path so these tests run with the
standard library plus pytest only -- no psycopg2, pymongo or bson needed.
Every document build receives a fake ``id_factory``.
"""

from __future__ import annotations

import importlib.util
import itertools
import json
import pathlib
import sys
from datetime import datetime, timedelta, timezone

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "librechat" / "migrate_users.py"

_spec = importlib.util.spec_from_file_location("migrate_users_under_test", MODULE_PATH)
assert _spec is not None and _spec.loader is not None
migrate_users = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = migrate_users
_spec.loader.exec_module(migrate_users)

BCRYPT_HASH = "$2b$12$abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGHIJKLMNOPQRSTUV"


def make_id_factory():
    counter = itertools.count(1)
    return lambda: f"oid-{next(counter)}"


def base_row(**overrides):
    row = {
        "id": "owui-user-1",
        "email": "E2E@M3LLM.TEST",
        "name": "E2E Tester",
        "role": "user",
        "username": "e2etester",
        "profile_image_url": "https://cdn.example.test/avatar.png",
        "oauth": None,
        "created_at": 1_700_000_000_000,
    }
    row.update(overrides)
    return row


def build(row=None, auth_row=None):
    return migrate_users.build_user_doc(
        row if row is not None else base_row(),
        {"password": BCRYPT_HASH, "active": True} if auth_row is None else auth_row,
        make_id_factory(),
    )


# ---------------------------------------------------------------------------
# OAuth / provider
# ---------------------------------------------------------------------------


def test_google_sub_from_dict_oauth():
    row = base_row(oauth={"google": {"sub": "google-sub-123"}})
    doc = build(row, {"password": None, "active": True})

    assert doc["provider"] == "google"
    assert doc["googleId"] == "google-sub-123"
    assert "password" not in doc


def test_google_sub_from_json_string_oauth():
    row = base_row(oauth=json.dumps({"google": {"sub": "google-sub-456"}}))
    doc = build(row, {"password": None, "active": True})

    assert doc["provider"] == "google"
    assert doc["googleId"] == "google-sub-456"


def test_google_sub_from_double_encoded_provider_value():
    row = base_row(oauth={"google": json.dumps({"sub": "google-sub-789"})})
    doc = build(row, {"password": None, "active": True})

    assert doc["provider"] == "google"
    assert doc["googleId"] == "google-sub-789"


def test_google_user_keeps_bcrypt_hash_when_present():
    row = base_row(oauth={"google": {"sub": "google-sub-123"}})
    doc = build(row, {"password": BCRYPT_HASH, "active": True})

    assert doc["provider"] == "google"
    assert doc["googleId"] == "google-sub-123"
    assert doc["password"] == BCRYPT_HASH


def test_missing_oauth_column_means_local_user():
    row = base_row()
    row.pop("oauth")
    doc = build(row)

    assert doc["provider"] == "local"
    assert "googleId" not in doc


def test_malformed_oauth_string_is_treated_as_local():
    row = base_row(oauth="{not-json")
    doc = build(row)

    assert doc["provider"] == "local"
    assert "googleId" not in doc


# ---------------------------------------------------------------------------
# Password and skip rules
# ---------------------------------------------------------------------------


def test_local_user_with_bcrypt_hash_keeps_password():
    doc = build(base_row(oauth=None))

    assert doc["provider"] == "local"
    assert doc["password"] == BCRYPT_HASH
    assert "googleId" not in doc


@pytest.mark.parametrize("password", [None, "", "plaintext-password"])
def test_local_user_without_bcrypt_hash_is_skipped(password):
    row = base_row(oauth=None)
    auth_row = {"password": password, "active": True}

    assert build(row, auth_row) is None
    plan = migrate_users.plan_user(row, auth_row)
    assert plan.skip_reason == migrate_users.SKIP_NO_PASSWORD


def test_pending_role_is_skipped():
    row = base_row(role="pending")
    auth_row = {"password": BCRYPT_HASH, "active": True}

    assert build(row, auth_row) is None
    plan = migrate_users.plan_user(row, auth_row)
    assert plan.skip_reason == migrate_users.SKIP_PENDING
    assert plan.role is None


def test_inactive_auth_is_skipped():
    row = base_row()
    auth_row = {"password": BCRYPT_HASH, "active": False}

    assert build(row, auth_row) is None
    plan = migrate_users.plan_user(row, auth_row)
    assert plan.skip_reason == migrate_users.SKIP_INACTIVE


def test_empty_email_is_skipped():
    row = base_row(email="   ")

    assert build(row) is None
    plan = migrate_users.plan_user(row, {"password": BCRYPT_HASH, "active": True})
    assert plan.skip_reason == migrate_users.SKIP_EMPTY_EMAIL


@pytest.mark.parametrize(
    ("source_role", "expected"),
    [
        ("admin", "ADMIN"),
        ("user", "USER"),
        ("ADMIN", "ADMIN"),
        (None, "USER"),
    ],
)
def test_role_mapping(source_role, expected):
    doc = build(base_row(role=source_role))
    assert doc["role"] == expected


# ---------------------------------------------------------------------------
# Username derivation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"username": "explicit-user"}, "explicit-user"),
        ({"username": "", "name": "E2E Tester"}, "e2e-tester"),
        (
            {"username": None, "name": "محمد أحمد", "email": "mohamed@example.com"},
            "mohamed",
        ),
        ({"username": "", "name": "A" * 60}, "a" * 50),
        ({"username": "u" * 60}, "u" * 50),
    ],
)
def test_username_fallbacks(overrides, expected):
    doc = build(base_row(**overrides))
    assert doc["username"] == expected
    assert len(doc["username"]) <= 50


# ---------------------------------------------------------------------------
# Token helpers -- exact LibreChat samples
# ---------------------------------------------------------------------------


def test_text_tokens_exact_samples():
    assert migrate_users.text_tokens("E2E Tester") == ["e2e", "tester"]
    assert migrate_users.text_tokens("e2etester") == ["e2etester"]


def test_text_tokens_dedupe_preserves_order():
    assert migrate_users.text_tokens("Foo foo-bar FOO_baz") == ["foo", "bar", "baz"]


def test_email_tokens_exact_sample():
    assert migrate_users.email_tokens("e2e@m3llm.test") == [
        "e2e@m3llm.test",
        "e2e",
        "m3llm",
        "test",
    ]


def test_document_token_fields_use_exact_samples():
    doc = build(base_row(name="E2E Tester", username="e2etester"))

    assert doc["nameTokens"] == ["e2e", "tester"]
    assert doc["emailTokens"] == ["e2e@m3llm.test", "e2e", "m3llm", "test"]
    assert doc["usernameTokens"] == ["e2etester"]


# ---------------------------------------------------------------------------
# Avatar, timestamps and email normalization
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://example.test/a.png", "https://example.test/a.png"),
        ("http://example.test/a.png", "http://example.test/a.png"),
        ("data:image/png;base64,AAAA", None),
        ("/relative/avatar.png", None),
        (None, None),
    ],
)
def test_avatar_filtering(value, expected):
    doc = build(base_row(profile_image_url=value))
    assert doc["avatar"] == expected


def test_created_at_milliseconds_becomes_aware_utc_datetime():
    doc = build(base_row(created_at=1_700_000_000_000))

    expected = datetime(2023, 11, 14, 22, 13, 20, tzinfo=timezone.utc)
    assert doc["createdAt"] == expected
    assert doc["updatedAt"] == expected
    assert doc["createdAt"].tzinfo is timezone.utc


def test_created_at_fallback_is_aware_utc_now():
    before = datetime.now(timezone.utc) - timedelta(seconds=2)
    doc = build(base_row(created_at=None))
    after = datetime.now(timezone.utc) + timedelta(seconds=2)

    assert before <= doc["createdAt"] <= after
    assert doc["createdAt"].tzinfo is timezone.utc


def test_email_is_trimmed_and_lowercased():
    doc = build(base_row(email="  E2E@M3LLM.TEST  "))

    assert doc["email"] == "e2e@m3llm.test"
    assert doc["emailTokens"] == ["e2e@m3llm.test", "e2e", "m3llm", "test"]


# ---------------------------------------------------------------------------
# Target document shape and safety helpers
# ---------------------------------------------------------------------------


def test_document_shape_matches_verified_librechat_collection():
    doc = build(base_row())

    assert set(doc) == {
        "_id",
        "name",
        "username",
        "email",
        "emailVerified",
        "avatar",
        "provider",
        "role",
        "plugins",
        "twoFactorEnabled",
        "termsAccepted",
        "backupCodes",
        "favorites",
        "skillStates",
        "pinnedOrder",
        "personalization",
        "__v",
        "createdAt",
        "updatedAt",
        "nameTokens",
        "emailTokens",
        "usernameTokens",
        "password",
    }
    assert doc["_id"] == "oid-1"
    assert doc["emailVerified"] is True
    assert doc["plugins"] == []
    assert doc["twoFactorEnabled"] is False
    assert doc["termsAccepted"] is False
    assert doc["backupCodes"] == []
    assert doc["favorites"] == []
    assert doc["skillStates"] == {}
    assert doc["pinnedOrder"] == []
    assert doc["personalization"] == {
        "memories": True,
        "statefulCodeEnvironment": "user",
    }
    assert doc["__v"] == 0


def test_id_factory_is_called_once_per_document():
    factory = make_id_factory()
    doc = migrate_users.build_user_doc(base_row(), {"password": BCRYPT_HASH}, factory)
    assert doc["_id"] == "oid-1"


def test_redact_uri_hides_credentials():
    assert (
        migrate_users.redact_uri("postgresql://bob:s3cret@db:5432/m3llm")
        == "postgresql://bob:***@db:5432/m3llm"
    )
    assert (
        migrate_users.redact_uri("mongodb://user:p%40ss@mongodb:27017/LibreChat")
        == "mongodb://user:***@mongodb:27017/LibreChat"
    )
    assert (
        migrate_users.redact_uri("postgresql://db:5432/m3llm")
        == "postgresql://db:5432/m3llm"
    )


# ---------------------------------------------------------------------------
# SQL construction guardrails (pure, no driver)
# ---------------------------------------------------------------------------


def test_source_query_uses_only_present_optional_columns():
    sql, uses_auth = migrate_users.build_source_query(
        {"id", "email", "name", "role", "created_at"},
        set(),
    )

    assert uses_auth is False
    assert 'u."id"' in sql
    assert 'u."email"' in sql
    assert 'u."username"' not in sql
    assert 'u."oauth"' not in sql
    assert '"auth"' not in sql


def test_source_query_joins_auth_when_available():
    sql, uses_auth = migrate_users.build_source_query(
        {"id", "email", "name", "role", "created_at", "username", "oauth"},
        {"password", "active"},
    )

    assert uses_auth is True
    assert 'a."password"' in sql
    assert 'a."active" AS auth_active' in sql
    assert 'LEFT JOIN "auth" a ON a.id = u.id' in sql


def test_source_query_rejects_missing_required_column():
    with pytest.raises(migrate_users.SchemaError):
        migrate_users.build_source_query({"id", "email", "name"}, set())
