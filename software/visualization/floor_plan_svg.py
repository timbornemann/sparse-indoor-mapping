import math
from pathlib import Path
import xml.etree.ElementTree as ET

from software.shared.geometry.floor_plan_validation import require_valid_floor_plan
from software.shared.geometry.openings import build_measurement_geometry, get_opening_points
from software.shared.geometry.segment import distance_to_segment
from software.shared.geometry.tolerance import LENGTH_TOLERANCE
from software.shared.geometry.vector import Vector2
from software.shared.geometry.walls import build_walls, get_wall_length


WALL_COLOR = "#182536"
POINT_COLOR = "#2357b3"
DOOR_COLOR = "#087664"
TEXT_COLOR = "#344961"


def _number(value):
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text.replace(".", ",")


def _line(group, start, end, color, width):
    x1, y1 = start
    x2, y2 = end
    return ET.SubElement(group, "line", {
        "x1": str(x1), "y1": str(y1), "x2": str(x2), "y2": str(y2),
        "stroke": color, "stroke-width": str(width),
    })


def _text(group, x, y, label, size, color, anchor="middle", bold=False):
    element = ET.SubElement(group, "text", {
        "x": str(x), "y": str(y), "text-anchor": anchor,
        "font-size": str(size), "fill": color,
    })
    if bold:
        element.set("font-weight", "bold")
    element.text = label
    return element


class _Drawing:
    def __init__(self, plan, extra_points=None):
        xs = []
        ys = []
        for point in plan.points.values():
            xs.append(point.x)
            ys.append(point.y)

        # Messfehler können Punkte außerhalb des Grundrisses erzeugen.
        if extra_points:
            left = min(xs) - LENGTH_TOLERANCE
            right = max(xs) + LENGTH_TOLERANCE
            bottom = min(ys) - LENGTH_TOLERANCE
            top = max(ys) + LENGTH_TOLERANCE
            for point in extra_points:
                if point.x < left or point.x > right:
                    xs.append(point.x)
                if point.y < bottom or point.y > top:
                    ys.append(point.y)

        self.min_x = min(xs)
        self.max_y = max(ys)
        width = max(xs) - self.min_x
        height = self.max_y - min(ys)
        self.scale = min(820 / width, 560 / height)
        self.center_x = 500
        self.left = self.center_x - width * self.scale / 2
        self.top = 125
        self.bottom = self.top + height * self.scale
        self.center_y = (self.top + self.bottom) / 2
        self.height = self.bottom + 115

    def position(self, point):
        x = self.left + (point.x - self.min_x) * self.scale
        y = self.top + (self.max_y - point.y) * self.scale
        return x, y


# Bei L- und U-Formen kann die Mitte des umschließenden Rechtecks außerhalb liegen.
def _room_label_position(points):
    unique_heights = set()
    for point in points:
        unique_heights.add(point.y)
    heights = sorted(unique_heights)

    best_distance = -1
    best_point = None
    for index in range(len(heights) - 1):
        y = (heights[index] + heights[index + 1]) / 2
        crossings = []
        start = points[-1]
        for end in points:
            if min(start.y, end.y) < y < max(start.y, end.y):
                fraction = (y - start.y) / (end.y - start.y)
                crossings.append(start.x + fraction * (end.x - start.x))
            start = end

        crossings.sort()
        for pair in range(0, len(crossings) - 1, 2):
            x = (crossings[pair] + crossings[pair + 1]) / 2
            candidate = Vector2(x, y)
            distance = float("inf")
            for edge in range(len(points)):
                gap = distance_to_segment(candidate, points[edge - 1], points[edge])
                distance = min(distance, gap)
            if distance > best_distance:
                best_distance = distance
                best_point = candidate

    return best_point, best_distance


