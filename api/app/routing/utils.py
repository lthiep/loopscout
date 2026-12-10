import math
from collections import defaultdict

from ..schemas import Coordinate


def haversine_m(a: Coordinate, b: Coordinate) -> float:
    radius = 6_371_000
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    dlat = lat2 - lat1
    dlon = math.radians(b.lon - a.lon)
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(value))


def route_length(points: list[Coordinate]) -> float:
    return sum(haversine_m(a, b) for a, b in zip(points, points[1:], strict=False))


def sample_waypoints(points: list[Coordinate]) -> list[Coordinate]:
    if len(points) <= 4:
        return points[1:-1]
    legs = [haversine_m(a, b) for a, b in zip(points, points[1:], strict=False)]
    total = sum(legs)
    targets = [total * fraction for fraction in (0.25, 0.5, 0.75)]
    sampled: list[Coordinate] = []
    walked = 0.0
    target_index = 0
    for index, leg in enumerate(legs):
        walked += leg
        while target_index < len(targets) and (
            walked >= targets[target_index]
            or math.isclose(walked, targets[target_index], rel_tol=1e-12)
        ):
            sampled.append(points[index + 1])
            target_index += 1
    return sampled


def overlap_ratio(a: list[Coordinate], b: list[Coordinate]) -> float:
    def cells(points: list[Coordinate]) -> set[tuple[int, int]]:
        return {(round(point.lat * 1000), round(point.lon * 1000)) for point in points}

    left, right = cells(a), cells(b)
    if not left or not right:
        return 0
    return len(left & right) / min(len(left), len(right))


def surface_breakdown(points: list[Coordinate], details: list | None) -> dict[str, float]:
    if not details:
        return {"unknown": 100.0}
    distances: defaultdict[str, float] = defaultdict(float)
    for start_index, end_index, value in details:
        segment = points[max(0, start_index) : min(len(points), end_index + 1)]
        distances[str(value or "unknown").lower()] += route_length(segment)
    total = sum(distances.values()) or 1
    return {key: round(value / total * 100, 1) for key, value in distances.items()}
