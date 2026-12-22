import math


class Vector2:
    def __init__(self, x, y):
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError("x und y müssen endlich sein.")

        self._x = float(x)
        self._y = float(y)

    @property
    def x(self):
        return self._x

    @property
    def y(self):
        return self._y

    def __add__(self, other):
        if not isinstance(other, Vector2):
            return NotImplemented

        x = self.x + other.x
        y = self.y + other.y
        return Vector2(x, y)

    def __sub__(self, other):
        if not isinstance(other, Vector2):
            return NotImplemented

        x = self.x - other.x
        y = self.y - other.y
        return Vector2(x, y)

    def __mul__(self, scalar):
        if not isinstance(scalar, (int, float)):
            return NotImplemented

        x = self.x * scalar
        y = self.y * scalar
        return Vector2(x, y)

    def __truediv__(self, scalar):
        if not isinstance(scalar, (int, float)):
            return NotImplemented

        if scalar == 0:
            raise ZeroDivisionError("Ein Vektor kann nicht durch null geteilt werden.")

        if not math.isfinite(scalar):
            raise ValueError("Divisor muss endlich sein.")

        x = self.x / scalar
        y = self.y / scalar
        return Vector2(x, y)

    def length(self):
        return math.hypot(self.x, self.y)

    def distance_to(self, other):
        difference = other - self
        return difference.length()

    # Vorher skalieren, damit die Länge bei großen Werten nicht überläuft.
    def normalized(self):
        if self.x == 0 and self.y == 0:
            raise ValueError("Nullvektor hat keine Richtung.")

        scale = max(abs(self.x), abs(self.y))
        scaled_vector = self / scale

        length = scaled_vector.length()
        return scaled_vector / length

    def perpendicular(self):
        x = -self.y
        y = self.x
        return Vector2(x, y)

    def dot(self, other):
        product_x = self.x * other.x
        product_y = self.y * other.y
        return product_x + product_y

    def cross(self, other):
        first_product = self.x * other.y
        second_product = self.y * other.x
        return first_product - second_product

    def angle(self):
        if self.x == 0 and self.y == 0:
            raise ValueError("Nullvektor hat keine Richtung.")

        return _signed_angle(self.y, self.x)

    def angle_to(self, other):
        """Winkel zum anderen Vektor im Bogenmaß, links positiv."""
        direction_a = self.normalized()
        direction_b = other.normalized()

        sine = direction_a.cross(direction_b)
        cosine = direction_a.dot(direction_b)
        return _signed_angle(sine, cosine)

    def __repr__(self):
        return f"Vector2(x={self.x}, y={self.y})"

    def __eq__(self, other):
        if not isinstance(other, Vector2):
            return NotImplemented

        return self.x == other.x and self.y == other.y


def _signed_angle(y, x):
    angle = math.atan2(y, x)

    if angle == -math.pi:
        return math.pi

    return angle
