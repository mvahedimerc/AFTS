"""Canonical Risk Engine foundation exports."""

from core.risk.engine import (
    DEFAULT_PROFILE_LIMITS,
    BrokerSpecSnapshot,
    FxRateProvider,
    MarginCalculator,
    ProfileLimits,
    RiskEvaluationRequest,
    RiskEvaluationResult,
    SlippageEstimate,
    SlippagePolicyConfig,
    TradeCostInputs,
    estimate_slippage_buffer,
    evaluate_trade_risk,
)

__all__ = [
    "DEFAULT_PROFILE_LIMITS",
    "BrokerSpecSnapshot",
    "FxRateProvider",
    "MarginCalculator",
    "ProfileLimits",
    "RiskEvaluationRequest",
    "RiskEvaluationResult",
    "SlippageEstimate",
    "SlippagePolicyConfig",
    "TradeCostInputs",
    "estimate_slippage_buffer",
    "evaluate_trade_risk",
]
