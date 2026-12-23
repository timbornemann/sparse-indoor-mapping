import math

from software.sensor_simulation.pose import Pose, is_valid_position
from software.sensor_simulation.sensor_errors import _check_number
from software.shared.geometry.openings import WallSegment, build_measurement_geometry
from software.shared.geometry.segment import IntersectionKind, segment_intersection
from software.shared.geometry.tolerance import points_close
from software.shared.geometry.vector import Vector2
from software.shared.geometry.walls import build_walls


class Waypoint:
    def __init__(self, position, turn_deg=0, pause_s=0):
        if not isinstance(position, Vector2):
            raise ValueError("Ungültige Wegpunktposition.")
        _check_number(turn_deg, "Drehwinkel")
        _check_number(pause_s, "Pausendauer")
        if pause_s < 0:
            raise ValueError("Pause darf nicht negativ sein.")

        self.position = position
        self.turn_deg = turn_deg
        self.pause_s = pause_s


class TimedPose:
    def __init__(self, timestamp, pose):
        _check_number(timestamp, "Zeitpunkt")
        if timestamp < 0:
            raise ValueError("Zeitpunkt darf nicht negativ sein.")
        if not isinstance(pose, Pose):
            raise ValueError("Ungültige Sensorpose.")

        self.timestamp = timestamp
        self.pose = pose


def get_movement_angle(start, end):
    direction = end - start
    return math.degrees(direction.angle())


def get_turn_angle(current_angle_deg, target_angle_deg):
    _check_number(current_angle_deg, "Startwinkel")
    _check_number(target_angle_deg, "Zielwinkel")
    angle = (target_angle_deg - current_angle_deg + 180) % 360 - 180

    # Bei einer Kehrtwende drehen wir einheitlich nach rechts.
    if math.isclose(abs(angle), 180, rel_tol=0, abs_tol=1e-12):
        return -180
    if abs(angle) < 1e-12:
        return 0
    return angle


def build_movement_boundaries(plan, segments=None):
    if segments is None:
        segments = build_measurement_geometry(plan)

    # Auch offene Außenwände begrenzen den Flugbereich.
    boundaries = []
    exterior_ids = set()
    for wall in build_walls(plan).values():
        if wall.is_exterior():
            start = plan.get_point(wall.start_id)
            end = plan.get_point(wall.end_id)
            boundaries.append(WallSegment(start, end, wall.wall_id))
            exterior_ids.add(wall.wall_id)

    for segment in segments:
        if segment.wall_id not in exterior_ids:
            boundaries.append(segment)
    return boundaries


def _check_waypoints(waypoints):
    if not isinstance(waypoints, (list, tuple)) or not waypoints:
        raise ValueError("Wegpunkte fehlen.")
    previous = None
    for point in waypoints:
        if not isinstance(point, Waypoint):
            raise ValueError("Ungültiger Wegpunkt.")
        if previous is not None and points_close(previous.position, point.position):
            raise ValueError("Aufeinanderfolgende Wegpunkte sind gleich.")
        previous = point

    if len(waypoints) == 1 and waypoints[0].turn_deg == 0 and waypoints[0].pause_s == 0:
        raise ValueError("Drehung oder Pause fehlt.")


def require_valid_path(plan, waypoints, boundaries=None):
    _check_waypoints(waypoints)
    if boundaries is None:
        boundaries = build_movement_boundaries(plan)

    for point in waypoints:
        if not is_valid_position(plan, point.position, boundaries):
            raise ValueError("Ungültige Wegpunktposition.")

    for index in range(1, len(waypoints)):
        start = waypoints[index - 1].position
        end = waypoints[index].position
        for wall in boundaries:
            result = segment_intersection(start, end, wall.start, wall.end)
            if result.kind != IntersectionKind.NONE:
                raise ValueError("Flugweg berührt eine Wand.")


def _add_pose(trajectory, duration, position, angle):
    timestamp = trajectory[-1].timestamp + duration
    if timestamp <= trajectory[-1].timestamp:
        raise ValueError("Abschnittsdauer zu kurz.")
    trajectory.append(TimedPose(timestamp, Pose(position, angle)))


def build_trajectory(waypoints, speed=0.5, turn_speed_deg_s=90, start_angle_deg=None):
    _check_waypoints(waypoints)
    _check_number(speed, "Fluggeschwindigkeit")
    _check_number(turn_speed_deg_s, "Drehgeschwindigkeit")
    if speed <= 0 or turn_speed_deg_s <= 0:
        raise ValueError("Geschwindigkeiten müssen positiv sein.")

    angle = start_angle_deg
    if angle is None:
        angle = 0
        if len(waypoints) > 1:
            angle = get_movement_angle(waypoints[0].position, waypoints[1].position)

    trajectory = [TimedPose(0, Pose(waypoints[0].position, angle))]
    for index in range(len(waypoints)):
        point = waypoints[index]
        position = point.position

        # Gewünschte Zusatzdrehungen bleiben auch über 360° vollständig erhalten.
        if point.turn_deg != 0:
            angle += point.turn_deg
            duration = abs(point.turn_deg) / turn_speed_deg_s
            _add_pose(trajectory, duration, position, angle)

        if point.pause_s > 0:
            _add_pose(trajectory, point.pause_s, position, angle)

        if index == len(waypoints) - 1:
            break

        target = waypoints[index + 1].position
        target_angle = get_movement_angle(position, target)
        turn = get_turn_angle(angle, target_angle)
        if turn != 0:
            angle += turn
            _add_pose(trajectory, abs(turn) / turn_speed_deg_s, position, angle)

        duration = position.distance_to(target) / speed
        _add_pose(trajectory, duration, target, angle)

    return trajectory


def interpolate_pose(start, end, timestamp):
    _check_number(timestamp, "Zeitpunkt")
    if start.timestamp >= end.timestamp:
        raise ValueError("Ungültiger Zeitabschnitt.")
    if timestamp < start.timestamp or timestamp > end.timestamp:
        raise ValueError("Zeitpunkt außerhalb des Abschnitts.")

    first = start.pose
    last = end.pose
    if first.position != last.position and first.yaw_deg != last.yaw_deg:
        raise ValueError("Drehung nur im Stand möglich.")
    if timestamp == start.timestamp:
        return Pose(first.position, first.yaw_deg)
    if timestamp == end.timestamp:
        return Pose(last.position, last.yaw_deg)

    progress = (timestamp - start.timestamp) / (end.timestamp - start.timestamp)
    position = first.position + (last.position - first.position) * progress
    angle = first.yaw_deg + (last.yaw_deg - first.yaw_deg) * progress
    return Pose(position, angle)


def get_pose_at(trajectory, timestamp):
    _check_number(timestamp, "Zeitpunkt")
    if len(trajectory) < 2:
        raise ValueError("Bewegungsverlauf zu kurz.")
    if timestamp < trajectory[0].timestamp or timestamp > trajectory[-1].timestamp:
        raise ValueError("Zeitpunkt außerhalb des Flugwegs.")

    for index in range(1, len(trajectory)):
        if timestamp <= trajectory[index].timestamp:
            return interpolate_pose(trajectory[index - 1], trajectory[index], timestamp)
