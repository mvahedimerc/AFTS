"""B2.0 architecture import-boundary, cycle, and public-export guard tests.

Pure stdlib AST checks — zero extra dependencies. Includes deliberate synthetic
violations proving the guard actively detects prohibited cross-layer imports.
"""

from __future__ import annotations

import ast
import pathlib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
SCAN_ROOTS = ("core", "database", "apps")

# Prohibited import prefixes per package prefix (longest-match not required; all matching apply).
FORBIDDEN_IMPORTS: dict[str, tuple[str, ...]] = {
    "core.domain": (
        "apps",
        "database",
        "core.financial",
        "core.risk",
        "core.security",
        "core.config",
        "core.logging",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "pydantic",
        "MetaTrader5",
        "src",
    ),
    "core.financial": (
        "apps",
        "database",
        "core.risk",
        "core.security",
        "core.config",
        "core.logging",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "pydantic",
        "MetaTrader5",
        "src",
    ),
    "core.risk": (
        "apps",
        "database",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "MetaTrader5",
        "src",
    ),
    "core.security": (
        "apps",
        "database",
        "core.risk",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "MetaTrader5",
        "src",
    ),
    "core.config": (
        "apps",
        "database",
        "core.risk",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "MetaTrader5",
        "src",
    ),
    "core.logging": (
        "apps",
        "database",
        "core.risk",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "MetaTrader5",
        "src",
    ),
    "database": (
        "apps",
        "fastapi",
        "MetaTrader5",
        "core.risk._testing",
        "src",
    ),
    "apps.api": (
        "core.risk._testing",
        "MetaTrader5",
        "src",
    ),
}

# Production modules forbidden from importing test-only risk policy overrides.
NO_TESTING_OVERRIDE_PREFIXES = ("core.domain", "core.financial", "core.security", "core.config", "core.logging", "database", "apps")


