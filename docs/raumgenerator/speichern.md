# [Raumgenerator](../raumgenerator.md) / Speichern und Datensätze

## Einzelnen Grundriss speichern

```python
from software.room_generator.generator import generate_room
from software.shared.formats.floor_plan_json import save_floor_plan
from software.visualization.floor_plan_svg import save_floor_plan_svg

plan = generate_room("L", floor_plan_id="L01")
save_floor_plan(plan, "L01.json")
save_floor_plan_svg(plan, "L01.svg", show_points=False, show_lengths=True)
```

| `save_floor_plan` und `save_floor_plan_svg` | Standard | Werte |
| --- | --- | --- |
| `plan` | Pflicht | Grundriss |
| `path` | Pflicht | Dateipfad als `str` oder `Path`. Ordner muss existieren, vorhandene Datei wird ersetzt |

| SVG-Option | Standard | Anzeige |
| --- | --- | --- |
| `show_points` | `True` | Eckpunkte und Punkt-IDs |
| `show_wall_ids` | `True` | Wand-IDs |
| `show_rooms` | `True` | Raumnamen und Raum-IDs |
| `show_areas` | `True` | Raumflächen und Gesamtfläche |
| `show_openings` | `True` | Türmarkierungen |
| `show_lengths` | `False` | Wandlängen |

| Ausgabe im Speicher | Rückgabe |
| --- | --- |
| `floor_plan_to_dict(plan)` | Dictionary für JSON |
| `floor_plan_to_svg(plan)` | SVG-Text, gleiche SVG-Optionen |

| Attribut | Inhalt |
| --- | --- |
| `plan.floor_plan_id` | Grundriss-ID |
| `plan.points` | Koordinaten nach Punkt-ID |
| `plan.rooms` | Räume mit Namen und Punkt-IDs |
| `plan.openings` | Öffnungen mit Wand, Position, Breite und Zustand |
| `plan.metadata` | Erzeugungsart und je nach Plan Klasse, Form und Bezugswinkel |
| `plan.generation_parameters` | Je nach Plan Maße, Grenzen, Seed und Änderungen |

## Datensatz im Terminal · [development_001.json](../../experiments/configs/room_generator/development_001.json)

```powershell
python -m software.room_generator.dataset experiments/configs/room_generator/development_001.json --output ausgabe
```

| Argument | Standard | Werte |
| --- | --- | --- |
| `config` | Pflicht | Pfad zur JSON-Konfiguration |
| `--output` | `data/reference/floor_plans/generated` | Übergeordneter Ordner, im Beispiel entsteht `ausgabe/development_001/` |
| `-h`, `--help` | – | Hilfe |

## Datensatz in Python · `generate_dataset`

```python
from software.room_generator.dataset import generate_dataset

config = {
    "dataset_name": "probe_01",
    "seed": 42,
    "class_counts": {"A": 1, "B": 4, "C": 1},
    "save_svg": True,
}
ordner = generate_dataset(config, output_dir="ausgabe")
print(ordner)
```

| Parameter | Standard | Werte |
| --- | --- | --- |
| `config` | Pflicht | Dictionary mit den vier Pflichtfeldern |
| `output_dir` | `data/reference/floor_plans/generated` | Übergeordneter Ordner. Der Unterordner `<dataset_name>` muss neu sein |

| Pflichtfeld in Python und JSON | Werte |
| --- | --- |
| `dataset_name` | Beginnt mit Buchstabe oder Ziffer, danach auch `_` und `-` erlaubt |
| `seed` | Ganze Zahl ≥ 0 |
| `class_counts` | Anzahl je Klasse A–E, ganze Zahlen ≥ 0, Summe ≥ 1. Klasse B durchläuft L, T, U, Z |
| `save_svg` | Python `True`/`False`, JSON `true`/`false` |

| Im Datensatzordner | Inhalt |
| --- | --- |
| `config.json` | Verwendete Konfiguration |
| `summary.csv` | Eine Zeile je Grundriss mit ID, Seed, Kennzahlen und Dateipfad |
| `floor_plans/*.json` | Grundrisse |
| `previews/*.svg` | Vorschauen bei `save_svg=True` |
