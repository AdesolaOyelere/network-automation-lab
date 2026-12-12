"""Shared configuration normalization, linting, and drift analysis."""

from netops.config.drift import compare_configs, explain_change
from netops.config.lint import lint_config
from netops.config.normalize import normalize_config
from netops.config.remediation import build_remediation_plan, verify_remediation_plan

__all__ = [
    "build_remediation_plan",
    "compare_configs",
    "explain_change",
    "lint_config",
    "normalize_config",
    "verify_remediation_plan",
]
