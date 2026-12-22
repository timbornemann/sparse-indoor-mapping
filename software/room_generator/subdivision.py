import math

from software.shared.geometry.tolerance import AREA_TOLERANCE, LENGTH_TOLERANCE
from software.shared.geometry.vector import Vector2


class Rectangle:
    def __init__(self, lower, upper):
        if not isinstance(lower, Vector2) or not isinstance(upper, Vector2):
            raise ValueError("Zwei Vector2-Punkte nötig.")
        self.lower = lower
        self.upper = upper
        if self.get_width() <= LENGTH_TOLERANCE or self.get_depth() <= LENGTH_TOLERANCE:
            raise ValueError("Breite und Tiefe müssen positiv sein.")
        if not math.isfinite(self.get_area()) or self.get_area() <= AREA_TOLERANCE:
            raise ValueError("Ungültige Rechteckfläche.")

    def get_width(self):
        return self.upper.x - self.lower.x

    def get_depth(self):
        return self.upper.y - self.lower.y

    def get_area(self):
        return self.get_width() * self.get_depth()

    def get_aspect_ratio(self):
        width = self.get_width()
        depth = self.get_depth()
        return max(width, depth) / min(width, depth)

    def get_corners(self):
        bottom_right = Vector2(self.upper.x, self.lower.y)
        top_left = Vector2(self.lower.x, self.upper.y)
        return [self.lower, bottom_right, self.upper, top_left]


def _check_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Ungültiger Zahlenwert für die Teilung.")


def get_split_range(rectangle, direction, first_min, second_min, first_area=0, second_area=0):
    for value in (first_min, second_min, first_area, second_area):
        _check_number(value)
        if value < 0:
            raise ValueError("Negative Mindestwerte unzulässig.")

    if direction == "vertical":
        start = rectangle.lower.x
        end = rectangle.upper.x
        other_side = rectangle.get_depth()
    elif direction == "horizontal":
        start = rectangle.lower.y
        end = rectangle.upper.y
        other_side = rectangle.get_width()
    else:
        raise ValueError("Ungültige Schnittrichtung.")

    low = start + max(first_min, first_area / other_side)
    high = end - max(second_min, second_area / other_side)
    if low > high + LENGTH_TOLERANCE:
        raise ValueError("Zu wenig Platz für die Teilung.")
    if low > high:
        high = low
    return low, high


def _check_cut(position, low, high):
    _check_number(position)
    if position <= low + LENGTH_TOLERANCE or position >= high - LENGTH_TOLERANCE:
        raise ValueError("Schnitt muss im Rechteck liegen.")


def split_vertical(rectangle, position):
    lower = rectangle.lower
    upper = rectangle.upper
    _check_cut(position, lower.x, upper.x)
    left = Rectangle(lower, Vector2(position, upper.y))
    right = Rectangle(Vector2(position, lower.y), upper)
    return left, right


def split_horizontal(rectangle, position):
    lower = rectangle.lower
    upper = rectangle.upper
    _check_cut(position, lower.y, upper.y)
    bottom = Rectangle(lower, Vector2(upper.x, position))
    top = Rectangle(Vector2(lower.x, position), upper)
    return bottom, top
