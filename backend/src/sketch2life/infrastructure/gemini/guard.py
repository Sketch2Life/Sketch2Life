"""Local adult experimentation with explicitly synthetic inputs only."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .client import GeminiClient


def require_synthetic(environment: str, synthetic_data: bool, allow_deploy: bool = False) -> None:
    """local/test with synthetic data; staging only with a second explicit opt-in; never prod."""
    allowed = environment in ("local", "test") or (
        environment == "staging" and allow_deploy is True
    )
    if not allowed or synthetic_data is not True:
        raise PermissionError(
            "Gemini requires synthetic data in local/test, or staging with the deploy opt-in"
        )


class Adapter:
    """Only a client constructed through the guard can supply an adapter."""

    def __init__(self, client: GeminiClient):
        from .client import GeminiClient

        if type(client) is not GeminiClient:
            raise PermissionError("A guarded Gemini client is required")
        self.client = client
