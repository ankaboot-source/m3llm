"""Kernel-inlining tests for scripts/sync_plugins.py (issue #244 follow-up).

OWUI prod executes ONE content blob per function and has no ``*_kernel.py``
on disk, so ``discover_plugins`` must upload SELF-CONTAINED content for
every kernelized function: shell frontmatter stays the FIRST docstring, the
kernel's top-level code follows (kernel module docstring dropped), and the
shell remainder closes the file with the sys.path shim and the kernel import
surgically removed. Non-kernelized plugins (every tools entry) must keep
byte-identical content. Discovery only reads files — no network.
"""
import ast
import os
import sys
from datetime import date

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
for _p in (_HERE, _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest

from scripts import sync_plugins

PLUGINS_DIR = os.path.join(_ROOT, "plugins")
FUNCTIONS_DIR = os.path.join(PLUGINS_DIR, "functions")

KERNELIZED = [
    "error_handler",
    "memory_filter",
    "msa_tunisien_filter",
    "tunisian_holiday_filter",
    "vision_router",
]

# Top-level classes each shell must expose after synthesis.
EXPECTED_CLASSES = {
    "error_handler": ("Filter", "Inlet"),
    "memory_filter": ("Filter", "Valves", "OWUIMemoryStore"),
    "msa_tunisien_filter": ("Filter",),
    "tunisian_holiday_filter": ("Filter", "Valves"),
    "vision_router": ("Filter",),
}

# Underscore alias -> public kernel name; identity must hold in the shared
# namespace. tunisian_holiday_filter has NO module-level alias (its shell
# re-exports public kernel names only) — the __all__ completeness check in
# test_synth_exec_public_api_alias_and_behavior covers it instead.
ALIAS_PAIRS = {
    "error_handler": ("_is_rate_limit_error", "is_rate_limit_error"),
    "memory_filter": ("_resolve_litellm_key", "resolve_litellm_key"),
    "msa_tunisien_filter": ("_has_arabic", "has_arabic"),
    "vision_router": ("_has_image_content", "has_image_content"),
}


@pytest.fixture(scope="module")
def discovered():
    """One discovery pass over the real plugins/ tree (file reads only)."""
    return {p["id"]: p for p in sync_plugins.discover_plugins(PLUGINS_DIR)}


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _shell_text(name):
    return _read(os.path.join(FUNCTIONS_DIR, name, f"{name}.py"))


def _exec_synth(name, content):
    """Exec synthesized content the way OWUI loads a function blob: fresh
    namespace with __name__/__file__, kernel file absent from sys.path.
    pydantic/hijridate are real (installed); open_webui and aladhan are
    NOT stubbed — every shell wraps those imports in try/except ImportError
    fallbacks, mirroring this repo's test environment.
    """
    ns = {
        "__name__": f"synth_{name}",
        "__file__": os.path.join(FUNCTIONS_DIR, name, f"{name}.py"),
    }
    exec(compile(content, f"<synth:{name}>", "exec"), ns)  # noqa: S102
    return ns


def _spotcheck(name, ns):
    if name == "error_handler":
        assert ns["is_rate_limit_error"]("Error 429: Rate limit exceeded") is True
        assert ns["is_rate_limit_error"]("all good") is False
    elif name == "memory_filter":
        turns = [{"role": "user"}, {"role": "assistant"}, {"role": "user"}]
        assert ns["count_user_turns"](turns) == 2
    elif name == "msa_tunisien_filter":
        assert ns["replace_exact_words"]("أين") == "وين"
    elif name == "tunisian_holiday_filter":
        # 2024-04-10 == 1 Shawwal 1445 (Eid al-Fitr), pinned in the kernel tests
        assert ns["get_hijri_date"](date(2024, 4, 10)) == (10, 1)
    elif name == "vision_router":
        with_image = [
            {"content": [{"type": "image_url", "image_url": {"url": "data:x"}}]}
        ]
        assert ns["has_image_content"](with_image) is True
        assert ns["has_image_content"]([{"content": "plain"}]) is False


@pytest.mark.parametrize("name", KERNELIZED)
def test_kernelized_content_is_self_contained(discovered, name):
    plugin = discovered[name]
    content = plugin["content"]
    assert os.path.isfile(
        os.path.join(FUNCTIONS_DIR, name, f"{name}_kernel.py")
    ), f"{name}: expected adjacent kernel file"
    assert content != _shell_text(name)  # inlining actually happened
    assert "_KERNEL_DIR" not in content  # sys.path bootstrap removed
    assert f"from {name}_kernel import" not in content  # kernel import removed


@pytest.mark.parametrize("name", KERNELIZED)
def test_synth_compiles_with_shell_frontmatter_first(discovered, name):
    content = discovered[name]["content"]
    tree = ast.parse(content)
    compile(content, f"<synth:{name}>", "exec")
    # title/description unchanged vs the shell file on disk
    assert (
        sync_plugins.parse_frontmatter(content)
        == sync_plugins.parse_frontmatter(_shell_text(name))
    )
    assert sync_plugins.parse_frontmatter(content)[0]  # title non-empty
    # the shell frontmatter is the ONLY top-level string expr: the kernel's
    # module docstring was dropped, not left dangling as a second docstring
    doc = ast.get_docstring(tree)
    assert doc is not None
    # first docstring is EXACTLY the shell's frontmatter (format-agnostic:
    # some shells use "title:", others a first-line title fallback)
    assert doc == ast.get_docstring(ast.parse(_shell_text(name)))
    stray = [
        node
        for node in tree.body
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    ]
    assert len(stray) == 1
    assert tree.body[0] is stray[0]


@pytest.mark.parametrize("name", KERNELIZED)
def test_synth_exec_public_api_alias_and_behavior(discovered, name):
    ns = _exec_synth(name, discovered[name]["content"])
    for cls in EXPECTED_CLASSES[name]:
        assert isinstance(ns.get(cls), type), f"{name}: missing class {cls}"
    if name in ALIAS_PAIRS:
        alias, public = ALIAS_PAIRS[name]
        assert ns[alias] is ns[public], f"{name}: alias {alias} broken"
    if "__all__" in ns:
        # every re-exported name resolves in the shared namespace (this is
        # also the alias-equivalent check for tunisian_holiday_filter)
        missing = [n for n in ns["__all__"] if n not in ns]
        assert not missing, f"{name}: __all__ names missing: {missing}"
    _spotcheck(name, ns)


def test_inline_composition_order_and_alias_resolution():
    """Micro-pair pinning the composition contract: frontmatter first,
    kernel body second (docstring dropped, attached shim comment absorbed),
    shell remainder third (aliases resolve against kernel names)."""
    shell = (
        '"""\ntitle: Demo\ndescription: demo plugin\n"""\n'
        "\nimport os\n"
        "\n# shim comment line\n"
        "_KERNEL_DIR = os.path.dirname(os.path.abspath(__file__))\n"
        "if _KERNEL_DIR not in _sys_path:\n"
        "    _sys_path.insert(0, _KERNEL_DIR)\n"
        "\nfrom demo_kernel import helper\n"
        "\n_helper = helper\n"
        "\n\nclass Filter:\n    pass\n"
    )
    kernel = '"""Demo kernel docstring."""\n\n\ndef helper():\n    return 42\n'
    synth = sync_plugins.inline_kernel_content(shell, kernel, "demo_kernel")
    assert synth.startswith('"""\ntitle: Demo')
    assert "Demo kernel docstring" not in synth
    assert "_KERNEL_DIR" not in synth
    assert "shim comment line" not in synth
    assert "from demo_kernel import" not in synth
    assert "def helper" in synth
    assert (
        synth.index("title: Demo")
        < synth.index("def helper")
        < synth.index("_helper = helper")
    )
    assert sync_plugins.parse_frontmatter(synth) == ("Demo", "demo plugin")
    ns = {"__name__": "demo", "__file__": "demo.py"}
    exec(compile(synth, "<demo>", "exec"), ns)  # noqa: S102
    assert ns["_helper"]() == 42
    assert isinstance(ns["Filter"], type)


def test_inline_fails_loudly_without_shim():
    shell = '"""\ntitle: T\ndescription: D\n"""\nimport os\n'
    kernel = '"""K doc."""\nX = 1\n'
    with pytest.raises(ValueError, match="no kernel-import shim"):
        sync_plugins.inline_kernel_content(shell, kernel, "x_kernel")


def test_inline_fails_loudly_without_frontmatter():
    shell = "import os\n"
    kernel = '"""K doc."""\nX = 1\n'
    with pytest.raises(ValueError, match="frontmatter docstring"):
        sync_plugins.inline_kernel_content(shell, kernel, "x_kernel")


def test_non_kernelized_content_byte_identical(discovered):
    checked = 0
    for pid, plugin in discovered.items():
        kernel = os.path.join(
            os.path.dirname(plugin["file_path"]), f"{pid}_kernel.py"
        )
        if os.path.isfile(kernel):
            continue
        assert plugin["content"] == _read(plugin["file_path"]), pid
        checked += 1
    assert checked >= 19  # every tools entry, at minimum


def test_tools_category_present_and_untouched(discovered):
    tools = [p for p in discovered.values() if p["category"] == "tools"]
    assert tools, "expected tools entries from plugins/tools"
    for plugin in tools:
        assert plugin["content"] == _read(plugin["file_path"]), plugin["id"]
