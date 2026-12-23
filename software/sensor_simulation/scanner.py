import math

from software.sensor_simulation.measurement import Measurement, ReferenceMeasurement
from software.sensor_simulation.pose import Pose, is_valid_position
from software.sensor_simulation.pose_errors import get_estimated_pose
from software.sensor_simulation.raycasting import cast_ray, get_ray_length
from software.sensor_simulation.sensor_errors import (
    SensorErrors,
    _check_number,
    create_error_generators,
    get_beam_angle_error,
    get_distance_error,
    get_outlier_error,
    is_dropout,
)
from software.sensor_simulation.trajectory import (
    build_movement_boundaries,
    build_trajectory,
    get_pose_at,
    require_valid_path,
)
from software.shared.geometry.floor_plan_validation import require_valid_floor_plan
from software.shared.geometry.openings import build_measurement_geometry
from software.shared.geometry.tolerance import LENGTH_TOLERANCE


def _check_range(min_range, max_range):
    _check_number(min_range, "Mindestreichweite")
    if min_range < 0:
        raise ValueError("Mindestreichweite darf nicht negativ sein.")

    if max_range is not None:
        _check_number(max_range, "Maximalreichweite")
        if max_range < min_range:
            raise ValueError("Maximalreichweite zu klein.")


def _range_status(distance, min_range, max_range):
    if distance < 0 or distance < min_range - LENGTH_TOLERANCE:
        return "too_close"
    if max_range is not None and distance > max_range + LENGTH_TOLERANCE:
        return "too_far"
    return "valid"


def measure(segments, pose, measurement_id, timestamp, min_range=0, max_range=None,
            ray_length=None, errors=None, generators=None, pose_errors=None):
    if not isinstance(pose, Pose):
        raise ValueError("Ungültige Sensorpose.")
    _check_range(min_range, max_range)

    if generators is None and (errors is not None or pose_errors is not None):
        generators = create_error_generators()

    beam_angle = pose.yaw_deg
    distance_error = 0
    outlier_error = 0
    dropout = False
    if errors is not None:
        if not isinstance(errors, SensorErrors):
            raise ValueError("Ungültiges Fehlermodell.")
        # Auch für fehlende Treffer alle Zufallswerte der Messung verbrauchen.
        beam_angle += get_beam_angle_error(errors, generators["angle"])
        distance_error = get_distance_error(errors, generators["distance"])
        dropout = is_dropout(errors, generators["dropout"])
        outlier_error = get_outlier_error(errors, generators["outlier"])

    hit = cast_ray(segments, pose.position, beam_angle, ray_length)
    reference = ReferenceMeasurement(measurement_id, timestamp, pose, beam_angle, hit)
    distance = None
    status = "no_hit"
    if hit is not None:
        status = _range_status(hit.distance, min_range, max_range)

    if status == "valid" and dropout:
        status = "dropout"
    if status == "valid":
        measured = hit.distance + distance_error + outlier_error
        status = _range_status(measured, min_range, max_range)
        if status == "valid":
            distance = measured

    # Auch bei einem Messausfall wird die Pose zum selben Zeitpunkt geschätzt.
    reported_pose = pose
    if pose_errors is not None:
        reported_pose = get_estimated_pose(pose, timestamp, pose_errors, generators)
    measurement = Measurement(measurement_id, timestamp, reported_pose, distance, status)
    return measurement, reference


def scan_stationary(plan, position, start_angle_deg=0, scan_angle_deg=360,
                    angle_step_deg=5, frequency_hz=20, min_range=0, max_range=None,
                    errors=None, seed=None, pose_errors=None):
    _check_number(start_angle_deg, "Startwinkel")
    _check_number(scan_angle_deg, "Scanwinkel")
    _check_number(angle_step_deg, "Winkelschritt")
    _check_number(frequency_hz, "Messfrequenz")
    if scan_angle_deg <= 0 or scan_angle_deg > 360:
        raise ValueError("Scanwinkel muss über 0° und höchstens 360° sein.")
    if angle_step_deg <= 0:
        raise ValueError("Winkelschritt muss positiv sein.")
    if frequency_hz <= 0:
        raise ValueError("Messfrequenz muss positiv sein.")
    _check_range(min_range, max_range)

    require_valid_floor_plan(plan)
    segments = build_measurement_geometry(plan)
    if not is_valid_position(plan, position, segments):
        raise ValueError("Ungültige Sensorposition.")

    ray_length = None
    if segments:
        ray_length = get_ray_length(segments)
        # Bei offenen Außenwänden können alle Segmente weit vom Sensor entfernt sein.
        distance_to_start = position.distance_to(segments[0].start)
        if distance_to_start > ray_length / 2:
            ray_length += distance_to_start

    generators = None
    if errors is not None or pose_errors is not None:
        generators = create_error_generators(seed)

    measurements = []
    references = []
    steps = scan_angle_deg / angle_step_deg
    if not math.isfinite(steps):
        raise ValueError("Winkelschritt zu klein.")

    for index in range(math.ceil(steps)):
        offset = index * angle_step_deg
        # Der Endwinkel gehört schon zum nächsten Scan.
        if math.isclose(offset, scan_angle_deg, rel_tol=1e-14):
            break

        pose = Pose(position, start_angle_deg + offset)
        timestamp = index / frequency_hz
        measurement, reference = measure(
            segments, pose, index + 1, timestamp, min_range, max_range, ray_length,
            errors, generators, pose_errors
        )
        measurements.append(measurement)
        references.append(reference)

    return measurements, references


def scan_trajectory(plan, waypoints, speed=0.5, turn_speed_deg_s=90, start_angle_deg=None,
                    frequency_hz=20, min_range=0, max_range=None, errors=None, seed=None,
                    pose_errors=None):
    _check_number(frequency_hz, "Messfrequenz")
    if frequency_hz <= 0:
        raise ValueError("Messfrequenz muss positiv sein.")
    _check_range(min_range, max_range)

    require_valid_floor_plan(plan)
    segments = build_measurement_geometry(plan)
    boundaries = build_movement_boundaries(plan, segments)
    require_valid_path(plan, waypoints, boundaries)
    trajectory = build_trajectory(waypoints, speed, turn_speed_deg_s, start_angle_deg)

    # Die vollständige Außengrenze deckt jeden Messstandort ab.
    ray_length = get_ray_length(boundaries)
    generators = None
    if errors is not None or pose_errors is not None:
        generators = create_error_generators(seed)

    duration = trajectory[-1].timestamp
    steps = duration * frequency_hz
    if not math.isfinite(steps):
        raise ValueError("Zu viele Messungen.")

    measurements = []
    references = []
    # Ein gemeinsamer Messtakt über alle Flüge, Drehungen und Pausen.
    for index in range(math.ceil(steps)):
        timestamp = index / frequency_hz
        if math.isclose(timestamp, duration, rel_tol=1e-14):
            break
        pose = get_pose_at(trajectory, timestamp)
        measurement, reference = measure(
            segments, pose, index + 1, timestamp, min_range, max_range, ray_length,
            errors, generators, pose_errors
        )
        measurements.append(measurement)
        references.append(reference)

    return measurements, references
