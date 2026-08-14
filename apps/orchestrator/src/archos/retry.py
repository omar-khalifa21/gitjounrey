from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RetryDecision:
    retryable: bool
    code: str


def classify_connector_error(error: Exception) -> RetryDecision:
    if isinstance(error, TimeoutError):
        return RetryDecision(True, "connector_timeout")
    if isinstance(error, ConnectionError):
        return RetryDecision(True, "connector_unavailable")
    if isinstance(error, ValueError):
        return RetryDecision(False, "invalid_tool_arguments")
    return RetryDecision(False, "connector_failure")
