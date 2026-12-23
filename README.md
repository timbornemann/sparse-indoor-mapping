# sparse-indoor-mapping

Research project on 2D indoor mapping with sparse LiDAR/ToF measurements, comparing mapping algorithms and evaluating the impact of pose estimation errors on map accuracy.

## Room generator

The Python room generator creates reproducible 2D floor plans as ground truth for evaluating reconstructed maps.

![Generated floor plan E-001 with four rooms, four open doorways and a diagonal interior wall](docs/raumgenerator/examples/development_001-E-001.svg)


| T-shaped room | Four connected rooms |
| :---: | :---: |
| ![T-shaped room B-006](docs/raumgenerator/examples/development_001-B-006.svg) | ![Four rooms connected by three doorways in C-005](docs/raumgenerator/examples/development_001-C-005.svg) |


The [sample configuration](experiments/configs/room_generator/development_001.json) uses seed `42` to generate 30 floor plans, including the three shown here. Each run produces JSON floor plans, SVG previews and a CSV summary.

[Python API and examples (German)](docs/raumgenerator.md)

## Sensor simulation

![Flight through a rectangular room with a 270° turn at the center. Red measurements show the effects of range noise and yaw drift relative to the green reference points.](docs/sensorsimulation/examples/flight.svg)

```python
from software.room_generator.generator import generate_room
from software.sensor_simulation.pose_errors import PoseErrors
from software.sensor_simulation.scanner import scan_trajectory
from software.sensor_simulation.sensor_errors import SensorErrors
from software.sensor_simulation.trajectory import Waypoint
from software.shared.geometry.vector import Vector2
from software.visualization.scan_svg import save_scan_svg

room = generate_room("rectangle", {"width": 10, "depth": 6})
path = [
    Waypoint(Vector2(1, 3)),
    Waypoint(Vector2(5, 3), turn_deg=270),
    Waypoint(Vector2(5, 1)),
]

measurements, references = scan_trajectory(
    room, path, speed=1, frequency_hz=4, seed=42,
    errors=SensorErrors(distance_std=0.08),
    pose_errors=PoseErrors(yaw_drift_deg_s=-0.6),
)

save_scan_svg(
    room, measurements, "flight.svg", waypoints=path, references=references,
    show_turns=True, show_reference_hits=True, show_deviations=True,
)
```

## Repository layout

| Directory | Purpose |
| --- | --- |
| `data/` | Real and simulated measurements, reference floor plans and exact simulated readings |
| `docs/` | Technical documentation|
| `experiments/` | Reusable configurations (`configs/`) and measurement protocols (`protocols/`) |
| `firmware/esp32/` | Firmware for the prototype |
| `hardware/` | Schematics and materials |
| `results/` | Experiment runs, figures and summary tables |
| `software/` | Room generation, sensor simulation, reconstruction, evaluation, experiment control and visualization|
| `thesis/` | LaTeX manuscript, bibliography and figures used in the thesis |

## License

The software and firmware are licensed under the
GNU General Public License v3.0 (GPL-3.0).

The thesis and its LaTeX source files are excluded
from this license. All rights reserved.
