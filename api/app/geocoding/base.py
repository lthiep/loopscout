from abc import ABC, abstractmethod

from ..schemas import Coordinate, GeocodeResult


class GeocodingError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        retryable: bool = True,
        code: str = "geocoding_unavailable",
        retry_after_seconds: int | None = None,
    ) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.code = code
        self.retry_after_seconds = retry_after_seconds


class GeocodingProvider(ABC):
    name = "unknown"

    @abstractmethod
    async def search(
        self, query: str, *, limit: int = 5, proximity: Coordinate | None = None
    ) -> list[GeocodeResult]:
        raise NotImplementedError

    @abstractmethod
    async def reverse(self, coordinate: Coordinate) -> GeocodeResult | None:
        raise NotImplementedError

    async def close(self) -> None:
        return None
