from pathlib import Path
import xml.etree.ElementTree as ET

from software.sensor_simulation.measurement import Measurement, ReferenceMeasurement, get_measurement_point
from software.sensor_simulation.raycasting import get_direction
from software.sensor_simulation.trajectory import build_trajectory, get_movement_angle, require_valid_path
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
PATH_COLOR = "#7040bd"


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


def _arrow(group, x, y, angle):
    arrow = ET.SubElement(group, "path", d="M -10 -6 L 3 0 L -10 6 Z", fill=PATH_COLOR)
    arrow.set("transform", f"translate({x} {y}) rotate({-angle})")
    arrow.set("stroke", "white")
    arrow.set("stroke-width", "1")


def _draw_path(root, drawing, waypoints):
    group = ET.SubElement(root, "g", id="flight-path")
    arrows = ET.Element("g", id="flight-directions")
    for index in range(1, len(waypoints)):
        start = waypoints[index - 1].position
        end = waypoints[index].position
        _line(group, drawing.position(start), drawing.position(end), PATH_COLOR, 3)
        if start.distance_to(end) * drawing.scale > 40:
            x, y = drawing.position(start + (end - start) * 0.6)
            _arrow(arrows, x, y, get_movement_angle(start, end))
    return arrows


def _draw_waypoints(root, drawing, waypoints, pose_view):
    group = ET.SubElement(root, "g", id="waypoints")
    for index, point in enumerate(waypoints):
        x, y = drawing.position(point.position)
        if index == len(waypoints) - 1:
            size = 14
            if point.position == waypoints[0].position:
                size = 26
            marker = ET.SubElement(group, "rect", x=str(x - size / 2), y=str(y - size / 2),
                                   width=str(size), height=str(size), fill=PATH_COLOR)
        else:
            color = SENSOR_COLOR if index == 0 and not pose_view else PATH_COLOR
            marker = ET.SubElement(group, "circle", cx=str(x), cy=str(y), r="7", fill=color)
        marker.set("stroke", "white")
        marker.set("stroke-width", "2")
        marker.set("data-waypoint", str(index + 1))


def _draw_positions(root, drawing, measurements, color, references=None):
    name = "measurement-positions" if references is None else "true-positions"
    group = ET.SubElement(root, "g", id=name)
    for measurement in measurements:
        position = measurement.pose.position
        if references is not None:
            position = references[measurement.measurement_id].true_pose.position
        x, y = drawing.position(position)
        dot = ET.SubElement(group, "circle", cx=str(x), cy=str(y), r="3.5", fill=color)
        dot.set("stroke", "white")
        dot.set("data-measurement", str(measurement.measurement_id))


def _draw_estimated_path(root, drawing, measurements):
    group = ET.SubElement(root, "g", id="estimated-path")
    points = []
    for measurement in measurements:
        x, y = drawing.position(measurement.pose.position)
        points.append(f"{x},{y}")
    if len(set(points)) == 1:
        ET.SubElement(group, "circle", cx=str(x), cy=str(y), r="4", fill=SENSOR_COLOR)
        return
    path = ET.SubElement(group, "polyline", points=" ".join(points), fill="none", stroke=SENSOR_COLOR)
    path.set("stroke-width", "3")
    path.set("stroke-dasharray", "8 5")
    path.set("stroke-linejoin", "round")


def _draw_pose_deviations(root, drawing, measurements, references):
    group = ET.SubElement(root, "g", id="pose-deviations")
    for measurement in measurements:
        reference = references[measurement.measurement_id]
        start = drawing.position(reference.true_pose.position)
        end = drawing.position(measurement.pose.position)
        line = _line(group, start, end, SENSOR_COLOR, 1.5)
        line.set("stroke-opacity", "0.65")
        line.set("data-measurement", str(measurement.measurement_id))


