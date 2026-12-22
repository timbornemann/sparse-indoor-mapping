import math

from software.sensor_simulation.pose import Pose
from software.sensor_simulation.raycasting import RayHit, get_direction


def _check_measurement(measurement_id, timestamp, pose):
    if isinstance(measurement_id, bool) or not isinstance(measurement_id, int) or measurement_id < 1:
        raise ValueError("Ungültige Mess-ID.")
    if isinstance(timestamp, bool) or not isinstance(timestamp, (int, float)):
        raise ValueError("Ungültiger Zeitstempel.")
    if not math.isfinite(timestamp) or timestamp < 0:
        raise ValueError("Ungültiger Zeitstempel.")
    if not isinstance(pose, Pose):
        raise ValueError("Ungültige Sensorpose.")


class Measurement:
    def __init__(self, measurement_id, timestamp, pose, distance, status="valid"):
        _check_measurement(measurement_id, timestamp, pose)

        if status == "valid":
            if isinstance(distance, bool) or not isinstance(distance, (int, float)):
                raise ValueError("Ungültige Entfernung.")
            if not math.isfinite(distance) or distance < 0:
                raise ValueError("Ungültige Entfernung.")
        elif status in ("too_close", "too_far", "no_hit", "dropout"):
            if distance is not None:
                raise ValueError("Entfernung muss None sein.")
        else:
            raise ValueError("Ungültiger Messstatus.")

        self.measurement_id = measurement_id
        self.timestamp = timestamp
        self.pose = Pose(pose.position, pose.yaw_deg)
        self.distance = distance
        self.status = status


class ReferenceMeasurement:
    def __init__(self, measurement_id, timestamp, true_pose, beam_angle_deg, hit):
        _check_measurement(measurement_id, timestamp, true_pose)
        if isinstance(beam_angle_deg, bool) or not isinstance(beam_angle_deg, (int, float)):
            raise ValueError("Ungültiger Strahlwinkel.")
        if not math.isfinite(beam_angle_deg):
            raise ValueError("Ungültiger Strahlwinkel.")
        if hit is not None and not isinstance(hit, RayHit):
            raise ValueError("Ungültiger Treffer.")

        self.measurement_id = measurement_id
        self.timestamp = timestamp
        self.true_pose = Pose(true_pose.position, true_pose.yaw_deg)
        self.beam_angle_deg = beam_angle_deg
        self.hit = hit


def get_measurement_point(measurement):
    if measurement.status != "valid":
        return None

    direction = get_direction(measurement.pose.yaw_deg)
    return measurement.pose.position + direction * measurement.distance
