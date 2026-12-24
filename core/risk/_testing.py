"""TEST-ONLY policy injection helpers (FORBIDDEN in production imports).

Every result produced here is permanently stamped with:
    authority_tag = "TEST_POLICY_OVERRIDE_NEVER_AUTHORIZE"
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from types import MappingProxyType

from core.domain.models import (
    SCHEMA_VERSION_V2,
    MarginCalcMode,
    RiskProfile,
)
from core.risk.engine import (
    DEFAULT_PROFILE_LIMITS,
    RiskEvaluationRequestV2,
    RiskEvaluationResultV2,
    SystemUtcClockProvider,
    TrustedClockProvider,
    _evaluate_trade_risk_v2_core,
)
from core.risk.policy import (
    BrokerCurrencyExtension,
    BrokerSymbolMapping,
    ProfileLimits,
    RiskGovernancePolicyV2,
    compute_policy_content_sha256,
    deep_clone_frozen_policy,
)

DEFAULT_SUPPORTED_MONETARY_CURRENCIES: frozenset[str] = frozenset(
    {"USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"}
)


def build_test_governance_policy(
    *,
    policy_version: str = "test-policy-v2.0.0",
    supported_monetary_currencies: frozenset[str] = DEFAULT_SUPPORTED_MONETARY_CURRENCIES,
    currency_extensions: tuple[BrokerCurrencyExtension, ...] = (),
    symbol_mappings: tuple[BrokerSymbolMapping, ...] = (),
    fx_source_priority: tuple[str, ...] = ("MT5_TERMINAL_TICK", "BROKER_FIX_FEED"),
    authorized_zero_spread_sources: frozenset[str] = frozenset({"MT5_TICK_SNAPSHOT"}),
    supported_margin_modes: frozenset[MarginCalcMode] = frozenset(
        {MarginCalcMode.FOREX, MarginCalcMode.CFD, MarginCalcMode.CFD_LEVERAGE}
    ),
    parity_currency_pairs: frozenset[tuple[str, str]] = frozenset(),
    max_broker_spec_age_seconds: int = 300,
    max_fx_quote_age_seconds: int = 60,
    max_spread_age_seconds: int = 60,
    max_cost_age_seconds: int = 3600,
    max_clock_drift_seconds: int = 5,
    min_exec_uncertainty_samples: int = 30,
    max_approved_demo_lot: Decimal | None = Decimal("1.00"),
    profile_limits: Mapping[RiskProfile, ProfileLimits] | None = None,
) -> RiskGovernancePolicyV2:
    """Construct a deeply immutable policy with computed canonical SHA-256 for tests."""
    limits = MappingProxyType(dict(profile_limits or DEFAULT_PROFILE_LIMITS))
    draft = RiskGovernancePolicyV2(
        schema_version=SCHEMA_VERSION_V2,
        policy_version=policy_version,
        policy_sha256="0" * 64,
        supported_monetary_currencies=frozenset(supported_monetary_currencies),
        currency_extensions=tuple(currency_extensions),
        symbol_mappings=tuple(symbol_mappings),
        authorized_fx_quote_sources=frozenset(fx_source_priority),
        fx_source_priority=tuple(fx_source_priority),
        authorized_zero_spread_sources=frozenset(authorized_zero_spread_sources),
        supported_margin_modes=frozenset(supported_margin_modes),
        parity_currency_pairs=frozenset(parity_currency_pairs),
        max_broker_spec_age_seconds=max_broker_spec_age_seconds,
        max_fx_quote_age_seconds=max_fx_quote_age_seconds,
        max_spread_age_seconds=max_spread_age_seconds,
        max_cost_age_seconds=max_cost_age_seconds,
        max_clock_drift_seconds=max_clock_drift_seconds,
        min_exec_uncertainty_samples=min_exec_uncertainty_samples,
        max_approved_demo_lot=max_approved_demo_lot,
        profile_limits=limits,
    )
    digest = compute_policy_content_sha256(draft)
    return RiskGovernancePolicyV2(
        schema_version=draft.schema_version,
        policy_version=draft.policy_version,
        policy_sha256=digest,
        supported_monetary_currencies=draft.supported_monetary_currencies,
        currency_extensions=draft.currency_extensions,
        symbol_mappings=draft.symbol_mappings,
        authorized_fx_quote_sources=draft.authorized_fx_quote_sources,
        fx_source_priority=draft.fx_source_priority,
        authorized_zero_spread_sources=draft.authorized_zero_spread_sources,
        supported_margin_modes=draft.supported_margin_modes,
        parity_currency_pairs=draft.parity_currency_pairs,
        max_broker_spec_age_seconds=draft.max_broker_spec_age_seconds,
        max_fx_quote_age_seconds=draft.max_fx_quote_age_seconds,
        max_spread_age_seconds=draft.max_spread_age_seconds,
        max_cost_age_seconds=draft.max_cost_age_seconds,
        max_clock_drift_seconds=draft.max_clock_drift_seconds,
        min_exec_uncertainty_samples=draft.min_exec_uncertainty_samples,
        max_approved_demo_lot=draft.max_approved_demo_lot,
        profile_limits=draft.profile_limits,
    )


def evaluate_trade_risk_v2_with_policy(
    req: RiskEvaluationRequestV2,
    *,
    policy: RiskGovernancePolicyV2,
    clock_provider: TrustedClockProvider | None = None,
) -> RiskEvaluationResultV2:
    """Test-only evaluation entrypoint; NEVER authorizes real or demo orders."""
    snapshot = deep_clone_frozen_policy(policy)
    content_sha = compute_policy_content_sha256(snapshot)
    return _evaluate_trade_risk_v2_core(
        req,
        snapshot,
        content_sha,
        authority_tag="TEST_POLICY_OVERRIDE_NEVER_AUTHORIZE",
        clock_provider=clock_provider or SystemUtcClockProvider(),
    )
