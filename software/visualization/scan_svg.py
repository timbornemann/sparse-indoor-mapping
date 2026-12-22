from pathlib import Path
import xml.etree.ElementTree as ET

from software.sensor_simulation.measurement import Measurement, get_measurement_point
from software.sensor_simulation.raycasting import get_direction
from software.visualization.floor_plan_svg import (
    TEXT_COLOR,
    _create_drawing,
    _draw_details,
    _line,
    _number,
    _text,
)


RAY_COLOR = "#2676d8"
HIT_COLOR = "#008558"
SENSOR_COLOR = "#ea630e"
INVALID_COLOR = "#687789"


def _draw_rays(root, rays):
    group = ET.SubElement(root, "g", id="rays")
    for measurement, start, end in rays:
        line = _line(group, start, end, RAY_COLOR, 1.5)
        line.set("stroke-opacity", "0.68")
        line.set("data-measurement", str(measurement.measurement_id))


def _draw_invalid(root, drawing, invalid):
    group = ET.SubElement(root, "g", id="invalid-rays")
    for measurement in invalid:
        x, y = drawing.position(measurement.pose.position)
        direction = get_direction(measurement.pose.yaw_deg)
        # Ohne Entfernung zeigen wir nur die Richtung mit einem kurzen Strich.
        end = (x + 60 * direction.x, y - 60 * direction.y)
        line = _line(group, (x, y), end, INVALID_COLOR, 2)
        line.set("stroke-dasharray", "5 4")
        line.set("data-measurement", str(measurement.measurement_id))
        line.set("data-status", measurement.status)


def _draw_hits(root, rays):
    group = ET.SubElement(root, "g", id="hits")
    for measurement, start, end in rays:
        x, y = end
        dot = ET.SubElement(group, "circle", cx=str(x), cy=str(y), r="4.5", fill=HIT_COLOR)
        dot.set("stroke", "white")
        dot.set("stroke-width", "1.3")
        dot.set("data-measurement", str(measurement.measurement_id))


def _draw_sensor(root, drawing, pose):
    group = ET.SubElement(root, "g", id="sensor")
    x, y = drawing.position(pose.position)
    group.set("transform", f"translate({x} {y}) rotate({-pose.yaw_deg % 360})")
    arrow = ET.SubElement(group, "path", d="M 0 -3 H 22 V -8 L 37 0 L 22 8 V 3 H 0 Z")
    arrow.set("fill", SENSOR_COLOR)
    arrow.set("stroke", "white")
    arrow.set("stroke-width", "1.5")
    dot = ET.SubElement(group, "circle", cx="0", cy="0", r="9", fill=SENSOR_COLOR)
    dot.set("stroke", "white")
    dot.set("stroke-width", "2")


def _draw_room_labels(root):
    rooms = root.find("g[@id='rooms']")
    labels = ET.SubElement(root, "g", id="room-labels")
    for text in rooms.findall("text"):
        rooms.remove(text)
        text.set("paint-order", "stroke")
        text.set("stroke", "white")
        text.set("stroke-width", "4")
        labels.append(text)


def _label_fits(x, y, positions):
    for other_x, other_y in positions:
        if abs(x - other_x) < 56 and abs(y - other_y) < 19:
            return False
    return True


def _draw_distances(root, rays):
    group = ET.SubElement(root, "g", id="distances")
    positions = []
    for measurement, start, end in rays:
        x = start[0] + (end[0] - start[0]) * 0.7
        y = start[1] + (end[1] - start[1]) * 0.7
        if not _label_fits(x, y, positions):
            continue
        positions.append((x, y))
        label = _number(measurement.distance) + " m"
        text = _text(group, x, y + 5, label, 14, TEXT_COLOR)
        text.set("data-measurement", str(measurement.measurement_id))
        text.set("paint-order", "stroke")
        text.set("stroke", "white")
        text.set("stroke-width", "4")


def _draw_legend(root, drawing, valid_count, total):
    group = ET.SubElement(root, "g", id="scan-info")
    y = drawing.height - 80
    if root.find("g[@id='sensor']") is not None:
        ET.SubElement(group, "circle", cx="57", cy=str(y), r="6", fill=SENSOR_COLOR)
        _text(group, 86, y + 5, "Sensor und Startwinkel", 16, TEXT_COLOR, "start")
    if root.find("g[@id='rays']") is not None:
        _line(group, (285, y), (319, y), RAY_COLOR, 2)
        _text(group, 331, y + 5, "Messstrahl", 16, TEXT_COLOR, "start")
    if root.find("g[@id='hits']") is not None:
        ET.SubElement(group, "circle", cx="464", cy=str(y), r="5", fill=HIT_COLOR)
        _text(group, 483, y + 5, "Treffer", 16, TEXT_COLOR, "start")
    if root.find("g[@id='invalid-rays']") is not None:
        line = _line(group, (600, y), (634, y), INVALID_COLOR, 2)
        line.set("stroke-dasharray", "5 4")
        _text(group, 646, y + 5, "Ungültig", 16, TEXT_COLOR, "start")
    _text(group, 960, y + 5, f"{valid_count} von {total} gültig", 16, TEXT_COLOR, "end", True)


def scan_to_svg(plan, measurements, show_rays=True, show_hits=True, show_sensor=True,
                show_invalid=False, show_rooms=False, show_areas=False, show_wall_ids=False,
                show_points=False, show_openings=True, show_distances=False):
    if not measurements:
        raise ValueError("Keine Messungen vorhanden.")

    for measurement in measurements:
        if not isinstance(measurement, Measurement):
            raise ValueError("Ungültige Messung.")

    start_pose = measurements[0].pose
    root, drawing = _create_drawing(
        plan, show_rooms, show_areas, show_openings, extra_height=42,
        sensor_position=start_pose.position if show_sensor else None
    )
    root.find("title").text = "Stationärer Scan " + plan.floor_plan_id
    if not show_areas:
        _text(root, 960, 45, "Stationärer Scan", 19, TEXT_COLOR, "end")

    rays = []
    invalid = []
    for measurement in measurements:
        point = get_measurement_point(measurement)
        if point is None:
            invalid.append(measurement)
        else:
            start = drawing.position(measurement.pose.position)
            end = drawing.position(point)
            rays.append((measurement, start, end))

    if show_rays:
        _draw_rays(root, rays)
    if show_invalid and invalid:
        _draw_invalid(root, drawing, invalid)
    if show_rooms or show_areas:
        _draw_room_labels(root)
    _draw_details(root, plan, drawing, show_points, show_wall_ids, show_openings, False)
    if show_hits:
        _draw_hits(root, rays)
    if show_distances:
        _draw_distances(root, rays)
    if show_sensor:
        _draw_sensor(root, drawing, start_pose)
    _draw_legend(root, drawing, len(rays), len(measurements))

    ET.indent(root)
    return ET.tostring(root, encoding="unicode")


def save_scan_svg(plan, measurements, path, show_rays=True, show_hits=True, show_sensor=True,
                  show_invalid=False, show_rooms=False, show_areas=False, show_wall_ids=False,
                  show_points=False, show_openings=True, show_distances=False):
    text = scan_to_svg(plan, measurements, show_rays, show_hits, show_sensor, show_invalid,
                       show_rooms, show_areas, show_wall_ids, show_points, show_openings,
                       show_distances)
    Path(path).write_text(text + "\n", encoding="utf-8")
