from software.shared.geometry.polygon import area, is_simple_polygon, signed_area
from software.shared.geometry.tolerance import points_close
from software.shared.geometry.vector import Vector2


def _check_id(value, label):
    if not isinstance(value, str) or value.strip() == "":
        raise ValueError(f"{label} ist ungültig.")


class Room:
    def __init__(self, room_id, point_ids, name=None):
        _check_id(room_id, "Die Raum-ID")

        if name is not None and not isinstance(name, str):
            raise ValueError("Raumname muss ein Text sein.")

        if not isinstance(point_ids, (list, tuple)):
            raise ValueError("Punkt-IDs als Liste oder Tupel angeben.")

        if len(point_ids) < 3:
            raise ValueError("Raum braucht mindestens 3 Punkte.")

        self.room_id = room_id
        self.name = name
        self.point_ids = []

        for point_id in point_ids:
            _check_id(point_id, "Die Punkt-ID")
            if point_id in self.point_ids:
                raise ValueError(f"Punkt {point_id} doppelt in Raum {room_id}.")

            self.point_ids.append(point_id)


class FloorPlan:
    def __init__(self, floor_plan_id):
        _check_id(floor_plan_id, "Die Grundriss-ID")
        self.floor_plan_id = floor_plan_id
        self.metadata = {"generation_type": "manual"}
        self.generation_parameters = {}
        self.points = {}
        self.rooms = {}
        self.openings = {}

    def add_point(self, point_id, position):
        _check_id(point_id, "Die Punkt-ID")
        if point_id in self.points:
            raise ValueError(f"Punkt-ID {point_id} schon vergeben.")

        if not isinstance(position, Vector2):
            raise ValueError("Position muss ein Vector2 sein.")

        for existing_id in self.points:
            existing_position = self.points[existing_id]
            if points_close(position, existing_position):
                raise ValueError(f"Position durch Punkt {existing_id} belegt.")

        self.points[point_id] = position

    def get_point(self, point_id):
        _check_id(point_id, "Die Punkt-ID")
        if point_id not in self.points:
            raise ValueError(f"Punkt {point_id} fehlt.")

        return self.points[point_id]

    def _get_positions(self, point_ids):
        positions = []
        for point_id in point_ids:
            position = self.get_point(point_id)
            positions.append(position)

        return positions

    def add_room(self, room_id, point_ids, name=None):
        room = Room(room_id, point_ids, name)
        if room_id in self.rooms:
            raise ValueError(f"Raum-ID {room_id} schon vergeben.")

        positions = self._get_positions(room.point_ids)
        if not is_simple_polygon(positions):
            raise ValueError(f"Ungültiges Polygon für Raum {room_id}.")

        if signed_area(positions) < 0:
            room.point_ids.reverse()

        self.rooms[room_id] = room

    def get_room(self, room_id):
        _check_id(room_id, "Die Raum-ID")
        if room_id not in self.rooms:
            raise ValueError(f"Raum {room_id} fehlt.")

        return self.rooms[room_id]

    def get_room_points(self, room_id):
        room = self.get_room(room_id)
        return self._get_positions(room.point_ids)

    def get_room_area(self, room_id):
        positions = self.get_room_points(room_id)
        return area(positions)

    def get_total_area(self):
        total_area = 0
        for room_id in self.rooms:
            total_area += self.get_room_area(room_id)

        return total_area
