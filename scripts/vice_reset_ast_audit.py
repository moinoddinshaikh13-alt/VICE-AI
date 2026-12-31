#!/usr/bin/env python3
"""Read-only VICE RESET repository audit.

Produces a deterministic JSON report for Python import edges, dynamic import
sites, process/worker boundaries, config-key references, test inventory and
dependency-manifest parity. It never imports application modules or changes
runtime data.
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import tomllib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {".git", ".venv", "venv", "__pycache__", "build", "dist"}
PRODUCTION_ROOTS = ("vice",)
ENTRY_FILES = ("main.py", "launch_vice.py", "scheduler_worker.py")
CONFIG_NAMES = {"cfg", "config", "settings", "self.config", "self._config", "self.cfg", "self.settings", "self._settings", "live_config"}
DYNAMIC_IMPORTS = {"__import__", "import_module", "run_module", "exec_module", "spec_from_file_location", "module_from_spec"}
PROCESS_CALLS = {"run", "Popen", "call", "check_call", "check_output", "startfile", "Process", "QProcess"}
TEST_WORKFLOW_FILES = {
    ".github/workflows/fast-validation.yml": "full unittest discovery + compileall; separate real Sherpa wake-word smoke",
    ".github/workflows/validation.yml": "full unittest discovery on Linux/Windows Python matrix; compileall; Windows security; Android Gradle tests; package smoke",
    ".github/workflows/vice-v10-ui.yml": "dedicated v10 UI/voice/wake-word validation and package workflow",
}

def py_files():
    result = []
    for base in (ROOT / "vice", ROOT / "tests"):
        if base.exists():
            result.extend(p for p in base.rglob("*.py") if not any(x in EXCLUDED for x in p.parts))
    result.extend(p for p in ROOT.glob("*.py") if p.is_file())
    scripts = ROOT / "scripts"
    if scripts.exists(): result.extend(p for p in scripts.rglob("*.py") if not any(x in EXCLUDED for x in p.parts))
    return sorted(set(result))

def module_name(path):
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)

def resolve_relative(node, current_module, is_package):
    if not node.level:
        return node.module or ""
    base = current_module.split(".") if is_package else current_module.split(".")[:-1]
    remove = node.level - 1
    if remove > len(base):
        return ""
    if remove:
        base = base[:-remove]
    if node.module:
        base.extend(node.module.split("."))
    return ".".join(x for x in base if x)

def dotted_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = dotted_name(node.value)
        return (prefix + "." if prefix else "") + node.attr
    return ""

def const_str(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None

def config_refs(tree, path):
    reads, writes = set(), set()
    allowed = set(CONFIG_NAMES)
    if path.as_posix().endswith("/vice/config.py"):
        allowed |= {"current", "updates"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and dotted_name(node.value) in allowed:
            key = const_str(node.slice)
            if key:
                (writes if isinstance(node.ctx, ast.Store) else reads).add(key)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in {"get", "pop", "setdefault"} and dotted_name(node.func.value) in allowed and node.args:
                key = const_str(node.args[0])
                if key:
                    if node.func.attr == "get": reads.add(key)
                    else: writes.add(key)
            if node.func.attr == "update" and dotted_name(node.func.value) in allowed and node.args and isinstance(node.args[0], ast.Dict):
                for k in node.args[0].keys:
                    if const_str(k): writes.add(const_str(k))
        if isinstance(node, ast.Call) and dotted_name(node.func).endswith("save_config_updates") and node.args and isinstance(node.args[0], ast.Dict):
            for k in node.args[0].keys:
                if const_str(k): writes.add(const_str(k))
    return reads, writes

def main():
    files = py_files()
    modules = {module_name(p): p for p in files if p.is_relative_to(ROOT / "vice")}
    module_set = set(modules)
    import_edges, unresolved_relative, dynamic_sites, process_sites = [], [], [], []
    config_reads, config_writes = {}, {}
    example_path = ROOT / "config.example.json"
    example = json.loads(example_path.read_text(encoding="utf-8")) if example_path.exists() else {}
    example_keys = set(example)
    config_literal_occurrences = {key: [] for key in example_keys}
    syntax_errors = []
    test_files = [p for p in files if "tests" in p.parts]
    test_inventory = []
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        source = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source, filename=rel)
        except SyntaxError as exc:
            syntax_errors.append({"file": rel, "line": exc.lineno, "error": exc.msg})
            continue
        if "tests" in path.parts:
            test_inventory.append({
                "file": rel,
                "test_classes": [n.name for n in tree.body if isinstance(n, ast.ClassDef) and any(isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name.startswith("test_") for m in n.body)],
                "test_methods": sum(1 for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")),
            })
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in example_keys:
                source_line = source.splitlines()[node.lineno - 1].strip() if node.lineno and node.lineno <= len(source.splitlines()) else ""
                config_literal_occurrences[node.value].append({"file": rel, "line": node.lineno, "source": source_line[:240]})
        reads, writes = config_refs(tree, path)
        for key in reads: config_reads.setdefault(key, []).append(rel)
        for key in writes: config_writes.setdefault(key, []).append(rel)
        current = module_name(path) if path.is_relative_to(ROOT / "vice") else ""
        is_package = path.name == "__init__.py"
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name
                    if root in module_set or any(m.startswith(root + ".") for m in module_set):
                        import_edges.append({"from": rel, "to": root, "kind": "absolute", "line": node.lineno})
            elif isinstance(node, ast.ImportFrom):
                target = resolve_relative(node, current, is_package) if node.level else (node.module or "")
                if node.level:
                    found = target in module_set or any(m.startswith(target + ".") for m in module_set)
                    if not found:
                        unresolved_relative.append({"from": rel, "target": target, "line": node.lineno})
                    else:
                        import_edges.append({"from": rel, "to": target, "kind": "relative", "line": node.lineno})
                elif target in module_set or any(m.startswith(target + ".") for m in module_set):
                    import_edges.append({"from": rel, "to": target, "kind": "absolute-from", "line": node.lineno})
            elif isinstance(node, ast.Call):
                name = dotted_name(node.func)
                leaf = name.rsplit(".", 1)[-1]
                if leaf in DYNAMIC_IMPORTS or name.endswith("entry_points") or name.endswith("iter_entry_points") or name.endswith("find_spec"):
                    literal_target = const_str(node.args[0]) if node.args else None
                    classification = "literal-name import/discovery" if leaf == "__import__" and literal_target else ("dynamic loader/discovery" if leaf != "__import__" else "computed-name import")
                    dynamic_sites.append({"file": rel, "line": node.lineno, "call": name, "classification": classification, "args": [ast.unparse(a)[:180] for a in node.args[:2]]})
                if leaf in PROCESS_CALLS and (name.startswith(("subprocess.", "os.", "multiprocessing.", "concurrent.", "QProcess")) or leaf in {"Process", "QProcess"}):
                    process_sites.append({"file": rel, "line": node.lineno, "call": name, "args": [ast.unparse(a)[:220] for a in node.args[:3]]})
    all_config_keys = example_keys | set(config_reads) | set(config_writes)
    manifests = sorted(p.name for p in ROOT.glob("*requirements*.txt"))
    package_script = ROOT / "package_release.py"
    package_constants = {}
    if package_script.exists():
        package_tree = ast.parse(package_script.read_text(encoding="utf-8"), filename="package_release.py")
        for node in package_tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in {"REQUIRED", "EXCLUDED_DIRS", "EXCLUDED_NAMES", "EXCLUDED_SUFFIXES"}:
                        try: package_constants[target.id] = ast.literal_eval(node.value)
                        except (ValueError, TypeError): pass
    try:
        tracked_like = set(subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split(chr(0))) - {""}
    except (OSError, subprocess.SubprocessError):
        tracked_like = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and not any(part in EXCLUDED for part in p.relative_to(ROOT).parts)}
    required_paths = set(package_constants.get("REQUIRED", set()))
    release_manifest = {}
    manifest_path = ROOT / "VICE_RELEASE_MANIFEST.json"
    if manifest_path.exists():
        try: release_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError): release_manifest = {}
    manifest_paths = set((release_manifest.get("files") or {}).keys())
    pyproject_text = (ROOT / "pyproject.toml").read_text(encoding="utf-8") if (ROOT / "pyproject.toml").exists() else ""
    pyproject_data = tomllib.loads(pyproject_text) if pyproject_text else {}
    req_test = (ROOT / "requirements-test.txt").read_text(encoding="utf-8").splitlines() if (ROOT / "requirements-test.txt").exists() else []
    test_extra_values = pyproject_data.get("project", {}).get("optional-dependencies", {}).get("tests", [])
    req_names = {re.split(r'[<=>\[]', line.strip().lower(), 1)[0].replace("_", "-") for line in req_test if line.strip() and not line.lstrip().startswith("#")}
    extra_names = {re.split(r'[<=>\[]', value.strip().lower(), 1)[0].replace("_", "-") for value in test_extra_values}
    workflow_map = []
    for name, purpose in TEST_WORKFLOW_FILES.items():
        p = ROOT / name
        if p.exists():
            text = p.read_text(encoding="utf-8")
            workflow_map.append({"workflow": name, "purpose": purpose, "runs_unittest_discovery": "unittest.defaultTestLoader.discover('tests')" in text, "compiles_tests": "compileall" in text})
    report = {
        "audit": "VICE RESET read-only AST audit",
        "python_file_count": len(files),
        "vice_module_count": len(modules),
        "test_file_count": len(test_files),
        "syntax_errors": syntax_errors,
        "internal_import_edge_count": len(import_edges),
        "internal_import_edges": import_edges,
        "unresolved_relative_imports": unresolved_relative,
        "dynamic_import_and_plugin_sites": dynamic_sites,
        "process_and_worker_sites": process_sites,
        "config_example_key_count": len(example_keys),
        "config_example_keys": sorted(example_keys),
        "config_literal_occurrences": {k: config_literal_occurrences[k] for k in sorted(config_literal_occurrences)},
        "config_keys_without_python_literal_occurrence": sorted(k for k, values in config_literal_occurrences.items() if not values),
        "observed_config_key_count": len(all_config_keys),
        "observed_config_keys": {k: {"in_example": k in example_keys, "reads": sorted(set(config_reads.get(k, []))), "writes": sorted(set(config_writes.get(k, [])))} for k in sorted(all_config_keys)},
        "requirements_manifests": manifests,
        "requirements_test_only_not_in_pyproject_tests_extra": sorted(req_names - extra_names),
        "pyproject_tests_extra_not_in_requirements_test": sorted(extra_names - req_names),
        "uv_lock_present": (ROOT / "uv.lock").is_file(),
        "test_inventory": sorted(test_inventory, key=lambda item: item["file"]),
        "test_method_count": sum(item["test_methods"] for item in test_inventory),
        "release_package": {
            "required_path_count": len(required_paths),
            "required_paths_missing_from_checkout": sorted(required_paths - tracked_like),
            "committed_manifest_file_count": release_manifest.get("file_count"),
            "committed_manifest_listed_path_count": len(manifest_paths),
            "tracked_like_path_count": len(tracked_like),
            "tracked_paths_missing_from_committed_manifest": sorted(tracked_like - manifest_paths - {"VICE_RELEASE_MANIFEST.json"}),
            "manifest_paths_missing_from_checkout": sorted(manifest_paths - tracked_like),
            "package_builder_exclusion_dirs": sorted(package_constants.get("EXCLUDED_DIRS", set())),
            "package_builder_exclusion_names": sorted(package_constants.get("EXCLUDED_NAMES", set())),
            "package_builder_exclusion_suffixes": sorted(package_constants.get("EXCLUDED_SUFFIXES", set())),
        },
        "workflow_test_map": workflow_map,
        "limitations": [
            "AST records static imports and statically visible call sites; it cannot prove runtime reachability or dynamically constructed targets.",
            "Config access through computed keys, aliases, wrappers, UI-generated dictionaries and external plugins may not be fully attributable.",
            "Process arguments are source expressions, not observed runtime command lines or IPC payloads.",
            "Workflow test mapping reflects workflow definitions, not a particular run's passing result."
        ]
    }
    print(json.dumps(report, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
