import argparse
import csv
import json
import random
import warnings
from pathlib import Path
from tempfile import TemporaryDirectory

from software.room_generator.room_classes import COMPLEX_SHAPES, ROOM_CLASSES, generate_floor_plan
from software.shared.formats.floor_plan_json import save_floor_plan
from software.shared.geometry.floor_plan_metrics import get_floor_plan_metrics
from software.shared.geometry.walls import get_room_edges
from software.visualization.floor_plan_svg import save_floor_plan_svg


PROJECT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = PROJECT_DIR / "data" / "reference" / "floor_plans" / "generated"


def validate_dataset_config(config):
    if not isinstance(config, dict):
        raise ValueError("Konfiguration muss ein JSON-Objekt sein.")
    fields = ("dataset_name", "seed", "class_counts", "save_svg")
    for field in fields:
        if field not in config:
            raise ValueError(f"'{field}' fehlt.")
    for field in config:
        if field not in fields:
            raise ValueError(f"Unbekanntes Feld '{field}'.")

    name = config["dataset_name"]
    if not isinstance(name, str) or not name or not name[0].isalnum():
        raise ValueError("Datensatzname muss mit Buchstabe oder Ziffer beginnen.")
    for character in name:
        if not character.isalnum() and character not in ("_", "-"):
            raise ValueError(f"Ungültiges Zeichen '{character}' im Datensatznamen.")

    if type(config["seed"]) is not int or config["seed"] < 0:
        raise ValueError("Seed muss eine ganze Zahl ab 0 sein.")
    if not isinstance(config["save_svg"], bool):
        raise ValueError("save_svg muss true oder false sein.")

    counts = config["class_counts"]
    if not isinstance(counts, dict):
        raise ValueError("class_counts muss ein Dictionary sein.")
    for room_class, count in counts.items():
        if room_class not in ROOM_CLASSES:
            raise ValueError(f"Unbekannte Klasse '{room_class}'.")
        if type(count) is not int or count < 0:
            raise ValueError(f"Anzahl für {room_class} muss eine ganze Zahl ab 0 sein.")
    if sum(counts.values()) == 0:
        raise ValueError("Mindestens ein Grundriss nötig.")


def load_dataset_config(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    config = json.loads(text)
    validate_dataset_config(config)
    return config


def create_floor_plan_id(dataset_name, room_class, number):
    return f"{dataset_name}-{room_class}-{number:03d}"


# Beim Umkehren der Wandrichtung zählt der Türabstand vom anderen Ende.
def _geometry_key(plan):
    coordinates = {}
    for point_id, point in plan.points.items():
        coordinates[point_id] = (point.x, point.y)

    rooms = []
    for room_id in plan.rooms:
        edges = []
        for start, end in get_room_edges(plan, room_id):
            ends = sorted([coordinates[start], coordinates[end]])
            edges.append(tuple(ends))
        rooms.append(tuple(sorted(edges)))

    doors = []
    for opening in plan.openings.values():
        first, last = opening.wall_key
        start = coordinates[first]
        end = coordinates[last]
        position = opening.position
        if start > end:
            start, end = end, start
            length = plan.get_point(first).distance_to(plan.get_point(last))
            position = length - position
        doors.append((start, end, position, opening.width, opening.is_open))

    return tuple(sorted(rooms)), tuple(sorted(doors))


def create_summary_row(plan):
    metrics = get_floor_plan_metrics(plan)
    parameters = plan.generation_parameters
    if "shape" in plan.metadata:
        shape = plan.metadata["shape"]
    else:
        shape = parameters["layout_method"]

    return {
        "floor_plan_id": plan.floor_plan_id,
        "room_class": plan.metadata["room_class"],
        "shape": shape,
        "seed": parameters["seed"],
        "room_count": metrics["room_count"],
        "total_area": metrics["total_area"],
        "wall_count": metrics["wall_count"],
        "corner_count": metrics["corner_count"],
        "opening_count": metrics["opening_count"],
        "measurable_wall_length": metrics["measurable_wall_length"],
        "is_manhattan": metrics["manhattan"]["is_manhattan"],
        "max_deviation_deg": metrics["manhattan"]["max_deviation_deg"],
        "file": f"floor_plans/{plan.floor_plan_id}.json",
    }


def save_summary(rows, path):
    with Path(path).open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def _write_plans(config, folder):
    (folder / "floor_plans").mkdir()
    if config["save_svg"]:
        (folder / "previews").mkdir()

    counts = config["class_counts"]
    rng = random.Random(config["seed"])
    seeds = rng.sample(range(1_000_000_000_000), sum(counts.values()))
    rows = []
    seen = {}

    for room_class in ROOM_CLASSES:
        count = counts.get(room_class, 0)
        for number in range(1, count + 1):
            plan_id = create_floor_plan_id(config["dataset_name"], room_class, number)
            seed = seeds[len(rows)]
            shape = None
            if room_class == "B":
                index = (number - 1) % len(COMPLEX_SHAPES)
                shape = COMPLEX_SHAPES[index]

            try:
                plan = generate_floor_plan(room_class, plan_id, seed, shape)
                key = _geometry_key(plan)
                if key in seen:
                    warnings.warn(f"Gleiche Geometrie in {seen[key]} und {plan_id}.")
                else:
                    seen[key] = plan_id

                row = create_summary_row(plan)
                save_floor_plan(plan, folder / row["file"])
                if config["save_svg"]:
                    preview = folder / "previews" / (plan_id + ".svg")
                    save_floor_plan_svg(plan, preview, show_points=False, show_wall_ids=False)
                rows.append(row)
            except (ValueError, OSError) as error:
                raise RuntimeError(f"Fehler bei {plan_id} mit Seed {seed}. {error}") from error

    save_summary(rows, folder / "summary.csv")


def generate_dataset(config, output_dir=DEFAULT_OUTPUT):
    validate_dataset_config(config)
    output_dir = Path(output_dir)
    target = output_dir / config["dataset_name"]
    if target.exists():
        raise FileExistsError(f"Der Datensatz {target} existiert bereits.")
    output_dir.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(dir=output_dir) as temporary:
        folder = Path(temporary) / config["dataset_name"]
        folder.mkdir()
        text = json.dumps(config, indent=2, ensure_ascii=False)
        (folder / "config.json").write_text(text + "\n", encoding="utf-8")
        _write_plans(config, folder)
        folder.rename(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Einen Grundrissdatensatz erzeugen")
    parser.add_argument("config", help="Pfad zur JSON-Konfiguration")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Übergeordneter Ausgabeordner")
    args = parser.parse_args()
    try:
        settings = load_dataset_config(args.config)
        path = generate_dataset(settings, args.output)
    except (ValueError, OSError, RuntimeError) as error:
        parser.error(str(error))
    total = sum(settings["class_counts"].values())
    print(f"{total} Grundrisse gespeichert in {path}")
