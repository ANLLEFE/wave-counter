"""Version-one calibration geometry in oriented, normalized frame coordinates."""

from collections.abc import Iterator, Sequence
from math import hypot
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

EPS = 1e-6
type Point = Sequence[float]
type Segment = tuple[Point, Point]

Coordinate = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Vertex = Annotated[list[Coordinate], Field(min_length=2, max_length=2)]
Polygon = Annotated[list[Vertex], Field(min_length=3, max_length=32)]
Chord = Annotated[list[Vertex], Field(min_length=2, max_length=2)]


def distance(a: Point, b: Point) -> float:
    return hypot(a[0] - b[0], a[1] - b[1])


def edges(polygon: Sequence[Point]) -> Iterator[Segment]:
    return zip(polygon, (*polygon[1:], polygon[0]), strict=True)


def project(p: Point, a: Point, b: Point) -> tuple[float, Point]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    if not length:
        return 0.0, a
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length
    t = max(0.0, min(1.0, t))
    return t, (a[0] + t * dx, a[1] + t * dy)


def point_distance(p: Point, a: Point, b: Point) -> float:
    return distance(p, project(p, a, b)[1])


def side(a: Point, b: Point, p: Point) -> int:
    cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    limit = EPS * distance(a, b)
    return (cross > limit) - (cross < -limit)


def intersects(a: Point, b: Point, c: Point, d: Point) -> bool:
    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
        return True
    return any(
        point_distance(p, x, y) <= EPS for p, x, y in ((a, c, d), (b, c, d), (c, a, b), (d, a, b))
    )


def inside(p: Point, polygon: Sequence[Point]) -> bool:
    x, y = p
    result = False
    for a, b in edges(polygon):
        if point_distance(p, a, b) <= EPS:
            return False
        if (a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            result = not result
    return result


def validate_polygon(polygon: Sequence[Point]) -> None:
    for index, p in enumerate(polygon):
        if any(distance(p, q) <= EPS for q in polygon[:index]):
            raise ValueError("Repeated polygon vertex")
        previous, following = polygon[index - 1], polygon[(index + 1) % len(polygon)]
        if (
            point_distance(previous, p, following) <= EPS
            or point_distance(following, previous, p) <= EPS
        ):
            raise ValueError("Overlapping polygon edges")
    segments = list(edges(polygon))
    for i, (a, b) in enumerate(segments):
        for j in range(i + 2, len(segments)):
            if not (i == 0 and j == len(segments) - 1) and intersects(a, b, *segments[j]):
                raise ValueError("Self-intersecting or self-touching polygon")
    if abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in segments)) <= 2 * EPS:
        raise ValueError("Polygon area too small")


def boundary_location(p: Point, polygon: Sequence[Point]) -> tuple[float, Point]:
    candidates = [
        (distance(p, point), (index + fraction) % len(polygon), point)
        for index, (a, b) in enumerate(edges(polygon))
        for fraction, point in [project(p, a, b)]
    ]
    gap, position, point = min(candidates, key=lambda candidate: candidate[0])
    if gap > EPS:
        raise ValueError("Line endpoint outside ROI boundary")
    return position, point


def midpoint(a: Point, b: Point) -> Point:
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def split(polygon: Sequence[Point], line: Segment) -> tuple[list[Point], list[Point]]:
    (start, a), (end, b) = sorted(
        (boundary_location(p, polygon) for p in line), key=lambda location: location[0]
    )
    if distance(a, b) <= EPS or not inside(midpoint(a, b), polygon):
        raise ValueError("Line must cross the ROI interior")
    for c, d in edges(polygon):
        if not intersects(a, b, c, d):
            continue
        contacts = sum(point_distance(p, c, d) <= EPS for p in (a, b))
        if contacts != 1 or any(
            distance(p, a) > EPS and distance(p, b) > EPS and point_distance(p, a, b) <= EPS
            for p in (c, d)
        ):
            raise ValueError("Line touches or crosses the ROI boundary between endpoints")
    inner, outer = [a], [b]
    for index, point in enumerate(polygon):
        if min(distance(a, point), distance(b, point)) <= EPS:
            continue
        if start < index < end:
            inner.append(point)
    for index in range(len(polygon)):
        point = polygon[index]
        if index > end and min(distance(a, point), distance(b, point)) > EPS:
            outer.append(point)
    outer.extend(
        p for i, p in enumerate(polygon) if i < start and min(distance(a, p), distance(b, p)) > EPS
    )
    return [*inner, b], [*outer, a]


