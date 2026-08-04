"""Stable provider-neutral LLM error hierarchy."""


class LLMError(Exception):
    """Base error for the language-model component."""


class LLMConfigurationError(LLMError):
    """Raised when provider configuration is invalid or incomplete."""


class LLMAuthenticationError(LLMError):
    """Raised when a provider rejects configured credentials."""


class LLMRateLimitError(LLMError):
    """Raised when a provider rate limit prevents completion."""


class LLMTimeoutError(LLMError):
    """Raised when a provider request exceeds its deadline."""


class LLMUnavailableError(LLMError):
    """Raised when a provider cannot currently serve the request."""


class LLMProtocolError(LLMError):
    """Raised when a provider response violates the component contract."""
