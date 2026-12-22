import math

from software.shared.geometry.tolerance import ANGLE_TOLERANCE, is_parallel, is_perpendicular
from software.shared.geometry.walls import build_walls, get_wall_length


TOLERANCE_DEG = math.degrees(ANGLE_TOLERANCE)


def _check_angle(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Winkel muss endlich sein.")


def _check_threshold(angle_threshold_deg):
    _check_angle(angle_threshold_deg)
    if not 0 <= angle_threshold_deg <= 45:
        raise ValueError("Winkelgrenze muss zwischen 0° und 45° liegen.")


def _walls(plan):
    walls = build_walls(plan)
    if not walls:
        raise ValueError("Keine Wände vorhanden.")
    return walls


def _direction(plan, wall):
    return plan.get_point(wall.end_id) - plan.get_point(wall.start_id)


def get_wall_angle(plan, wall):
    direction = _direction(plan, wall)
    return math.degrees(direction.angle()) % 180


def get_manhattan_deviation(angle_deg, reference_angle_deg=0):
    _check_angle(angle_deg)
    _check_angle(reference_angle_deg)
    remainder = (angle_deg - reference_angle_deg) % 90
    return min(remainder, 90 - remainder)


# Die Ausrichtung zählt modulo 90°, gewichtet nach Wandlänge.
def _estimate(plan, walls):
    angles = []
    lengths = []
    for wall in walls.values():
        angles.append(get_wall_angle(plan, wall))
        lengths.append(get_wall_length(plan, wall))

    best_score = math.inf
    best_angle = 0
    for angle in angles:
        candidate = angle % 90
        score = 0
        for index in range(len(angles)):
            deviation = get_manhattan_deviation(angles[index], candidate)
            score += lengths[index] * deviation
        if score < best_score:
            best_score = score
            best_angle = candidate

    if 90 - best_angle <= TOLERANCE_DEG:
        return 0
    return best_angle


def _reference(plan, walls, reference_angle_deg):
    if reference_angle_deg is None:
        reference_angle_deg = plan.metadata.get("reference_angle_deg")
    if reference_angle_deg is None:
        return _estimate(plan, walls)
    _check_angle(reference_angle_deg)
    return reference_angle_deg % 90


def _has_orthogonal_walls(plan, walls):
    first = list(walls.values())[0]
    reference = _direction(plan, first)
    for wall in walls.values():
        direction = _direction(plan, wall)
        if not is_parallel(reference, direction) and not is_perpendicular(reference, direction):
            return False
    return True


def is_manhattan(plan, angle_threshold_deg=0, reference_angle_deg=None):
    _check_threshold(angle_threshold_deg)
    walls = _walls(plan)
    if angle_threshold_deg == 0 and reference_angle_deg is None:
        return _has_orthogonal_walls(plan, walls)

    reference = _reference(plan, walls, reference_angle_deg)
    for wall in walls.values():
        angle = get_wall_angle(plan, wall)
        deviation = get_manhattan_deviation(angle, reference)
        if deviation > angle_threshold_deg + TOLERANCE_DEG:
            return False
    return True


def get_manhattan_metrics(plan, angle_threshold_deg=0, reference_angle_deg=None):
    _check_threshold(angle_threshold_deg)
    walls = _walls(plan)
    reference = _reference(plan, walls, reference_angle_deg)

    total_length = 0
    max_deviation = 0.0
    weighted_sum = 0
    deviating_count = 0
    deviating_length = 0
    for wall in walls.values():
        length = get_wall_length(plan, wall)
        angle = get_wall_angle(plan, wall)
        deviation = get_manhattan_deviation(angle, reference)
        total_length += length
        max_deviation = max(max_deviation, deviation)
        weighted_sum += length * deviation
        if deviation > angle_threshold_deg + TOLERANCE_DEG:
            deviating_count += 1
            deviating_length += length

    return {
        "is_manhattan": _has_orthogonal_walls(plan, walls),
        "reference_angle_deg": reference,
        "angle_threshold_deg": angle_threshold_deg,
        "within_threshold": deviating_count == 0,
        "max_deviation_deg": max_deviation,
        "weighted_mean_deviation_deg": weighted_sum / total_length,
        "deviating_wall_count": deviating_count,
        "deviating_length_fraction": deviating_length / total_length,
    }
