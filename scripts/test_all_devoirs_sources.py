#!/usr/bin/env python3
"""
One-time end-to-end functional test for the Tunisian Devoirs plugin.

Exercises all 7 configured sources with real network calls, verifies that
each returns at least one result with the expected structure and a direct
download URL, and prints a concise report.

The script is resilient to variable site availability: for each source it
tries a few (level, subject) combinations declared in SITE_CAPABILITIES
until one returns results.

Run from the repo root:
    python scripts/test_all_devoirs_sources.py
"""

import asyncio
import sys
from pathlib import Path

# Add the plugin directory to sys.path so the module imports cleanly.
PLUGIN_DIR = Path(__file__).resolve().parent.parent / "plugins" / "tools" / "tunisian_devoirs"
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

from tunisian_devoirs import Tools, SITE_CAPABILITIES  # noqa: E402


REQUIRED_FIELDS = {"site", "title", "url"}

# Preferred smoke-test queries per site. Each entry is tried in order.
SMOKE_TESTS = [
    # (site_key, [kwargs, ...], description)
    (
        "devoirat",
        [
            {"level": "1ere-annee", "subject": "maths", "doc_type": "devoir", "trimester": "1er"},
            {"level": "bac", "subject": "maths", "doc_type": "devoir", "trimester": "1er"},
            {"level": "1ere-annee", "subject": "physique", "doc_type": "devoir", "trimester": "1er"},
        ],
        "devoirat.net",
    ),
    (
        "devoir_tn",
        [
            {"level": "primaire", "subject": "maths", "doc_type": "devoir"},
            {"level": "7eme", "subject": "maths", "doc_type": "devoir"},
            {"level": "bac", "subject": "maths", "doc_type": "devoir"},
        ],
        "devoir.tn",
    ),
    (
        "tunisiecollege",
        [
            {"level": "7eme", "subject": "maths", "doc_type": "devoir", "trimester": "1er"},
            {"level": "9eme", "subject": "physique", "doc_type": "devoir", "trimester": "2eme"},
        ],
        "tunisiecollege.net",
    ),
    (
        "reviserbac",
        [
            {"level": "bac", "subject": "maths"},
            {"level": "bac", "subject": "physique"},
        ],
        "reviserbac.tn",
    ),
    (
        "tunitests",
        [
            {"level": "6eme-annee-primaire", "subject": "maths", "doc_type": "devoir"},
            {"level": "6eme-annee-primaire", "subject": "arabe", "doc_type": "devoir"},
            {"level": "9eme", "subject": "maths", "doc_type": "devoir"},
        ],
        "tunitests.tn",
    ),
    (
        "bacweb",
        [
            {"level": "bac", "subject": "maths"},
            {"level": "bac", "subject": "physique"},
            {"level": "bac", "subject": "svt"},
        ],
        "bacweb.tn",
    ),
    (
        "devoirplus",
        [
            {"level": "7eme", "subject": "physique", "doc_type": "devoir"},
            {"level": "8eme", "subject": "maths", "doc_type": "devoir"},
            {"level": "9eme", "subject": "svt", "doc_type": "devoir"},
            {"level": "bac", "subject": "maths", "doc_type": "devoir"},
        ],
        "devoirplus.tn",
    ),
]


def _check_result(tools: Tools, result: dict) -> list:
    """Return a list of structural problems for a single result dict."""
    problems = []
    missing = REQUIRED_FIELDS - result.keys()
    if missing:
        problems.append(f"missing fields: {sorted(missing)}")
        return problems

    url = result.get("url", "")
    if not url:
        problems.append("empty url")
    elif not url.startswith(("http://", "https://")):
        problems.append(f"non-absolute url: {url}")
    elif not tools._is_direct_download_url(url):
        problems.append(f"non-direct download url: {url}")
    return problems


async def _try_combination(tools: Tools, site_key: str, kwargs: dict):
    """Run one search combination and return (results, errors)."""
    method = getattr(tools, f"_search_{site_key}")
    return await asyncio.wait_for(
        asyncio.to_thread(method, **kwargs),
        timeout=60,
    )


async def main() -> int:
    tools = Tools()
    tools.valves.timeout_seconds = 30
    tools.valves.max_results_per_site = 5

    print("=" * 60)
    print("Tunisian Devoirs — end-to-end source smoke test")
    print("=" * 60)

    failures = []
    for site_key, combinations, description in SMOKE_TESTS:
        method = getattr(tools, f"_search_{site_key}", None)
        if method is None:
            failures.append((description, "method not found"))
            print(f"\n[FAIL] {description}: _search_{site_key} missing")
            continue

        results = []
        errors = []
        tried = []
        for kwargs in combinations:
            tried.append(f"{kwargs.get('level')}/{kwargs.get('subject')}")
            try:
                results, errors = await _try_combination(tools, site_key, kwargs)
            except Exception as exc:
                errors.append(f"exception: {exc}")
                results = []
            if results:
                break

        if not results:
            msg = f"no results after trying {', '.join(tried)} (errors: {errors[:3]})"
            failures.append((description, msg))
            print(f"\n[FAIL] {description}: {msg}")
            continue

        problems = []
        for idx, result in enumerate(results):
            result_problems = _check_result(tools, result)
            if result_problems:
                problems.append(f"result[{idx}]: {', '.join(result_problems)}")

        if problems:
            failures.append((description, "; ".join(problems)))
            print(f"\n[FAIL] {description}: {problems[0]}")
            continue

        print(f"\n[PASS] {description}: {len(results)} result(s) (tried {', '.join(tried)})")
        for r in results[:2]:
            print(f"       - {r['title'][:60]!r} -> {r['url'][:80]}")

    print("\n" + "=" * 60)
    if failures:
        print(f"FAILED: {len(failures)}/{len(SMOKE_TESTS)} source(s)")
        for desc, reason in failures:
            print(f"  - {desc}: {reason}")
        return 1

    print(f"ALL {len(SMOKE_TESTS)} SOURCES PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
