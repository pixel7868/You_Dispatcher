"""Error classification for runtime output."""
from __future__ import annotations

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    NONE = "none"
    QUOTA = "quota"
    NETWORK = "network"
    PERMISSION = "permission"
    UNKNOWN = "unknown"


QUOTA_KEYWORDS = [
    "insufficient_quota",
    "quota exceeded",
    "billing hard limit",
    "credit balance",
    "rate limit exceeded",
    "too many requests",
    "429",
    "quota",
    "rate limit",
]

NETWORK_KEYWORDS = [
    "connection refused",
    "connection reset",
    "network is unreachable",
    "timeout",
    "temporary failure",
    "connection timed out",
]


def classify_error(text: str) -> ErrorType:
    """Classify an error message from runtime output.

    Returns the ErrorType based on keywords detected in the text.
    """
    lower = text.lower()

    for kw in QUOTA_KEYWORDS:
        if kw in lower:
            return ErrorType.QUOTA

    for kw in NETWORK_KEYWORDS:
        if kw in lower:
            return ErrorType.NETWORK

    # Permission prompts
    if "y/n" in lower or "type yes to confirm" in lower:
        return ErrorType.PERMISSION

    if not text.strip():
        return ErrorType.NONE

    return ErrorType.UNKNOWN


def suggested_suspend_hours(error_type: ErrorType, known_recover_seconds: Optional[float] = None) -> Optional[float]:
    """Suggest suspension duration in hours based on error type."""
    if error_type == ErrorType.QUOTA:
        if known_recover_seconds is not None:
            return known_recover_seconds / 3600
        return 5.0
    return None
