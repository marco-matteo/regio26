# Population Simulation

Regional ICT Skills Championship 2026 – Skill 09 (Software Application Development)

## Running

Run the compiled executable directly — no Python or dependencies required.

## Controls

| Key / Action      | Effect                                            |
|-------------------|---------------------------------------------------|
| `Space`           | Play / Pause simulation                           |
| `→` Right Arrow   | Advance exactly one step (when paused)            |
| `Ctrl+O`          | Open a world state `.json` file                   |
| `Ctrl+S`          | Save current world state to `.json`               |
| Mouse wheel       | Scroll citizen / location list                    |
| Click on map      | Select the nearest citizen                        |
| Speed slider      | Drag to change simulation speed (1–300 steps/sec) |

## What's implemented

- 10 km × 10 km map with grid, square aspect ratio, resizable window
- Load / save world state as JSON
- Citizen movement along straight-line paths at 5 km/h
- Daily schedule cycling (same schedule repeats every day)
- Play / Pause / single Step simulation controls
- Adjustable simulation speed (1–300 steps/sec)
- Day + time clock display
- Citizen list (right panel) with selection and map highlight
- Location list (right panel) with selection and map highlight
- Citizen editor (left panel): edit icon, first name, last name, and home location with Save / Discard
- Live status label in the editor updates while simulation runs

## Not yet implemented

- Schedule editor (inline editing, conflict detection)
- Icon picker dialog
- Confirmation dialogs for deletion
- Add / delete citizens and locations
