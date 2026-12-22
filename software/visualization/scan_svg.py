from pathlib import Path
import xml.etree.ElementTree as ET

from software.sensor_simulation.measurement import Measurement, ReferenceMeasurement, get_measurement_point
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
MEASURED_COLOR = "#cd303f"
SENSOR_COLOR = "#ea630e"
INVALID_COLOR = "#687789"


def _match_references(measurements, references):
    if not references or len(measurements) != len(references):
        raise ValueError("Referenzmessungen fehlen oder sind unvollständig.")

    by_id = {}
    for reference in references:
        if not isinstance(reference, ReferenceMeasurement):
            raise ValueError("Ungültige Referenzmessung.")
        if reference.measurement_id in by_id:
            raise ValueError("Doppelte Referenz-ID.")
        by_id[reference.measurement_id] = reference

    seen = set()
    for measurement in measurements:
        if measurement.measurement_id in seen:
            raise ValueError("Doppelte Mess-ID.")
        seen.add(measurement.measurement_id)
        reference = by_id.get(measurement.measurement_id)
        if reference is None or reference.timestamp != measurement.timestamp:
            raise ValueError("Referenz passt nicht zur Messung.")
    return by_id


def _draw_rays(root, rays, reference=False):
    if reference:
        group = ET.SubElement(root, "g", id="reference-rays")
    else:
        group = ET.SubElement(root, "g", id="rays")
    for measurement, start, end in rays:
        if reference:
            line = _line(group, start, end, HIT_COLOR, 1.5)
            line.set("stroke-dasharray", "6 5")
        else:
            line = _line(group, start, end, RAY_COLOR, 1.5)
            line.set("stroke-opacity", "0.68")
        line.set("data-measurement", str(measurement.measurement_id))


def _draw_deviations(root, drawing, rays, by_id):
    group = ET.SubElement(root, "g", id="deviations")
    for measurement, start, end in rays:
        hit = by_id[measurement.measurement_id].hit
        if hit is not None:
            line = _line(group, drawing.position(hit.point), end, MEASURED_COLOR, 1.5)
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


def _draw_hits(root, rays, name, color, radius):
    group = ET.SubElement(root, "g", id=name)
    for measurement, start, end in rays:
        x, y = end
        dot = ET.SubElement(group, "circle", cx=str(x), cy=str(y), r=str(radius), fill=color)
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


def _draw_legend(root, drawing, valid_count, total, comparison):
    group = ET.SubElement(root, "g", id="scan-info")
    y = drawing.height - 80
    if root.find("g[@id='sensor']") is not None:
        ET.SubElement(group, "circle", cx="57", cy=str(y), r="6", fill=SENSOR_COLOR)
        _text(group, 86, y + 5, "Sensor und Startwinkel", 16, TEXT_COLOR, "start")
    if root.find("g[@id='rays']") is not None:
        _line(group, (285, y), (319, y), RAY_COLOR, 2)
        _text(group, 331, y + 5, "Messstrahl", 16, TEXT_COLOR, "start")
    if root.find("g[@id='hits']") is not None:
        color = MEASURED_COLOR if comparison else HIT_COLOR
        label = "Messpunkt" if comparison else "Treffer"
        ET.SubElement(group, "circle", cx="464", cy=str(y), r="5", fill=color)
        _text(group, 483, y + 5, label, 16, TEXT_COLOR, "start")
    if root.find("g[@id='invalid-rays']") is not None:
        line = _line(group, (600, y), (634, y), INVALID_COLOR, 2)
        line.set("stroke-dasharray", "5 4")
        _text(group, 646, y + 5, "Ungültig", 16, TEXT_COLOR, "start")
    _text(group, 960, y + 5, f"{valid_count} von {total} gültig", 16, TEXT_COLOR, "end", True)

    y -= 42
    if root.find("g[@id='reference-hits']") is not None:
        ET.SubElement(group, "circle", cx="57", cy=str(y), r="6", fill=HIT_COLOR)
        _text(group, 86, y + 5, "Referenzpunkt", 16, TEXT_COLOR, "start")
    if root.find("g[@id='reference-rays']") is not None:
        line = _line(group, (285, y), (319, y), HIT_COLOR, 2)
        line.set("stroke-dasharray", "6 5")
        _text(group, 331, y + 5, "Referenzstrahl", 16, TEXT_COLOR, "start")
    if root.find("g[@id='deviations']") is not None:
        _line(group, (447, y), (481, y), MEASURED_COLOR, 1.5)
        _text(group, 493, y + 5, "Abweichung", 16, TEXT_COLOR, "start")


