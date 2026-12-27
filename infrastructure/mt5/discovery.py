"""P2-B deterministic Windows & MT5 runtime discovery (strictly READ-ONLY).

Never stores or emits passwords, never invokes auto-login or CLI credentials,
and never hardcodes machine-specific user paths. Probes the optional MetaTrader5
package lazily via importlib so non-Windows environments remain import-clean.
"""

from __future__ import annotations

import importlib
import importlib.metadata
import pathlib
import platform
import struct
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from core.broker.models import (
    DataSourceStatus,
    ReadinessState,
    safety_invariants_dict,
)


@dataclass(frozen=True, slots=True)
class RuntimeDiscoveryReport:
    """Deterministic snapshot of host OS, Python, and MT5 runtime availability."""

    os_name: str
    os_release: str
    os_architecture: str
    is_windows: bool
    python_version: str
    python_architecture_bits: int
    terminal_path_configured: str | None
    terminal_binary_exists: bool
    data_dir_configured: str | None
    data_dir_exists: bool
    terminal_process_running: bool | None
    mt5_package_installed: bool
    mt5_package_version: str | None
    mt5_initialized: bool
    terminal_connected: bool | None
    terminal_build: int | None
    account_login_observed: str | None
    broker_server_observed: str | None
    broker_company_observed: str | None
    readiness_state: ReadinessState
    source_status: DataSourceStatus
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "os_name": self.os_name,
            "os_release": self.os_release,
            "os_architecture": self.os_architecture,
            "is_windows": self.is_windows,
            "python_version": self.python_version,
            "python_architecture_bits": self.python_architecture_bits,
            "terminal_path_configured": self.terminal_path_configured,
            "terminal_binary_exists": self.terminal_binary_exists,
            "data_dir_configured": self.data_dir_configured,
            "data_dir_exists": self.data_dir_exists,
            "terminal_process_running": self.terminal_process_running,
            "mt5_package_installed": self.mt5_package_installed,
            "mt5_package_version": self.mt5_package_version,
            "mt5_initialized": self.mt5_initialized,
            "terminal_connected": self.terminal_connected,
            "terminal_build": self.terminal_build,
            "account_login_observed": _mask_login(self.account_login_observed),
            "broker_server_observed": self.broker_server_observed,
            "broker_company_observed": self.broker_company_observed,
            "readiness_state": self.readiness_state.value,
            "source_status": self.source_status.value,
            "detail": self.detail,
            **safety_invariants_dict(),
        }


def _mask_login(login: str | None) -> str | None:
    if not login:
        return None
    if login.startswith("***"):
        return login
    if len(login) <= 3:
        return "***"
    return f"***{login[-3:]}"


def _safe_load_mt5(
    module_loader: Callable[[], Any] | None,
) -> tuple[Any | None, str | None]:
    if module_loader is not None:
        mod = module_loader()
        ver = getattr(mod, "__version__", None)
        return mod, str(ver) if ver is not None else None
    try:
        mod = importlib.import_module("MetaTrader5")
    except ModuleNotFoundError:
        return None, None
    try:
        pkg_ver: str | None = importlib.metadata.version("MetaTrader5")
    except importlib.metadata.PackageNotFoundError:
        raw_ver = getattr(mod, "__version__", None)
        pkg_ver = str(raw_ver) if raw_ver is not None else None
    return mod, pkg_ver


def _clean_path(raw_path: str | None) -> tuple[str | None, bool]:
    if raw_path is None:
        return None, False
    text = raw_path.strip()
    if not text:
        return None, False
    candidate = pathlib.Path(text)
    return str(candidate), candidate.exists()