def _module_name_from_path(rel_path: pathlib.Path) -> str:
    parts = list(rel_path.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _matches_prefix(target: str, prefix: str) -> bool:
    return target == prefix or target.startswith(prefix + ".")


def _extract_imports(source: str, filename: str, current_module: str) -> set[str]:
    tree = ast.parse(source, filename=filename)
    found: set[str] = set()
    package_parts = current_module.split(".") if filename.endswith("__init__.py") else current_module.split(".")[:-1]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                base_len = max(0, len(package_parts) - (node.level - 1))
                base = package_parts[:base_len]
                mod = ".".join(base + ([node.module] if node.module else []))
                if mod:
                    found.add(mod)
                for alias in node.names:
                    if alias.name != "*":
                        candidate = f"{mod}.{alias.name}" if mod else alias.name
                        found.add(candidate)
            elif node.module:
                found.add(node.module)
                for alias in node.names:
                    if alias.name != "*":
                        found.add(f"{node.module}.{alias.name}")
    return found


def find_boundary_violations(module_sources: dict[str, tuple[str, str]]) -> list[str]:
    """Return human-readable architecture boundary violations for module_sources.

    module_sources maps module_name -> (filename, source_code).
    """
    violations: list[str] = []
    for mod_name, (filename, source) in sorted(module_sources.items()):
        imports = _extract_imports(source, filename, mod_name)
        for target in sorted(imports):
            if _matches_prefix(target, "MetaTrader5"):
                violations.append(f"{mod_name} -> {target} (MT5 strictly forbidden in Batch 1/B2.0)")
            if mod_name.startswith("core.risk.") and mod_name != "core.risk._testing" and _matches_prefix(target, "core.risk._testing"):
                violations.append(f"{mod_name} -> {target} (production risk module imports _testing)")
            for prefix in NO_TESTING_OVERRIDE_PREFIXES:
                if _matches_prefix(mod_name, prefix) and _matches_prefix(target, "core.risk._testing"):
                    violations.append(f"{mod_name} -> {target} (forbidden _testing import)")
            for rule_prefix, forbidden_list in FORBIDDEN_IMPORTS.items():
                if _matches_prefix(mod_name, rule_prefix):
                    for forbidden in forbidden_list:
                        if _matches_prefix(target, forbidden):
                            violations.append(f"{mod_name} -> {target} (violates {rule_prefix} boundary)")
    return sorted(set(violations))


def find_import_cycles(module_sources: dict[str, tuple[str, str]]) -> list[list[str]]:
    """Detect directed import cycles among known internal modules."""
    known = set(module_sources)
    graph: dict[str, set[str]] = {}
    for mod_name, (filename, source) in module_sources.items():
        raw_imports = _extract_imports(source, filename, mod_name)
        deps = {imp for imp in raw_imports if imp in known and imp != mod_name}
        graph[mod_name] = deps

    cycles: list[list[str]] = []
    visiting: list[str] = []
    visited: set[str] = set()

    def dfs(node: str) -> None:
        if node in visiting:
            idx = visiting.index(node)
            cycles.append(visiting[idx:] + [node])
            return
        if node in visited:
            return
        visiting.append(node)
        for nxt in sorted(graph.get(node, ())):
            dfs(nxt)
        visiting.pop()
        visited.add(node)

    for node in sorted(known):
        if node not in visited:
            dfs(node)
    return cycles


def _collect_repo_modules() -> dict[str, tuple[str, str]]:
    modules: dict[str, tuple[str, str]] = {}
    for root in SCAN_ROOTS:
        root_dir = REPO_ROOT / root
        if not root_dir.exists():
            continue
        for py_file in sorted(root_dir.rglob("*.py")):
            rel = py_file.relative_to(REPO_ROOT)
            if "migrations" in rel.parts and "versions" in rel.parts:
                continue
            mod_name = _module_name_from_path(rel)
            if mod_name:
                modules[mod_name] = (str(rel), py_file.read_text(encoding="utf-8"))
    return modules


class TestArchitectureBoundaries(unittest.TestCase):
    def test_repo_has_zero_boundary_violations(self) -> None:
        modules = _collect_repo_modules()
        self.assertGreater(len(modules), 10)
        violations = find_boundary_violations(modules)
        self.assertEqual(violations, [], f"Architecture boundary violations: {violations}")

    def test_repo_has_zero_import_cycles(self) -> None:
        modules = _collect_repo_modules()
        cycles = find_import_cycles(modules)
        self.assertEqual(cycles, [], f"Import cycles detected: {cycles}")

    def test_guard_catches_deliberate_violations(self) -> None:
        synthetic = {
            "core.domain.bad": ("core/domain/bad.py", "from database.models import SystemMeta\n"),
            "core.financial.bad": ("core/financial/bad.py", "import sqlalchemy\n"),
            "core.risk.bad": ("core/risk/bad.py", "from apps.api import main\n"),
            "core.risk.prod_leak": (
                "core/risk/prod_leak.py",
                "from core.risk._testing import evaluate_trade_risk_v2_with_policy\n",
            ),
            "apps.api.bad_mt5": ("apps/api/bad_mt5.py", "import MetaTrader5\n"),
            "apps.api.bad_test": ("apps/api/bad_test.py", "from core.risk import _testing\n"),
        }
        violations = find_boundary_violations(synthetic)
        self.assertTrue(any("core.domain.bad -> database.models" in v for v in violations))
        self.assertTrue(any("core.financial.bad -> sqlalchemy" in v for v in violations))
        self.assertTrue(any("core.risk.bad -> apps.api" in v for v in violations))
        self.assertTrue(any("core.risk.prod_leak -> core.risk._testing" in v for v in violations))
        self.assertTrue(any("apps.api.bad_mt5 -> MetaTrader5" in v for v in violations))
        self.assertTrue(any("apps.api.bad_test -> core.risk._testing" in v for v in violations))

    def test_guard_catches_deliberate_cycle(self) -> None:
        synthetic = {
            "core.a": ("core/a.py", "import core.b\n"),
            "core.b": ("core/b.py", "import core.a\n"),
        }
        cycles = find_import_cycles(synthetic)
        self.assertTrue(len(cycles) >= 1)
        self.assertEqual(cycles[0], ["core.a", "core.b", "core.a"])

    def test_public_exports_exclude_test_overrides_and_internal_helpers(self) -> None:
        packages = (
            "core/domain/__init__.py",
            "core/financial/__init__.py",
            "core/risk/__init__.py",
            "core/security/__init__.py",
            "core/config/__init__.py",
            "core/logging/__init__.py",
        )
        extracted: dict[str, list[str]] = {}
        for rel_path in packages:
            src = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
            tree = ast.parse(src, filename=rel_path)
            exports: list[str] | None = None
            imported_names: set[str] = set()
            for node in tree.body:
                if isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        imported_names.add(alias.asname or alias.name)
                elif isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and target.id == "__all__":
                            val = ast.literal_eval(node.value)
                            self.assertIsInstance(
                                val, list, f"{rel_path} __all__ must be a literal list"
                            )
                            exports = [str(item) for item in val]
            if exports is None:
                self.fail(f"{rel_path} must define explicit __all__")
            for sym in exports:
                self.assertFalse(
                    sym.startswith("_"), f"{rel_path}.__all__ leaks private symbol {sym}"
                )
            extracted[rel_path] = exports
            if rel_path == "core/risk/__init__.py":
                self.assertNotIn("evaluate_trade_risk_v2_with_policy", exports)
                self.assertNotIn("build_test_governance_policy", exports)
                self.assertNotIn("evaluate_trade_risk_v2_with_policy", imported_names)
                self.assertNotIn("build_test_governance_policy", imported_names)
        self.assertEqual(len(extracted), len(packages))


if __name__ == "__main__":
    unittest.main()
