"""B2.0 architecture import-boundary, cycle, and public-export guard tests.

Pure stdlib AST checks — zero extra dependencies. Enforces D.5 unidirectional
layering (including apps.application and apps.api anti-bypass rules) and proves
each prohibition via deliberate synthetic violation tests.
"""

from __future__ import annotations

import ast
import pathlib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
SCAN_ROOTS = ("core", "database", "apps", "infrastructure")

# Prohibited import prefixes per package prefix (all matching rules apply).
FORBIDDEN_IMPORTS: dict[str, tuple[str, ...]] = {
    "core.domain": (
        "apps",
        "database",
        "infrastructure",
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
        "infrastructure",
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
        "infrastructure",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "MetaTrader5",
        "src",
    ),
    "core.broker": (
        "apps",
        "database",
        "infrastructure",
        "core.risk._testing",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "MetaTrader5",
        "src",
    ),
    "core.security": (
        "apps",
        "database",
        "infrastructure",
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
        "infrastructure",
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
        "infrastructure",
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
    "infrastructure": (
        "apps.api",
        "fastapi",
        "MetaTrader5",
        "core.risk._testing",
        "src",
    ),
    # Application layer must depend on ports/protocols, never concrete DB/infra.
    "apps.application": (
        "apps.api",
        "database",
        "infrastructure",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "MetaTrader5",
        "core.risk._testing",
        "src",
    ),
    # API layer must not bypass apps.application into DB/infra/risk/financial.
    "apps.api": (
        "database",
        "infrastructure",
        "core.risk",
        "core.financial",
        "core.risk._testing",
        "sqlalchemy",
        "alembic",
        "MetaTrader5",
        "src",
    ),
}

# Frozen Phase 1 Batch 1 composition-root exceptions in apps.api.main only
# (exact from-import module + symbol allowlist; scheduled for B2.4 extraction
# behind apps.application without modifying accepted Batch 1 runtime code).
PHASE1_COMPOSITION_ROOT_EXCEPTIONS: dict[tuple[str, str], frozenset[str]] = {
    ("apps.api.main", "database.session"): frozenset(
        {"build_engine", "check_database_health"}
    ),
    ("apps.api.main", "sqlalchemy"): frozenset({"Engine"}),
    ("apps.api.main", "core.risk.policy"): frozenset(
        {"get_production_policy_guard"}
    ),
    ("apps.api.main", "core.financial.decimal_math"): frozenset(
        {"format_utc_rfc3339"}
    ),
}

# Production modules forbidden from importing test-only risk policy overrides.
NO_TESTING_OVERRIDE_PREFIXES: tuple[str, ...] = (
    "core.domain",
    "core.financial",
    "core.broker",
    "core.security",
    "core.config",
    "core.logging",
    "database",
    "infrastructure",
    "apps",
)


def _module_name_from_path(rel_path: pathlib.Path) -> str:
    parts = list(rel_path.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _matches_prefix(target: str, prefix: str) -> bool:
    return target == prefix or target.startswith(prefix + ".")


def _extract_import_refs(
    source: str,
    filename: str,
    current_module: str,
) -> list[tuple[str, str | None]]:
    """Return (resolved_module, imported_symbol_or_none) pairs via AST."""
    tree = ast.parse(source, filename=filename)
    refs: list[tuple[str, str | None]] = []
    if filename.endswith("__init__.py"):
        package_parts = current_module.split(".")
    else:
        package_parts = current_module.split(".")[:-1]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                refs.append((alias.name, None))
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                base_len = max(0, len(package_parts) - (node.level - 1))
                base = package_parts[:base_len]
                mod = ".".join(base + ([node.module] if node.module else []))
            else:
                mod = node.module or ""
            for alias in node.names:
                sym = None if alias.name == "*" else alias.name
                refs.append((mod, sym))
    return refs


def _ref_targets(mod: str, sym: str | None) -> tuple[str, ...]:
    if mod and sym:
        return (mod, f"{mod}.{sym}")
    if mod:
        return (mod,)
    return (sym,) if sym else ()


def _is_phase1_exception(mod_name: str, imp_mod: str, sym: str | None) -> bool:
    allowed = PHASE1_COMPOSITION_ROOT_EXCEPTIONS.get((mod_name, imp_mod))
    return allowed is not None and sym is not None and sym in allowed


def find_boundary_violations(
    module_sources: dict[str, tuple[str, str]],
) -> list[str]:
    """Return architecture boundary violations for module_sources.

    module_sources maps module_name -> (filename, source_code).
    """
    violations: list[str] = []
    for mod_name, (filename, source) in sorted(module_sources.items()):
        refs = _extract_import_refs(source, filename, mod_name)
        for imp_mod, sym in sorted(set(refs), key=lambda r: (r[0], r[1] or "")):
            display = f"{imp_mod}.{sym}" if imp_mod and sym else (imp_mod or sym or "")
            is_prod_risk_leak = (
                mod_name.startswith("core.risk.")
                and mod_name != "core.risk._testing"
            )
            targets = _ref_targets(imp_mod, sym)
            for target in targets:
                if _matches_prefix(target, "MetaTrader5"):
                    violations.append(
                        f"{mod_name} -> {display} (MT5 forbidden in Batch 1/B2.0)"
                    )
                if is_prod_risk_leak and _matches_prefix(target, "core.risk._testing"):
                    violations.append(
                        f"{mod_name} -> {display} (prod risk module imports _testing)"
                    )
                for prefix in NO_TESTING_OVERRIDE_PREFIXES:
                    if _matches_prefix(mod_name, prefix) and _matches_prefix(
                        target, "core.risk._testing"
                    ):
                        violations.append(
                            f"{mod_name} -> {display} (forbidden _testing import)"
                        )
            if _is_phase1_exception(mod_name, imp_mod, sym):
                continue
            for rule_prefix, forbidden_list in FORBIDDEN_IMPORTS.items():
                if not _matches_prefix(mod_name, rule_prefix):
                    continue
                for forbidden in forbidden_list:
                    if any(_matches_prefix(t, forbidden) for t in targets):
                        violations.append(
                            f"{mod_name} -> {display} (violates {rule_prefix} boundary)"
                        )
    return sorted(set(violations))


def find_import_cycles(
    module_sources: dict[str, tuple[str, str]],
) -> list[list[str]]:
    """Detect directed import cycles among known internal modules."""
    known = set(module_sources)
    graph: dict[str, set[str]] = {}
    for mod_name, (filename, source) in module_sources.items():
        deps: set[str] = set()
        for imp_mod, sym in _extract_import_refs(source, filename, mod_name):
            for candidate in _ref_targets(imp_mod, sym):
                if candidate in known and candidate != mod_name:
                    deps.add(candidate)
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
        self.assertEqual(violations, [], f"Boundary violations: {violations}")

    def test_repo_has_zero_import_cycles(self) -> None:
        modules = _collect_repo_modules()
        cycles = find_import_cycles(modules)
        self.assertEqual(cycles, [], f"Import cycles detected: {cycles}")

    def test_guard_catches_every_layer_prohibition(self) -> None:
        cases: list[tuple[str, str, str, str]] = [
            # core.* boundaries & _testing / MT5 bans
            (
                "core.domain.bad",
                "core/domain/bad.py",
                "from database.models import SystemMeta\n",
                "core.domain.bad -> database.models.SystemMeta",
            ),
            (
                "core.domain.bad_app",
                "core/domain/bad_app.py",
                "import apps.application.service\n",
                "core.domain.bad_app -> apps.application.service",
            ),
            (
                "core.financial.bad",
                "core/financial/bad.py",
                "import sqlalchemy\n",
                "core.financial.bad -> sqlalchemy",
            ),
            (
                "core.risk.bad",
                "core/risk/bad.py",
                "from apps.api import main\n",
                "core.risk.bad -> apps.api.main",
            ),
            (
                "core.risk.bad_infra",
                "core/risk/bad_infra.py",
                "import infrastructure.repo\n",
                "core.risk.bad_infra -> infrastructure.repo",
            ),
            (
                "core.risk.prod_leak",
                "core/risk/prod_leak.py",
                "from core.risk._testing import evaluate_trade_risk_v2_with_policy\n",
                "core.risk.prod_leak -> core.risk._testing",
            ),
            (
                "core.broker.bad_infra",
                "core/broker/bad_infra.py",
                "from infrastructure.mt5 import adapter\n",
                "core.broker.bad_infra -> infrastructure.mt5.adapter",
            ),
            (
                "core.broker.bad_db",
                "core/broker/bad_db.py",
                "import database.session\n",
                "core.broker.bad_db -> database.session",
            ),
            (
                "core.broker.bad_mt5",
                "core/broker/bad_mt5.py",
                "import MetaTrader5\n",
                "core.broker.bad_mt5 -> MetaTrader5",
            ),
            (
                "core.broker.bad_fastapi",
                "core/broker/bad_fastapi.py",
                "from fastapi import APIRouter\n",
                "core.broker.bad_fastapi -> fastapi.APIRouter",
            ),
            (
                "apps.api.mt5_routes",
                "apps/api/mt5_routes.py",
                "from infrastructure.mt5.adapter import MT5ReadOnlyAdapter\n",
                "apps.api.mt5_routes -> infrastructure.mt5.adapter.MT5ReadOnlyAdapter",
            ),
            (
                "core.security.bad",
                "core/security/bad.py",
                "from database.session import build_engine\n",
                "core.security.bad -> database.session.build_engine",
            ),
            (
                "core.config.bad",
                "core/config/bad.py",
                "from core.risk import policy\n",
                "core.config.bad -> core.risk.policy",
            ),
            (
                "core.logging.bad",
                "core/logging/bad.py",
                "from apps.api import main\n",
                "core.logging.bad -> apps.api.main",
            ),
            # database & infrastructure boundaries
            (
                "database.bad",
                "database/bad.py",
                "from apps.api import main\n",
                "database.bad -> apps.api.main",
            ),
            (
                "infrastructure.bad_api",
                "infrastructure/bad_api.py",
                "from apps.api import main\n",
                "infrastructure.bad_api -> apps.api.main",
            ),
            (
                "infrastructure.bad_mt5",
                "infrastructure/bad_mt5.py",
                "import MetaTrader5\n",
                "infrastructure.bad_mt5 -> MetaTrader5",
            ),
            # apps.application must NOT depend on database / infrastructure / web
            (
                "apps.application.bad_db",
                "apps/application/bad_db.py",
                "from database.models import MandateVersion\n",
                "apps.application.bad_db -> database.models.MandateVersion",
            ),
            (
                "apps.application.bad_db_sess",
                "apps/application/bad_db_sess.py",
                "from database.session import build_engine\n",
                "apps.application.bad_db_sess -> database.session.build_engine",
            ),
            (
                "apps.application.bad_infra",
                "apps/application/bad_infra.py",
                "from infrastructure.mt5 import client\n",
                "apps.application.bad_infra -> infrastructure.mt5.client",
            ),
            (
                "apps.application.bad_api",
                "apps/application/bad_api.py",
                "from apps.api import main\n",
                "apps.application.bad_api -> apps.api.main",
            ),
            (
                "apps.application.bad_sa",
                "apps/application/bad_sa.py",
                "from sqlalchemy import select\n",
                "apps.application.bad_sa -> sqlalchemy.select",
            ),
            (
                "apps.application.bad_fastapi",
                "apps/application/bad_fastapi.py",
                "from fastapi import FastAPI\n",
                "apps.application.bad_fastapi -> fastapi.FastAPI",
            ),
            (
                "apps.application.bad_test",
                "apps/application/bad_test.py",
                "from core.risk import _testing\n",
                "apps.application.bad_test -> core.risk._testing",
            ),
            # apps.api must NOT bypass apps.application
            (
                "apps.api.routes",
                "apps/api/routes.py",
                "from database.session import build_engine\n",
                "apps.api.routes -> database.session.build_engine",
            ),
            (
                "apps.api.orders",
                "apps/api/orders.py",
                "from database.models import MandateVersion\n",
                "apps.api.orders -> database.models.MandateVersion",
            ),
            (
                "apps.api.infra_bypass",
                "apps/api/infra_bypass.py",
                "import infrastructure.persistence\n",
                "apps.api.infra_bypass -> infrastructure.persistence",
            ),
            (
                "apps.api.risk_bypass",
                "apps/api/risk_bypass.py",
                "from core.risk.engine import evaluate_trade_risk_v2\n",
                "apps.api.risk_bypass -> core.risk.engine.evaluate_trade_risk_v2",
            ),
            (
                "apps.api.fin_bypass",
                "apps/api/fin_bypass.py",
                "from core.financial.decimal_math import parse_decimal_strict\n",
                "apps.api.fin_bypass -> core.financial.decimal_math.parse_decimal_strict",
            ),
            (
                "apps.api.sa_bypass",
                "apps/api/sa_bypass.py",
                "from sqlalchemy import select\n",
                "apps.api.sa_bypass -> sqlalchemy.select",
            ),
            (
                "apps.api.bad_mt5",
                "apps/api/bad_mt5.py",
                "import MetaTrader5\n",
                "apps.api.bad_mt5 -> MetaTrader5",
            ),
            (
                "apps.api.bad_test",
                "apps/api/bad_test.py",
                "from core.risk import _testing\n",
                "apps.api.bad_test -> core.risk._testing",
            ),
            # Even frozen apps.api.main rejects ANY non-allowlisted import/symbol
            (
                "apps.api.main",
                "apps/api/main.py",
                "from database.models import MandateVersion\n",
                "apps.api.main -> database.models.MandateVersion",
            ),
            (
                "apps.api.main",
                "apps/api/main.py",
                "from database.session import unexpected_fn\n",
                "apps.api.main -> database.session.unexpected_fn",
            ),
            (
                "apps.api.main",
                "apps/api/main.py",
                "import database.session\n",
                "apps.api.main -> database.session",
            ),
            (
                "apps.api.main",
                "apps/api/main.py",
                "from sqlalchemy import select\n",
                "apps.api.main -> sqlalchemy.select",
            ),
            (
                "apps.api.main",
                "apps/api/main.py",
                "from core.risk.engine import evaluate_trade_risk_v2\n",
                "apps.api.main -> core.risk.engine.evaluate_trade_risk_v2",
            ),
            (
                "apps.api.main",
                "apps/api/main.py",
                "import infrastructure.db\n",
                "apps.api.main -> infrastructure.db",
            ),
        ]
        for mod_name, rel_path, source, expected in cases:
            with self.subTest(module=mod_name, expected=expected):
                violations = find_boundary_violations({mod_name: (rel_path, source)})
                self.assertTrue(
                    any(expected in v for v in violations),
                    f"Missing '{expected}' in {violations}",
                )

    def test_guard_catches_deliberate_cycle(self) -> None:
        synthetic = {
            "core.a": ("core/a.py", "import core.b\n"),
            "core.b": ("core/b.py", "import core.a\n"),
        }
        cycles = find_import_cycles(synthetic)
        self.assertGreaterEqual(len(cycles), 1)
        self.assertEqual(cycles[0], ["core.a", "core.b", "core.a"])

    def test_public_exports_exclude_test_overrides_and_internal_helpers(self) -> None:
        packages = (
            "core/domain/__init__.py",
            "core/financial/__init__.py",
            "core/broker/__init__.py",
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
                                val,
                                list,
                                f"{rel_path} __all__ must be a literal list",
                            )
                            exports = [str(item) for item in val]
            if exports is None:
                self.fail(f"{rel_path} must define explicit __all__")
            for sym in exports:
                self.assertFalse(
                    sym.startswith("_"),
                    f"{rel_path}.__all__ leaks private symbol {sym}",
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