def _draw_turns(root, drawing, waypoints, start_angle):
    trajectory = build_trajectory(waypoints, start_angle_deg=start_angle)
    group = ET.Element("g", id="turns")
    for index in range(1, len(trajectory)):
        first = trajectory[index - 1].pose
        last = trajectory[index].pose
        turn = last.yaw_deg - first.yaw_deg
        if turn == 0:
            continue

        # Bei ganzen Drehungen bleibt Platz für die Pfeilspitze.
        sign = 1 if turn > 0 else -1
        angle = turn
        if abs(turn) >= 360:
            angle = sign * 320
        x, y = drawing.position(first.position)
        start = get_direction(first.yaw_deg)
        end = get_direction(first.yaw_deg + angle)
        x1 = x + 24 * start.x
        y1 = y - 24 * start.y
        x2 = x + 24 * end.x
        y2 = y - 24 * end.y
        large = 1 if abs(angle) > 180 else 0
        clockwise = 1 if turn < 0 else 0
        path = f"M {x1} {y1} A 24 24 0 {large} {clockwise} {x2} {y2}"
        arc = ET.SubElement(group, "path", d=path, fill="none", stroke=PATH_COLOR)
        arc.set("stroke-width", "2.5")
        arc.set("data-turn-deg", str(turn))
        ET.SubElement(arc, "title").text = _number(turn) + "°"
        _arrow(group, x2, y2, first.yaw_deg + angle + sign * 90)
    if len(group) > 0:
        root.append(group)


def _draw_path_legend(root, drawing, pose_view):
    group = ET.SubElement(root, "g", id="flight-info")
    y = drawing.bottom + 77
    if root.find("g[@id='flight-path']") is not None:
        _line(group, (40, y), (74, y), PATH_COLOR, 3)
        _arrow(group, 66, y, 0)
        _text(group, 86, y + 5, "Flugweg", 16, TEXT_COLOR, "start")
    if root.find("g[@id='waypoints']") is not None:
        ET.SubElement(group, "circle", cx="207", cy=str(y), r="6", fill=PATH_COLOR)
        _text(group, 225, y + 5, "Wegpunkt", 16, TEXT_COLOR, "start")
        ET.SubElement(group, "rect", x="350", y=str(y - 6), width="12", height="12", fill=PATH_COLOR)
        _text(group, 375, y + 5, "Ziel", 16, TEXT_COLOR, "start")
    if root.find("g[@id='measurement-positions']") is not None:
        color = SENSOR_COLOR if pose_view else PATH_COLOR
        label = "Geschätzte Position" if pose_view else "Messposition"
        ET.SubElement(group, "circle", cx="483", cy=str(y), r="3.5", fill=color)
        _text(group, 500, y + 5, label, 16, TEXT_COLOR, "start")
    if root.find("g[@id='turns']") is not None:
        _text(group, 677, y + 7, "↻", 23, PATH_COLOR)
        _text(group, 697, y + 5, "Drehung im Stand", 16, TEXT_COLOR, "start")