def scan_to_svg(plan, measurements, show_rays=True, show_hits=True, show_sensor=True,
                show_invalid=False, show_rooms=False, show_areas=False, show_wall_ids=False,
                show_points=False, show_openings=True, show_distances=False, references=None,
                show_reference_hits=False, show_reference_rays=False, show_deviations=False):
    if not measurements:
        raise ValueError("Keine Messungen vorhanden.")

    points = []
    valid = []
    invalid = []
    for measurement in measurements:
        if not isinstance(measurement, Measurement):
            raise ValueError("Ungültige Messung.")
        point = get_measurement_point(measurement)
        if point is None:
            invalid.append(measurement)
        else:
            valid.append((measurement, point))
            points.append(point)

    comparison = show_reference_hits or show_reference_rays or show_deviations
    extra_height = 42
    if comparison:
        by_id = _match_references(measurements, references)
        extra_height = 84

    start_pose = measurements[0].pose
    root, drawing = _create_drawing(
        plan, show_rooms, show_areas, show_openings, extra_height=extra_height,
        sensor_position=start_pose.position if show_sensor else None, extra_points=points
    )
    root.find("title").text = "Stationärer Scan " + plan.floor_plan_id
    if not show_areas:
        label = "Messung und Referenz" if comparison else "Stationärer Scan"
        _text(root, 960, 45, label, 19, TEXT_COLOR, "end")

    rays = []
    for measurement, point in valid:
        start = drawing.position(measurement.pose.position)
        rays.append((measurement, start, drawing.position(point)))

    reference_rays = []
    if show_reference_hits or show_reference_rays:
        for measurement in measurements:
            reference = by_id[measurement.measurement_id]
            if reference.hit is not None:
                start = drawing.position(reference.true_pose.position)
                end = drawing.position(reference.hit.point)
                reference_rays.append((reference, start, end))

    if show_rays:
        _draw_rays(root, rays)
    if show_reference_rays:
        _draw_rays(root, reference_rays, reference=True)
    if show_invalid and invalid:
        _draw_invalid(root, drawing, invalid)
    if show_rooms or show_areas:
        _draw_room_labels(root)
    _draw_details(root, plan, drawing, show_points, show_wall_ids, show_openings, False)
    if show_deviations:
        _draw_deviations(root, drawing, rays, by_id)
    if show_reference_hits:
        _draw_hits(root, reference_rays, "reference-hits", HIT_COLOR, 7)
    if show_hits:
        color = MEASURED_COLOR if comparison else HIT_COLOR
        _draw_hits(root, rays, "hits", color, 4.5)
    if show_distances:
        _draw_distances(root, rays)
    if show_sensor:
        _draw_sensor(root, drawing, start_pose)
    _draw_legend(root, drawing, len(rays), len(measurements), comparison)

    ET.indent(root)
    return ET.tostring(root, encoding="unicode")


def save_scan_svg(plan, measurements, path, show_rays=True, show_hits=True, show_sensor=True,
                  show_invalid=False, show_rooms=False, show_areas=False, show_wall_ids=False,
                  show_points=False, show_openings=True, show_distances=False, references=None,
                  show_reference_hits=False, show_reference_rays=False, show_deviations=False):
    text = scan_to_svg(plan, measurements, show_rays, show_hits, show_sensor, show_invalid,
                       show_rooms, show_areas, show_wall_ids, show_points, show_openings,
                       show_distances, references, show_reference_hits, show_reference_rays,
                       show_deviations)
    Path(path).write_text(text + "\n", encoding="utf-8")