def discover_mt5_runtime(
    *,
    terminal_path: str | None = None,
    data_dir: str | None = None,
    mt5_loader: Callable[[], Any] | None = None,
    process_probe: Callable[[], bool | None] | None = None,
    is_windows_override: bool | None = None,
) -> RuntimeDiscoveryReport:
    """Inspect OS, Python, terminal path, and MT5 package without secrets/login."""
    os_name = platform.system()
    os_release = platform.release()
    os_arch = platform.machine()
    is_windows = (sys.platform == "win32") if is_windows_override is None else (
        is_windows_override
    )
    py_ver = platform.python_version()
    py_bits = struct.calcsize("P") * 8

    cfg_term, term_exists = _clean_path(terminal_path)
    cfg_data, data_exists = _clean_path(data_dir)
    proc_running = process_probe() if process_probe is not None else None

    if not is_windows and mt5_loader is None:
        return RuntimeDiscoveryReport(
            os_name=os_name,
            os_release=os_release,
            os_architecture=os_arch,
            is_windows=False,
            python_version=py_ver,
            python_architecture_bits=py_bits,
            terminal_path_configured=cfg_term,
            terminal_binary_exists=term_exists,
            data_dir_configured=cfg_data,
            data_dir_exists=data_exists,
            terminal_process_running=proc_running,
            mt5_package_installed=False,
            mt5_package_version=None,
            mt5_initialized=False,
            terminal_connected=None,
            terminal_build=None,
            account_login_observed=None,
            broker_server_observed=None,
            broker_company_observed=None,
            readiness_state=ReadinessState.TERMINAL_NOT_FOUND,
            source_status=DataSourceStatus.NOT_AVAILABLE,
            detail="Non-Windows host: real MT5 terminal runtime is unavailable.",
        )

    mt5_mod, mt5_ver = _safe_load_mt5(mt5_loader)
    if mt5_mod is None:
        state = (
            ReadinessState.TERMINAL_NOT_FOUND
            if cfg_term and not term_exists
            else ReadinessState.NOT_CONFIGURED
        )
        return RuntimeDiscoveryReport(
            os_name=os_name,
            os_release=os_release,
            os_architecture=os_arch,
            is_windows=is_windows,
            python_version=py_ver,
            python_architecture_bits=py_bits,
            terminal_path_configured=cfg_term,
            terminal_binary_exists=term_exists,
            data_dir_configured=cfg_data,
            data_dir_exists=data_exists,
            terminal_process_running=proc_running,
            mt5_package_installed=False,
            mt5_package_version=None,
            mt5_initialized=False,
            terminal_connected=None,
            terminal_build=None,
            account_login_observed=None,
            broker_server_observed=None,
            broker_company_observed=None,
            readiness_state=state,
            source_status=DataSourceStatus.NOT_AVAILABLE,
            detail="MetaTrader5 Python package is not installed.",
        )

    if cfg_term and not term_exists and mt5_loader is None:
        return RuntimeDiscoveryReport(
            os_name=os_name,
            os_release=os_release,
            os_architecture=os_arch,
            is_windows=is_windows,
            python_version=py_ver,
            python_architecture_bits=py_bits,
            terminal_path_configured=cfg_term,
            terminal_binary_exists=False,
            data_dir_configured=cfg_data,
            data_dir_exists=data_exists,
            terminal_process_running=proc_running,
            mt5_package_installed=True,
            mt5_package_version=mt5_ver,
            mt5_initialized=False,
            terminal_connected=None,
            terminal_build=None,
            account_login_observed=None,
            broker_server_observed=None,
            broker_company_observed=None,
            readiness_state=ReadinessState.TERMINAL_NOT_FOUND,
            source_status=DataSourceStatus.NOT_AVAILABLE,
            detail="Configured MT5 terminal executable path does not exist.",
        )

    source_status = (
        DataSourceStatus.SIMULATED
        if mt5_loader is not None
        else DataSourceStatus.LIVE_MT5_READ_ONLY
    )

    init_ok = False
    try:
        init_ok = (
            bool(mt5_mod.initialize(path=cfg_term))
            if cfg_term
            else bool(mt5_mod.initialize())
        )
    except Exception as exc:
        return RuntimeDiscoveryReport(
            os_name=os_name,
            os_release=os_release,
            os_architecture=os_arch,
            is_windows=is_windows,
            python_version=py_ver,
            python_architecture_bits=py_bits,
            terminal_path_configured=cfg_term,
            terminal_binary_exists=term_exists,
            data_dir_configured=cfg_data,
            data_dir_exists=data_exists,
            terminal_process_running=proc_running,
            mt5_package_installed=True,
            mt5_package_version=mt5_ver,
            mt5_initialized=False,
            terminal_connected=None,
            terminal_build=None,
            account_login_observed=None,
            broker_server_observed=None,
            broker_company_observed=None,
            readiness_state=ReadinessState.ERROR,
            source_status=source_status,
            detail=f"MT5 read-only initialize failed ({type(exc).__name__}).",
        )

    if not init_ok:
        return RuntimeDiscoveryReport(
            os_name=os_name,
            os_release=os_release,
            os_architecture=os_arch,
            is_windows=is_windows,
            python_version=py_ver,
            python_architecture_bits=py_bits,
            terminal_path_configured=cfg_term,
            terminal_binary_exists=term_exists,
            data_dir_configured=cfg_data,
            data_dir_exists=data_exists,
            terminal_process_running=proc_running,
            mt5_package_installed=True,
            mt5_package_version=mt5_ver,
            mt5_initialized=False,
            terminal_connected=False,
            terminal_build=None,
            account_login_observed=None,
            broker_server_observed=None,
            broker_company_observed=None,
            readiness_state=ReadinessState.TERMINAL_DISCONNECTED,
            source_status=source_status,
            detail="MT5 initialize() returned False.",
        )

    try:
        term_info = mt5_mod.terminal_info()
        acct_info = mt5_mod.account_info()
    finally:
        shutdown_fn = getattr(mt5_mod, "shutdown", None)
        if callable(shutdown_fn):
            shutdown_fn()

    connected = bool(getattr(term_info, "connected", False)) if term_info else False
    build_raw = getattr(term_info, "build", None) if term_info else None
    build = int(build_raw) if isinstance(build_raw, int) and not isinstance(
        build_raw, bool
    ) else None

    if term_info is None or not connected:
        state = ReadinessState.TERMINAL_DISCONNECTED
        detail = "MT5 terminal is not connected to broker server."
    elif acct_info is None:
        state = ReadinessState.ACCOUNT_UNAVAILABLE
        detail = "MT5 terminal connected but account_info() returned None."
    else:
        state = ReadinessState.READ_ONLY_CONNECTED
        detail = "MT5 terminal and account observed in strict READ-ONLY mode."

    login_raw = getattr(acct_info, "login", None) if acct_info else None
    server_raw = getattr(acct_info, "server", None) if acct_info else None
    company_raw = getattr(acct_info, "company", None) if acct_info else None

    return RuntimeDiscoveryReport(
        os_name=os_name,
        os_release=os_release,
        os_architecture=os_arch,
        is_windows=is_windows,
        python_version=py_ver,
        python_architecture_bits=py_bits,
        terminal_path_configured=cfg_term,
        terminal_binary_exists=term_exists,
        data_dir_configured=cfg_data,
        data_dir_exists=data_exists,
        terminal_process_running=proc_running,
        mt5_package_installed=True,
        mt5_package_version=mt5_ver,
        mt5_initialized=True,
        terminal_connected=connected,
        terminal_build=build,
        account_login_observed=str(login_raw) if login_raw is not None else None,
        broker_server_observed=str(server_raw) if server_raw is not None else None,
        broker_company_observed=str(company_raw) if company_raw is not None else None,
        readiness_state=state,
        source_status=source_status,
        detail=detail,
    )
