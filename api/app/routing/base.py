from abc import ABC, abstractmethod

from ..schemas import GenerateRouteRequest, RouteCandidate


class RoutingProvider(ABC):
    @abstractmethod
    async def generate(self, request: GenerateRouteRequest, seed: int) -> RouteCandidate:
        raise NotImplementedError
