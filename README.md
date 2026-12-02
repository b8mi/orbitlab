# OrbitLab

OrbitLab is an interactive 2D physics sandbox built with Python, Pygame, and Pymunk. Build small experiments, change physical properties while the simulation runs, and save your own scenes as JSON.

## Features

- Spawn circles and rectangles
- Select and drag dynamic bodies with a mouse joint
- Draw static walls by dragging on the canvas
- Adjust gravity, friction, elasticity, and object mass
- Apply directional forces to selected objects
- Pause, resume, advance one physics frame, and reset
- Delete selected objects
- Load four example experiments: Gravity, Collisions, Bouncing, and Momentum
- Save and load scenes as portable JSON files
- Fixed-step physics updates for stable simulation
- Resizable desktop interface with a live object inspector

## Requirements

- Python 3.10 or newer
- Pygame
- Pymunk

## Setup

```bash
python -m venv .venv
```

Activate the environment, then install the dependencies:

```bash
python -m pip install -r requirements.txt
```

Run the application:

```bash
python main.py
```

## Controls

| Action | Control |
|---|---|
| Spawn a circle | Circle button or `C` |
| Spawn a rectangle | Box button or `R` |
| Create a static wall | Wall button or `W`, then drag |
| Select / drag an object | Left-click and drag |
| Pause / resume | Space or Pause button |
| Advance one frame | Step button |
| Delete selected object | Delete or Backspace |
| Exit wall tool | Escape |

The inspector on the right updates when an object is selected. Use the force buttons to push a selected dynamic body upward or to the right.

## Example scenes

The `scenes/` directory contains four editable JSON examples:

- `gravity.json` — falling objects and a ground plane
- `collisions.json` — bodies moving toward one another
- `bouncing.json` — different restitution values under gravity
- `momentum.json` — objects with different masses and velocities

Load any example from the Example Scenes panel. Use Save to export the current scene to a JSON file, or Load to open a previously saved scene.

## Scene format

Scene positions and dimensions are stored relative to the simulation canvas, so saved scenes adapt to different window sizes. Each body stores its type, name, position, dimensions, material properties, color, and dynamic state where applicable.

## Project structure

```text
OrbitLab/
├── main.py
├── requirements.txt
├── README.md
├── .gitignore
└── scenes/
    ├── gravity.json
    ├── collisions.json
    ├── bouncing.json
    └── momentum.json
```

## Notes

- The simulation is local and runs entirely on your computer.
- Scene files are plain JSON and can be edited manually.
- Static walls do not move; dynamic objects can be selected, dragged, and edited.
