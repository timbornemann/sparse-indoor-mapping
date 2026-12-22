import math

from software.shared.geometry.segment import segment_intersection
from software.shared.geometry.tolerance import LENGTH_TOLERANCE, points_close
from software.shared.geometry.vector import Vector2


class RayHit:
    def __init__(self, distance, point, wall_id):
        self.distance = distance
        self.point = point
        self.wall_id = wall_id


def get_direction(angle_deg):
    if isinstance(angle_deg, bool) or not isinstance(angle_deg, (int, float)):
        raise ValueError("Ungültiger Winkel.")
    if not math.isfinite(angle_deg):
        raise ValueError("Ungültiger Winkel.")

    angle = math.radians(angle_deg % 360)
    x = math.cos(angle)
    y = math.sin(angle)
    return Vector2(x, y)


def get_ray_length(segments):
    if not segments:
        raise ValueError("Keine Wandsegmente vorhanden.")

    x_values = []
    y_values = []
    for segment in segments:
        x_values.append(segment.start.x)
        x_values.append(segment.end.x)
        y_values.append(segment.start.y)
        y_values.append(segment.end.y)

    width = max(x_values) - min(x_values)
    depth = max(y_values) - min(y_values)
    diagonal = math.hypot(width, depth)
    return 2 * diagonal


def cast_ray(segments, position, angle_deg, ray_length=None):
    if not isinstance(position, Vector2):
        raise ValueError("Ungültige Sensorposition.")
    direction = get_direction(angle_deg)
    if not segments:
        return None

    if ray_length is None:
        ray_length = get_ray_length(segments)

        # Bei einzelnen Wänden kann der Sensor außerhalb des umschließenden Rechtecks liegen.
        distance_to_start = position.distance_to(segments[0].start)
        if distance_to_start > ray_length / 2:
            ray_length += distance_to_start

    if isinstance(ray_length, bool) or not isinstance(ray_length, (int, float)):
        raise ValueError("Ungültige Strahllänge.")
    if not math.isfinite(ray_length) or ray_length <= LENGTH_TOLERANCE:
        raise ValueError("Ungültige Strahllänge.")

    end = position + direction * ray_length
    best_hit = None

    for segment in segments:
        intersection = segment_intersection(position, end, segment.start, segment.end)

        for point in intersection.points:
            distance = position.distance_to(point)
            if distance <= LENGTH_TOLERANCE:
                raise ValueError("Sensor liegt auf einer Wand.")

            if best_hit is None:
                best_hit = RayHit(distance, point, segment.wall_id)
            elif points_close(point, best_hit.point):
                # An einer Ecke entscheidet die kleinere Wand-ID.
                if segment.wall_id < best_hit.wall_id:
                    best_hit = RayHit(distance, point, segment.wall_id)
            elif distance < best_hit.distance:
                best_hit = RayHit(distance, point, segment.wall_id)

    return best_hit
