"""Which providers are active. Exposed as a FastAPI dependency so tests can
replace it with fake providers (dependency_overrides)."""
from app.providers.base import RideProvider
from app.providers.mock import MockMeterProvider, MockSurgeProvider

_PROVIDERS: list[RideProvider] = [MockMeterProvider(), MockSurgeProvider()]


def get_providers() -> list[RideProvider]:
    return _PROVIDERS
