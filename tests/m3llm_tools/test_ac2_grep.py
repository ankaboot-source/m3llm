"""AC-2 gate: zero ``open_webui`` references in portable tool plugins.

Runs the exact grep from the plan via subprocess:

    grep -r "open_webui" plugins/tools/ --include="*.py" | grep -v sub_agent
    → zero hits

``sub_agent`` is NEVER ported (Global Constraints) and keeps its OWUI imports;
every other tool under ``plugins/tools/`` must be import-clean. The three
``required_open_webui_version:`` frontmatter lines (openstreetmap,
football_tunisia, visuals_core) were optional metadata — OWUI's
parse_frontmatter only reads title/description — and are removed.
"""

import shutil
import subprocess

import pytest

grep = pytest.mark.skipif(
    shutil.which("grep") is None, reason="grep not available"
)


def _grep(pattern: str, *extra: str) -> list[str]:
    proc = subprocess.run(
        ["grep", "-rn", pattern, *extra, "plugins/tools/"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode in (0, 1), proc.stderr  # 1 = no match, >1 = error
    return [line for line in proc.stdout.splitlines() if line.strip()]


@grep
def test_ac2_no_open_webui_in_plugins_tools(repo_root, monkeypatch):
    monkeypatch.chdir(repo_root)
    hits = _grep("open_webui", "--include=*.py")
    portable = [h for h in hits if "sub_agent" not in h]
    assert portable == [], f"open_webui references found: {portable}"


@grep
def test_ac2_no_required_open_webui_version_frontmatter(repo_root, monkeypatch):
    monkeypatch.chdir(repo_root)
    # sub_agent is NEVER ported and stays OWUI-native (Global Constraints) —
    # it is outside the AC-2 scope, exactly like the plan's `grep -v sub_agent`.
    hits = [h for h in _grep("required_open_webui_version") if "sub_agent" not in h]
    assert hits == [], f"frontmatter lines still present: {hits}"


def test_ac2_pure_python_scan_agrees(repo_root):
    """Same guarantee without the grep binary (portable CI fallback): scan
    every plugins/tools/**/*.py except sub_agent for 'open_webui'."""
    offenders = []
    for path in sorted((repo_root / "plugins" / "tools").rglob("*.py")):
        if "sub_agent" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "open_webui" in text:
            offenders.append(str(path.relative_to(repo_root)))
    assert offenders == []
