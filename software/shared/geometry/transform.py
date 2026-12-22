import math

from software.shared.geometry.vector import Vector2


def rotate_point(point, angle, center=None):
    """Drehwinkel im Bogenmaß, positiv gegen den Uhrzeigersinn."""
    if not math.isfinite(angle):
        raise ValueError("Drehwinkel muss endlich sein.")

    if center is None:
        center = Vector2(0, 0)

    offset = point - center

    cosine = math.cos(angle)
    sine = math.sin(angle)

    x = offset.x * cosine - offset.y * sine
    y = offset.x * sine + offset.y * cosine
    rotated_offset = Vector2(x, y)

    return center + rotated_offset