def _draw_rooms(root, plan, drawing, show_rooms, show_areas, sensor_position=None):
    group = ET.SubElement(root, "g", id="rooms")
    for room in plan.rooms.values():
        points = plan.get_room_points(room.room_id)
        vertices = []
        for point in points:
            x, y = drawing.position(point)
            vertices.append(f"{x},{y}")
        ET.SubElement(group, "polygon", points=" ".join(vertices), fill="#f1f6fa")

        if not show_rooms and not show_areas:
            continue
        center, space = _room_label_position(points)
        if center is None:
            continue
        x, y = drawing.position(center)
        labels = []
        if show_rooms:
            if room.name:
                labels.append(room.name)
            labels.append(room.room_id)
        if show_areas:
            labels.append(_number(plan.get_room_area(room.room_id)) + " m²")

        size = min(20, space * drawing.scale / 3)
        if len(labels) == 3 and plan.openings:
            size = min(size, space * drawing.scale / 4)
        if sensor_position is not None and center.distance_to(sensor_position) * drawing.scale < 80:
            offset = min(100, space * drawing.scale / 2)
            if sensor_position.y > center.y:
                y += offset
            else:
                y -= offset
        y -= (len(labels) - 1) * size * 0.7
        for label in labels:
            font_size = min(size, 2.4 * space * drawing.scale / len(label))
            _text(group, x, y + font_size * 0.35, label, font_size, TEXT_COLOR,
                  bold=(label == room.name))
            y += size * 1.4


def _draw_walls(root, plan, drawing, show_wall_ids, show_lengths):
    group = ET.SubElement(root, "g", id="walls")
    for segment in build_measurement_geometry(plan):
        start = drawing.position(segment.start)
        end = drawing.position(segment.end)
        line = _line(group, start, end, WALL_COLOR, 5)
        line.set("data-wall", segment.wall_id)

    if not show_wall_ids and not show_lengths:
        return
    labels = ET.SubElement(root, "g", id="wall-labels")
    for wall in build_walls(plan).values():
        parts = []
        if show_wall_ids:
            parts.append(wall.wall_id)
        if show_lengths:
            parts.append(_number(get_wall_length(plan, wall)) + " m")
        first = plan.get_point(wall.start_id)
        last = plan.get_point(wall.end_id)
        x, y = drawing.position(first + (last - first) / 2)

        width = abs(first.x - last.x)
        height = abs(first.y - last.y)
        if width >= height:
            label = " · ".join(parts)
            half_text_width = 4 * len(label)
            extra_space = half_text_width * height / width
            if y < drawing.center_y:
                y -= 13 + extra_space
            else:
                y += 24 + extra_space
            _text(labels, x, y, label, 15, TEXT_COLOR)
        else:
            extra_space = 10 * len(parts) * width / height
            for index in range(len(parts)):
                offset = (index - (len(parts) - 1) / 2) * 19
                _text(labels, x - 13 - extra_space, y + 5 + offset, parts[index], 15, TEXT_COLOR, "end")


def _draw_openings(root, plan, drawing):
    group = ET.SubElement(root, "g", id="openings")
    for opening in plan.openings.values():
        first, last = get_opening_points(plan, opening)
        if opening.is_open:
            line = _line(group, drawing.position(first), drawing.position(last), DOOR_COLOR, 2)
            line.set("stroke-dasharray", "6 5")

        x, y = drawing.position(first + (last - first) / 2)
        label = opening.opening_id
        if not opening.is_open:
            label += " (zu)"
        angle = math.degrees(math.atan2(first.y - last.y, last.x - first.x))
        if angle >= 90:
            angle -= 180
        elif angle < -90:
            angle += 180

        if abs(angle) <= 45:
            below = y < drawing.center_y
        else:
            below = angle < 0
        label_y = y + 19 if below else y - 9
        text = _text(group, x, label_y, label, 14, DOOR_COLOR)
        if angle != 0:
            text.set("transform", f"rotate({angle} {x} {y})")