def _draw_pose_legend(root, drawing):
    group = ET.SubElement(root, "g", id="pose-info")
    y = drawing.bottom + 77
    if root.find("g[@id='flight-info']") is not None:
        y += 42
    if root.find("g[@id='estimated-path']") is not None:
        line = _line(group, (40, y), (74, y), SENSOR_COLOR, 3)
        line.set("stroke-dasharray", "8 5")
        _text(group, 86, y + 5, "Geschätzter Weg", 16, TEXT_COLOR, "start")
    if root.find("g[@id='true-positions']") is not None:
        ET.SubElement(group, "circle", cx="300", cy=str(y), r="3.5", fill=PATH_COLOR)
        _text(group, 316, y + 5, "Wahre Position", 16, TEXT_COLOR, "start")
    if root.find("g[@id='pose-deviations']") is not None:
        _line(group, (500, y), (534, y), SENSOR_COLOR, 1.5)
        _text(group, 546, y + 5, "Positionsfehler", 16, TEXT_COLOR, "start")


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
                show_reference_hits=False, show_reference_rays=False, show_deviations=False,
                waypoints=None, show_path=True, show_waypoints=True,
                show_measurement_positions=False, show_turns=False, show_estimated_path=False,
                show_true_positions=False, show_pose_deviations=False):
    if not measurements:
        raise ValueError("Keine Messungen vorhanden.")

    points = []
    valid = []
    invalid = []
    for measurement in measurements:
        if not isinstance(measurement, Measurement):
            raise ValueError("Ungültige Messung.")
        points.append(measurement.pose.position)
        point = get_measurement_point(measurement)
        if point is None:
            invalid.append(measurement)
        else:
            valid.append((measurement, point))
            points.append(point)

    comparison = show_reference_hits or show_reference_rays or show_deviations
    pose_view = show_estimated_path or show_true_positions or show_pose_deviations
    by_id = None
    use_true_angle = waypoints is not None and show_turns and references is not None
    if comparison or show_true_positions or show_pose_deviations or use_true_angle:
        by_id = _match_references(measurements, references)

    extra_height = 84 if comparison else 42
    if waypoints is not None:
        require_valid_path(plan, waypoints)
    path_visible = waypoints is not None and (show_path or show_waypoints or show_turns)
    if path_visible or show_measurement_positions:
        extra_height += 42
    if pose_view:
        extra_height += 42

    start_pose = measurements[0].pose
    root, drawing = _create_drawing(
        plan, show_rooms, show_areas, show_openings, extra_height=extra_height,
        sensor_position=start_pose.position if show_sensor else None, extra_points=points
    )
    title = "Stationärer Scan"
    if waypoints is not None:
        title = "Flugweg und Messungen"
    root.find("title").text = title + " " + plan.floor_plan_id
    if not show_areas:
        label = "Messung und Referenz" if comparison else title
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
    arrows = None
    if waypoints is not None and show_path and len(waypoints) > 1:
        arrows = _draw_path(root, drawing, waypoints)
    if show_pose_deviations:
        _draw_pose_deviations(root, drawing, measurements, by_id)
    if show_estimated_path:
        _draw_estimated_path(root, drawing, measurements)
    if show_true_positions:
        _draw_positions(root, drawing, measurements, PATH_COLOR, by_id)
    if show_measurement_positions:
        color = SENSOR_COLOR if pose_view else PATH_COLOR
        _draw_positions(root, drawing, measurements, color)
    if arrows is not None:
        root.append(arrows)
    if waypoints is not None and show_turns:
        start_angle = start_pose.yaw_deg
        if by_id is not None:
            start_angle = by_id[measurements[0].measurement_id].true_pose.yaw_deg
        _draw_turns(root, drawing, waypoints, start_angle)
    if waypoints is not None and show_waypoints:
        _draw_waypoints(root, drawing, waypoints, pose_view)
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
    if path_visible or show_measurement_positions:
        _draw_path_legend(root, drawing, pose_view)
    if pose_view:
        _draw_pose_legend(root, drawing)

    ET.indent(root)
    return ET.tostring(root, encoding="unicode")


def save_scan_svg(plan, measurements, path, show_rays=True, show_hits=True, show_sensor=True,
                  show_invalid=False, show_rooms=False, show_areas=False, show_wall_ids=False,
                  show_points=False, show_openings=True, show_distances=False, references=None,
                  show_reference_hits=False, show_reference_rays=False, show_deviations=False,
                  waypoints=None, show_path=True, show_waypoints=True,
                  show_measurement_positions=False, show_turns=False, show_estimated_path=False,
                  show_true_positions=False, show_pose_deviations=False):
    text = scan_to_svg(plan, measurements, show_rays, show_hits, show_sensor, show_invalid,
                       show_rooms, show_areas, show_wall_ids, show_points, show_openings,
                       show_distances, references, show_reference_hits, show_reference_rays,
                       show_deviations, waypoints, show_path, show_waypoints,
                       show_measurement_positions, show_turns, show_estimated_path,
                       show_true_positions, show_pose_deviations)
    Path(path).write_text(text + "\n", encoding="utf-8")
