"""
World state: locations, citizens, schedules, and simulation logic.
"""
import json
import math
from dataclasses import dataclass, field
from typing import Optional

SPEED_KM_H = 5.0          # km/h  (units are metres, 1 unit = 1 m)
SPEED_M_PER_MIN = SPEED_KM_H * 1000 / 60   # metres per simulation-minute


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class Location:
    name: str
    icon: str
    x: float   # 0-10000 metres
    y: float

    def distance_to(self, other: "Location") -> float:
        return math.sqrt((other.x - self.x) ** 2 + (other.y - self.y) ** 2)


@dataclass
class ScheduleEvent:
    time_minutes: int          # minutes since midnight  (0-1439)
    target_location_name: str
    activity: str

    @property
    def time_str(self) -> str:
        h, m = divmod(self.time_minutes, 60)
        return f"{h:02d}:{m:02d}"


@dataclass
class Citizen:
    icon: str
    first_name: str
    last_name: str
    home_location_name: str
    schedule: list[ScheduleEvent] = field(default_factory=list)

    # runtime state (not serialised)
    x: float = 0.0
    y: float = 0.0

    @property
    def display_name(self) -> str:
        return f"{self.icon} {self.first_name} {self.last_name}"


# ---------------------------------------------------------------------------
# World
# ---------------------------------------------------------------------------

class World:
    def __init__(self):
        self.locations: dict[str, Location] = {}
        self.citizens: list[Citizen] = []

        # Simulation clock: total elapsed minutes from 00:00 day 0
        self.elapsed_minutes: int = 0

    # ---- clock helpers -------------------------------------------------------

    @property
    def time_of_day_minutes(self) -> int:
        return self.elapsed_minutes % (24 * 60)

    @property
    def day_number(self) -> int:
        return self.elapsed_minutes // (24 * 60)

    @property
    def time_str(self) -> str:
        h, m = divmod(self.time_of_day_minutes, 60)
        return f"Day {self.day_number + 1}  {h:02d}:{m:02d}"

    # ---- load / save ---------------------------------------------------------

    def load(self, path: str):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.locations = {}
        self.citizens = []
        self.elapsed_minutes = 0

        for loc in data.get("locations", []):
            l = Location(
                name=loc["name"],
                icon=loc.get("icon", "📍"),
                x=float(loc["x"]),
                y=float(loc["y"]),
            )
            self.locations[l.name] = l

        for cit in data.get("citizens", []):
            schedule = []
            for ev in cit.get("schedule", []):
                # time can be "HH:MM" or already an int
                t = ev["time"]
                if isinstance(t, str):
                    hh, mm = t.split(":")
                    t_min = int(hh) * 60 + int(mm)
                else:
                    t_min = int(t)
                schedule.append(ScheduleEvent(
                    time_minutes=t_min,
                    target_location_name=ev["location"],
                    activity=ev.get("activity", ""),
                ))
            schedule.sort(key=lambda e: e.time_minutes)

            c = Citizen(
                icon=cit.get("icon", "🧑"),
                first_name=cit.get("firstName", cit.get("first_name", "")),
                last_name=cit.get("lastName", cit.get("last_name", "")),
                home_location_name=cit.get("home", cit.get("homeLocation", "")),
                schedule=schedule,
            )
            # start at home
            home = self.locations.get(c.home_location_name)
            if home:
                c.x, c.y = home.x, home.y
            self.citizens.append(c)

    def save(self, path: str):
        data = {
            "locations": [
                {"name": l.name, "icon": l.icon, "x": l.x, "y": l.y}
                for l in self.locations.values()
            ],
            "citizens": [
                {
                    "icon": c.icon,
                    "firstName": c.first_name,
                    "lastName": c.last_name,
                    "home": c.home_location_name,
                    "schedule": [
                        {
                            "time": ev.time_str,
                            "location": ev.target_location_name,
                            "activity": ev.activity,
                        }
                        for ev in c.schedule
                    ],
                }
                for c in self.citizens
            ],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    # ---- simulation step -----------------------------------------------------

    def step(self):
        """Advance the simulation by exactly 1 minute."""
        tod = self.time_of_day_minutes   # current time-of-day before the tick

        for citizen in self.citizens:
            self._update_citizen(citizen, tod)

        self.elapsed_minutes += 1

    def _current_event_index(self, citizen: Citizen, tod_minutes: int) -> int:
        """
        Return the index of the schedule event that is *active* at tod_minutes.
        The active event is the latest one whose start time <= tod_minutes.
        Wraps around midnight (last event of the day stays active until the
        first event of the next day).
        """
        if not citizen.schedule:
            return -1
        idx = -1
        for i, ev in enumerate(citizen.schedule):
            if ev.time_minutes <= tod_minutes:
                idx = i
        # if nothing found it means we're before the first event of the day →
        # use the last event (still travelling/spending from previous day)
        if idx == -1:
            idx = len(citizen.schedule) - 1
        return idx

    def _update_citizen(self, citizen: Citizen, tod: int):
        if not citizen.schedule:
            return

        idx = self._current_event_index(citizen, tod)
        ev = citizen.schedule[idx]
        target = self.locations.get(ev.target_location_name)
        if target is None:
            return

        # How many minutes has this event been running?
        # elapsed_minutes is still the OLD value at this point
        ev_start = ev.time_minutes
        if tod < ev_start:
            # wrapped around midnight
            minutes_into_event = tod + (24 * 60 - ev_start)
        else:
            minutes_into_event = tod - ev_start

        # Distance already covered = minutes_into_event * speed
        dist_covered = minutes_into_event * SPEED_M_PER_MIN

        # Total straight-line distance to target from the EVENT departure point.
        # Departure point = where the citizen was at the start of this event.
        # For simplicity we compute it from scratch every tick; the citizen
        # snaps along the straight line from their position at event-start.
        # We track "departure" as home for the first event or destination of
        # the previous event.
        prev_idx = (idx - 1) % len(citizen.schedule)
        prev_ev = citizen.schedule[prev_idx]
        departure = self.locations.get(prev_ev.target_location_name)
        if departure is None:
            departure = self.locations.get(citizen.home_location_name)
        if departure is None:
            return

        total_dist = departure.distance_to(target)

        if total_dist == 0 or dist_covered >= total_dist:
            # arrived – snap to target
            citizen.x = target.x
            citizen.y = target.y
        else:
            # interpolate along the direct line
            ratio = dist_covered / total_dist
            citizen.x = departure.x + (target.x - departure.x) * ratio
            citizen.y = departure.y + (target.y - departure.y) * ratio

    def citizen_status(self, citizen: Citizen) -> str:
        """Return a short human-readable status string."""
        if not citizen.schedule:
            return "Idle"
        tod = self.time_of_day_minutes
        idx = self._current_event_index(citizen, tod)
        ev = citizen.schedule[idx]
        target = self.locations.get(ev.target_location_name)
        if target is None:
            return f"{ev.activity} (unknown location)"

        dx = abs(citizen.x - target.x)
        dy = abs(citizen.y - target.y)
        at_target = (dx < 1 and dy < 1)

        if at_target:
            return f"{ev.activity} @ {ev.target_location_name}"
        else:
            return f"Travelling → {ev.target_location_name}"