def _draw_points(root, plan, drawing):
    group = ET.SubElement(root, "g", id="points")
    for point_id, point in plan.points.items():
        x, y = drawing.position(point)
        circle = ET.SubElement(group, "circle", cx=str(x), cy=str(y), r="5", fill=POINT_COLOR)
        circle.set("stroke", "white")
        circle.set("stroke-width", "1.5")

        if y >= drawing.bottom - 1:
            y += 25
        elif y <= drawing.top + 1:
            y -= 14
        else:
            offset = 12 + 4 * len(point_id)
            x += offset if x >= drawing.center_x else -offset
            y += 23 if y >= drawing.center_y else -13
        label = _text(group, x, y, point_id, 15, POINT_COLOR)
        label.set("paint-order", "stroke")
        label.set("stroke", "white")
        label.set("stroke-width", "3")


def _draw_header_and_scale(root, plan, drawing, show_areas, show_openings):
    group = ET.SubElement(root, "g", id="info")
    _text(group, 40, 45, "Grundriss " + plan.floor_plan_id, 25, WALL_COLOR, "start", True)
    if show_areas:
        area = _number(plan.get_total_area())
        _text(group, 960, 45, "Gesamtfläche  " + area + " m²", 19, TEXT_COLOR, "end")
    _line(group, (40, 67), (960, 67), "#ced9e2", 1)

    y = drawing.height - 38
    _line(group, (40, y), (74, y), WALL_COLOR, 5)
    _text(group, 86, y + 5, "Messbare Wand", 16, TEXT_COLOR, "start")
    if show_openings and any(opening.is_open for opening in plan.openings.values()):
        line = _line(group, (260, y), (294, y), DOOR_COLOR, 2)
        line.set("stroke-dasharray", "6 5")
        _text(group, 306, y + 5, "Offener Durchgang", 16, TEXT_COLOR, "start")

    meters = 1
    while meters * drawing.scale > 200:
        meters /= 10
    while meters * drawing.scale < 20:
        meters *= 10
    x = 960 - meters * drawing.scale
    _line(group, (x, y), (960, y), WALL_COLOR, 2)
    for end in (x, 960):
        _line(group, (end, y - 5), (end, y + 5), WALL_COLOR, 2)
    _text(group, x - 12, y + 5, f"{meters:g} m", 16, TEXT_COLOR, "end")


def _create_drawing(plan, show_rooms, show_areas, show_openings, extra_height=0,
                    sensor_position=None, extra_points=None):
    require_valid_floor_plan(plan)
    drawing = _Drawing(plan, extra_points)
    drawing.height += extra_height
    root = ET.Element("svg", {
        "xmlns": "http://www.w3.org/2000/svg",
        "width": "1000", "height": str(drawing.height),
        "viewBox": f"0 0 1000 {drawing.height}",
        "font-family": "Helvetica, Arial, sans-serif",
    })
    ET.SubElement(root, "title").text = "Grundriss " + plan.floor_plan_id
    ET.SubElement(root, "rect", width="1000", height=str(drawing.height), fill="white")
    _draw_header_and_scale(root, plan, drawing, show_areas, show_openings)
    _draw_rooms(root, plan, drawing, show_rooms, show_areas, sensor_position)
    return root, drawing


def _draw_details(root, plan, drawing, show_points, show_wall_ids, show_openings, show_lengths):
    _draw_walls(root, plan, drawing, show_wall_ids, show_lengths)
    if show_openings:
        _draw_openings(root, plan, drawing)
    if show_points:
        _draw_points(root, plan, drawing)


def floor_plan_to_svg(plan, show_points=True, show_wall_ids=True, show_rooms=True,
                      show_areas=True, show_openings=True, show_lengths=False):
    root, drawing = _create_drawing(plan, show_rooms, show_areas, show_openings)
    _draw_details(root, plan, drawing, show_points, show_wall_ids, show_openings, show_lengths)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode")


def save_floor_plan_svg(plan, path, show_points=True, show_wall_ids=True, show_rooms=True,
                        show_areas=True, show_openings=True, show_lengths=False):
    text = floor_plan_to_svg(plan, show_points, show_wall_ids, show_rooms,
                             show_areas, show_openings, show_lengths)
    Path(path).write_text(text + "\n", encoding="utf-8")
