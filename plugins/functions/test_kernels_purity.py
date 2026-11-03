"""AC-3 purity gate (issue #244 P1.2).

AST scan of every ``*_kernel.py`` under plugins/functions/: ZERO
``open_webui`` imports and ZERO OWUI dunder parameters. Stdlib + pytest
only — this file must run in any environment.
"""
import ast
from pathlib import Path

import pytest

FUNCTIONS_DIR = Path(__file__).resolve().parent

EXPECTED_KERNELS = {
    "error_handler/error_handler_kernel.py",
    "memory_filter/memory_filter_kernel.py",
    "msa_tunisien_filter/msa_tunisien_filter_kernel.py",
    "tunisian_holiday_filter/tunisian_holiday_filter_kernel.py",
    "vision_router/vision_router_kernel.py",
}

OWUI_DUNDERS = {
    "__user__", "__metadata__", "__event_emitter__", "__event_call__",
    "__request__", "__response__", "__id__", "__task__",
}


def _kernel_files():
    return sorted(p for p in FUNCTIONS_DIR.glob("*/*_kernel.py") if p.is_file())


def _imported_module_roots(tree):
    roots = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots += [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module:
                roots.append(module.split(".")[0])
    return roots


def _function_param_names(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = node.args
            all_args = (
                list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs)
                + ([args.vararg] if args.vararg else [])
                + ([args.kwarg] if args.kwarg else [])
            )
            for arg in all_args:
                yield node.name, arg.arg


def test_all_five_kernels_present():
    found = {str(p.relative_to(FUNCTIONS_DIR)) for p in _kernel_files()}
    missing = EXPECTED_KERNELS - found
    assert not missing, f"missing kernel modules: {sorted(missing)}"


@pytest.mark.parametrize("path", _kernel_files(), ids=lambda p: p.name)
def test_kernel_has_no_open_webui_imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    roots = _imported_module_roots(tree)
    assert "open_webui" not in roots, f"{path.name} imports open_webui: {roots}"


@pytest.mark.parametrize("path", _kernel_files(), ids=lambda p: p.name)
def test_kernel_has_no_owui_dunder_params(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    offenders = [
        f"{func}({arg})" for func, arg in _function_param_names(tree)
        if arg in OWUI_DUNDERS
    ]
    assert offenders == [], f"{path.name} has OWUI dunder params: {offenders}"