def validate_crossings(roi: Sequence[Point], a: Segment, b: Segment, band: float) -> None:
    if any(distance(*line) <= EPS for line in (a, b)):
        raise ValueError("Line endpoints must differ")
    # Validate against the original ROI and test the projected chords against each other.
    a = boundary_location(a[0], roi)[1], boundary_location(a[1], roi)[1]
    b = boundary_location(b[0], roi)[1], boundary_location(b[1], roi)[1]
    first, second = split(roi, a)
    split(roi, b)
    if intersects(*a, *b):
        raise ValueError("Crossing lines intersect")
    if (
        min(*(point_distance(p, *b) for p in a), *(point_distance(p, *a) for p in b))
        <= 2 * band + EPS
    ):
        raise ValueError("Crossing line bands are too close")
    if inside(midpoint(*b), second):
        first, second = second, first
    left, right = split(first, b)
    # One split face must contain the whole A chord. The other is the B outer zone.
    a_center = midpoint(*a)
    a_borders = [
        any(point_distance(a_center, *edge) <= EPS for edge in edges(face))
        for face in (left, right)
    ]
    if a_borders.count(True) != 1:
        raise ValueError("Crossing lines must partition the ROI into three zones")
    last = right if a_borders[0] else left
    for zone in (second, last):
        if not any(
            min(point_distance(p, *a), point_distance(p, *b)) > band + EPS
            for p in (*zone, *(midpoint(*edge) for edge in edges(zone)))
        ):
            raise ValueError("An outer zone is inside the crossing bands")


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Orientation(Closed):
    clockwise_degrees: Literal[0, 90, 180, 270]
    mirror_preview: bool

    @field_validator("clockwise_degrees", mode="before")
    @classmethod
    def rotation_is_an_integer(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("Rotation must be an integer")
        return value


class Lines(Closed):
    a: Chord
    b: Chord


class Overlays(Closed):
    roi: bool
    lines: bool
    anchors: bool
    gesture_roi: bool


class CameraSpec(Closed):
    schema_version: Literal[1]
    orientation: Orientation
    roi: Polygon
    lines: Lines
    entry_order: Literal["a_then_b", "b_then_a"]
    tracking_anchor: Literal["bottom_center"]
    detection_confidence: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    tracking_timeout_ms: Annotated[int, Field(gt=0, le=2**53 - 1)]
    crossing_timeout_ms: Annotated[int, Field(gt=0, le=2**53 - 1)]
    line_hysteresis: Annotated[float, Field(gt=0, lt=0.5, allow_inf_nan=False)]
    gesture_roi: Polygon
    debug_overlays: Overlays

    @field_validator("schema_version", mode="before")
    @classmethod
    def schema_is_an_integer(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("Schema version must be an integer")
        return value

    @model_validator(mode="after")
    def validate_geometry(self) -> Self:
        for polygon in (self.roi, self.gesture_roi, self.lines.a, self.lines.b):
            for point in polygon:
                if any(abs(coordinate - round(coordinate, 6)) > 1e-12 for coordinate in point):
                    raise ValueError("Use at most six decimal places for coordinates")
        if self.tracking_timeout_ms >= self.crossing_timeout_ms:
            raise ValueError("Tracking timeout must be less than crossing timeout")
        validate_polygon(self.roi)
        validate_polygon(self.gesture_roi)
        validate_crossings(
            self.roi,
            (self.lines.a[0], self.lines.a[1]),
            (self.lines.b[0], self.lines.b[1]),
            self.line_hysteresis,
        )
        return self


class ProfileBody(Closed):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    config: CameraSpec
