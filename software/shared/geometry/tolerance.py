import math


LENGTH_TOLERANCE = 1e-8
ANGLE_TOLERANCE = 1e-8
AREA_TOLERANCE = 1e-8


def points_close(point_a, point_b, tolerance=LENGTH_TOLERANCE):
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Abstandstoleranz muss endlich und ≥ 0 sein.")

    distance = point_a.distance_to(point_b)
    return distance <= tolerance


def _check_angle_tolerance(tolerance):
    right_angle = math.pi / 2

    if not math.isfinite(tolerance) or tolerance < 0 or tolerance > right_angle:
        raise ValueError("Winkeltoleranz muss zwischen 0 und pi/2 liegen.")


def is_parallel(vector_a, vector_b, tolerance=ANGLE_TOLERANCE):
    _check_angle_tolerance(tolerance)

    angle = abs(vector_a.angle_to(vector_b))

    if angle <= tolerance:
        return True

    return angle >= math.pi - tolerance


def is_perpendicular(vector_a, vector_b, tolerance=ANGLE_TOLERANCE):
    _check_angle_tolerance(tolerance)

    angle = abs(vector_a.angle_to(vector_b))
    right_angle = math.pi / 2

    min_angle = right_angle - tolerance
    max_angle = right_angle + tolerance

    return min_angle <= angle <= max_angle
