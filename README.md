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
