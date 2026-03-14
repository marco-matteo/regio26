# Population Simulation – pygame prototype

A basic implementation of the Regional ICT Skills Championship 2026 Skill 09 task.

## Requirements

```
pip install pygame
```

Python 3.10+ required (uses `int | None` union syntax).

## Running

```
cd simulation
python main.py
```

## Controls

| Key / Action        | Effect                                |
|---------------------|---------------------------------------|
| `Space`             | Play / Pause simulation               |
| `→` (Right Arrow)   | Advance exactly one step (when paused)|
| `Ctrl+O`            | Open a world state `.json` file       |
| `Ctrl+S`            | Save current world state to `.json`   |
| Mouse wheel         | Scroll citizen / location list        |
| Click on map        | Select the nearest citizen            |
| Speed slider        | Drag to change simulation speed (1–300 steps/sec) |

## World State JSON format

```json
{
  "locations": [
    { "name": "Home",   "icon": "🏠", "x": 2000, "y": 3000 }
  ],
  "citizens": [
    {
      "icon": "👩",
      "firstName": "Alice",
      "lastName": "Smith",
      "home": "Home",
      "schedule": [
        { "time": "08:00", "location": "Office", "activity": "working" },
        { "time": "17:00", "location": "Home",   "activity": "resting" }
      ]
    }
  ]
}
```

- `x` / `y`: 0 – 10000 (metres on the 10 km × 10 km map)
- `time`: `"HH:MM"` format
- Citizens start at their home location when loaded.

## Files

| File               | Description                              |
|--------------------|------------------------------------------|
| `main.py`          | pygame UI, rendering, event loop         |
| `world.py`         | Data model, simulation step logic        |
| `world.sample.json`| Sample world with 5 citizens, 10 locations |

## What's implemented

- ✅ 10 km × 10 km map with grid
- ✅ Load / save world state (JSON)
- ✅ Citizen movement along straight-line paths at 5 km/h
- ✅ Daily schedule cycling (same schedule every day)
- ✅ Play / Pause / single Step
- ✅ Adjustable simulation speed (1–300 steps/sec)
- ✅ Day+time clock display
- ✅ Citizen list with selection + map highlight
- ✅ Location list with selection + map highlight
- ✅ Citizen detail panel (status, schedule summary)
- ✅ Location detail panel (coordinates, present citizens)
- ✅ Resizable window, 1:1 map aspect ratio

## Not yet implemented (competition requirements)

- ⬜ Citizen / location editor (add, edit, delete)
- ⬜ Schedule editor (inline editing, conflict detection)
- ⬜ Icon picker dialog
- ⬜ Confirmation dialogs for deletion
- ⬜ Unsaved-changes guard on modals
