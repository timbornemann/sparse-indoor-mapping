import math

from software.shared.geometry.polygon import is_simple_polygon, signed_area
from software.shared.geometry.tolerance import LENGTH_TOLERANCE
from software.shared.geometry.vector import Vector2


def _check_length(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} muss eine Zahl sein.")

    if not math.isfinite(value) or value <= LENGTH_TOLERANCE:
        raise ValueError(f"{name} zu klein oder ungültig.")


def _check_size(width, depth):
    _check_length(width, "Breite")
    _check_length(depth, "Tiefe")


def _check_contour(points):
    area = signed_area(points)
    if not math.isfinite(area) or area <= 0 or not is_simple_polygon(points):
        raise ValueError("Ungültige Raumkontur.")


def rectangle_points(width, depth):
    _check_size(width, depth)

    points = [
        Vector2(0, 0),
        Vector2(width, 0),
        Vector2(width, depth),
        Vector2(0, depth),
    ]

    _check_contour(points)
    return points


def l_shape_points(width, depth, cutout_width, cutout_depth):
    _check_size(width, depth)
    _check_length(cutout_width, "Aussparungsbreite")
    _check_length(cutout_depth, "Aussparungstiefe")

    inner_x = width - cutout_width
    inner_y = depth - cutout_depth
    if inner_x <= LENGTH_TOLERANCE or inner_y <= LENGTH_TOLERANCE:
        raise ValueError("Aussparung für L-Form zu groß.")

    points = [
        Vector2(0, 0),
        Vector2(width, 0),
        Vector2(width, inner_y),
        Vector2(inner_x, inner_y),
        Vector2(inner_x, depth),
        Vector2(0, depth),
    ]

    _check_contour(points)
    return points


def t_shape_points(width, depth, left_cutout_width, right_cutout_width, stem_depth):
    _check_size(width, depth)
    _check_length(left_cutout_width, "Linke Aussparungsbreite")
    _check_length(right_cutout_width, "Rechte Aussparungsbreite")
    _check_length(stem_depth, "Stammhöhe")

    stem_left = left_cutout_width
    stem_right = width - right_cutout_width
    if stem_right - stem_left <= LENGTH_TOLERANCE:
        raise ValueError("Kein Platz für den Stamm.")
    if depth - stem_depth <= LENGTH_TOLERANCE:
        raise ValueError("Kein Platz für den Querbalken.")

    points = [
        Vector2(stem_left, 0),
        Vector2(stem_right, 0),
        Vector2(stem_right, stem_depth),
        Vector2(width, stem_depth),
        Vector2(width, depth),
        Vector2(0, depth),
        Vector2(0, stem_depth),
        Vector2(stem_left, stem_depth),
    ]

    _check_contour(points)
    return points


def u_shape_points(width, depth, notch_offset, notch_width, notch_depth):
    _check_size(width, depth)
    _check_length(notch_offset, "Randabstand")
    _check_length(notch_width, "Breite der Einbuchtung")
    _check_length(notch_depth, "Tiefe der Einbuchtung")

    notch_left = notch_offset
    notch_right = notch_left + notch_width
    notch_bottom = depth - notch_depth
    if width - notch_right <= LENGTH_TOLERANCE:
        raise ValueError("Rechter Arm der U-Form zu schmal.")
    if notch_bottom <= LENGTH_TOLERANCE:
        raise ValueError("Einbuchtung zu tief.")

    points = [
        Vector2(0, 0),
        Vector2(width, 0),
        Vector2(width, depth),
        Vector2(notch_right, depth),
        Vector2(notch_right, notch_bottom),
        Vector2(notch_left, notch_bottom),
        Vector2(notch_left, depth),
        Vector2(0, depth),
    ]

    _check_contour(points)
    return points


def z_shape_points(width, depth, left_offset, right_offset, split_height):
    _check_size(width, depth)
    _check_length(left_offset, "Versatz unten links")
    _check_length(right_offset, "Versatz oben rechts")
    _check_length(split_height, "Teilungshöhe")

    lower_left = left_offset
    upper_right = width - right_offset
    if upper_right - lower_left <= LENGTH_TOLERANCE:
        raise ValueError("Versatz der Z-Form zu groß.")
    if depth - split_height <= LENGTH_TOLERANCE:
        raise ValueError("Teilungshöhe zu groß.")

    points = [
        Vector2(lower_left, 0),
        Vector2(width, 0),
        Vector2(width, split_height),
        Vector2(upper_right, split_height),
        Vector2(upper_right, depth),
        Vector2(0, depth),
        Vector2(0, split_height),
        Vector2(lower_left, split_height),
    ]

    _check_contour(points)
    return points
