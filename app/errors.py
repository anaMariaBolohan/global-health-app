"""Domain-level error classes raised by services and translated to HTTP by controllers."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for expected domain or validation errors."""


class UnknownIndicatorError(DomainError):
    """Raised when a requested indicator code does not exist in the catalog."""


class UnknownAlgorithmError(DomainError):
    """Raised when a requested machine learning algorithm key is unknown."""


class InvalidQueryError(DomainError):
    """Raised when query parameters violate business or statistical rules."""
