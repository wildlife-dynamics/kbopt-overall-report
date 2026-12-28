"""Build the synthetic mock-IO files for the `mock` test case.

    pixi run --manifest-path ecoscope-workflows-overall-report-workflow/pixi.toml -e default \
        python dev/fixtures/build_mock_fixtures.py

Nothing here comes from EarthRanger or from KBOPT's records. Writes, into dev/mock-io/:

- nest-events.example-return.parquet: made-up nest_id and nest_check events, their details
  already keyed by field title, as process_events_details returns them. A mock replaces a task,
  so both get_events steps (and both process_events_details steps) get this file; each branch
  of the workflow then keeps only its own event type.
- patrols / patrol-observations / patrol-legs .example-return.parquet: made-up done patrols,
  their track points and their legs, from the Patrol Revisitation Grid workflow's generator
  (../patrol-revisitation-grid/dev/fixtures/build_mock_fixtures.py, which must be checked out
  next to this repository), moved to the middle of Naboisho and to October 2026.

The nests are placed at random inside two of the areas packaged with ext-kbopt (public area
boundaries): 70 in Naboisho and 24 in Mara Triangle. Each gets a species, a registration date
(a few during the report period, so some are new) and a season: checks from April to
September 2026 as history, then one to four checks from October to December 2026 that end as a
success, a failure, a breeding attempt in progress, an unknown outcome, inactive, fallen or
destroyed. Seeded, so a re-run writes the same files; re-run this script rather than editing them.
"""

from __future__ import annotations

import importlib.util
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from ecoscope_workflows_ext_kbopt.tasks.io import package_file

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "dev" / "mock-io"
GRID_BUILDER = REPO.parent / "patrol-revisitation-grid" / "dev" / "fixtures" / "build_mock_fixtures.py"
SEED = 20261228
EAT = timezone(timedelta(hours=3))
PERIOD_START = datetime(2026, 10, 1, tzinfo=EAT)
PERIOD_DAYS = 92
HISTORY_START = datetime(2026, 4, 1, tzinfo=EAT)
AREAS = {"Naboisho": ("NB", 70), "Mara Triangle": ("MT", 24)}
# Species codes as KBOPT's nest_check form records them, and how often each is drawn.
SPECIES = [
    ("Vulture_White-backed", 30),
    ("Vulture_Lappet-faced", 10),
    ("Vulture_White-headed", 6),
    ("Eagle_Tawny", 7),
    ("Eagle_Martial", 5),
    ("Bateleur", 5),
    ("Eagle-owl_Verreaux's", 5),
    ("Secretarybird", 3),
]
# How each nest's season ends in the period: (kind, weight).
SEASONS = [
    ("success", 18),
    ("fail", 7),
    ("chicks", 6),
    ("eggs", 5),
    ("unknown", 4),
    ("inactive", 32),
    ("building", 5),
    ("fallen", 4),
    ("destroyed", 3),
    ("not_checked", 8),
]
OBSERVERS = ["Monitor A", "Monitor B", "Monitor C"]


def _uuid(rng: random.Random) -> str:
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def _inside(polygon, rng: random.Random) -> Point:
    minx, miny, maxx, maxy = polygon.bounds
    shrunk = polygon.buffer(-0.004)  # keep nests a few hundred metres inside the boundary
    while True:
        p = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
        if shrunk.contains(p):
            return p


def _check(nest: str, when: datetime, status: str, **fields) -> dict:
    return {
        "Nest ID": nest,
        "Status": status,
        "Condition": fields.get("condition", "Present"),
        "Species": fields.get("species", "Not Applicable"),
        "Nest Outcome": fields.get("outcome", "Not Applicable"),
        "Egg/s, Chick/s And/Or Fledgling/s": fields.get("stage", "Not Applicable"),
        "_time": when,
    }


def _season(nest: str, species: str, kind: str, rng: random.Random) -> list[dict]:
    """The nest's checks: some history before the period, then the period's checks."""
    checks = []
    for _ in range(rng.choice([0, 1, 1, 2])):
        when = HISTORY_START + timedelta(days=rng.uniform(0, 175), hours=rng.uniform(7, 17))
        checks.append(_check(nest, when, "Inactive"))
    if kind == "not_checked":
        return checks
    days = sorted(rng.uniform(0, PERIOD_DAYS - 1) for _ in range(rng.randint(1, 4)))
    whens = [PERIOD_START + timedelta(days=d, hours=rng.uniform(7, 17)) for d in days]
    *earlier, last = whens
    breeding = kind in {"success", "fail", "chicks", "eggs", "unknown"}
    for when in earlier:
        if breeding:
            stage = "Egg/s" if kind == "eggs" or rng.random() < 0.5 else "Chick/s"
            checks.append(_check(nest, when, "In_progress", species=species, stage=stage))
        else:
            checks.append(_check(nest, when, "Inactive"))
    final = {
        "success": lambda: _check(nest, last, "Success", species=species, stage="Fledgling/s", outcome="NN"),
        "fail": lambda: _check(nest, last, "Fail", species=species, outcome="EN"),
        "chicks": lambda: _check(nest, last, "In_progress", species=species, stage="Chick/s"),
        "eggs": lambda: _check(nest, last, "In_progress", species=species, stage="Egg/s"),
        "unknown": lambda: _check(nest, last, "Inactive", species=species, outcome="OU"),
        "inactive": lambda: _check(nest, last, "Inactive"),
        "building": lambda: _check(nest, last, "Nest_building", species=species),
        "fallen": lambda: _check(nest, last, "Not Applicable", condition="Fallen"),
        "destroyed": lambda: _check(nest, last, "Not Applicable", condition="Destroyed"),
    }[kind]
    checks.append(final())
    return checks


def build_nest_events(rng: random.Random) -> gpd.GeoDataFrame:
    areas = gpd.read_parquet(package_file("kbopt_conservancies.geoparquet")).to_crs(4326)
    rows: list[dict] = []
    serial = 5001
    for area, (prefix, count) in AREAS.items():
        polygon = areas.loc[areas["Conservation Name"] == area].geometry.union_all()
        for n in range(1, count + 1):
            nest = f"{prefix}_{n:03d}"
            where = _inside(polygon, rng)
            species = rng.choices([s for s, _ in SPECIES], weights=[w for _, w in SPECIES])[0]
            kind = rng.choices([k for k, _ in SEASONS], weights=[w for _, w in SEASONS])[0]
            new = rng.random() < 0.08 and kind != "not_checked"
            registered = (
                PERIOD_START + timedelta(days=rng.uniform(0, 20))
                if new
                else datetime(2025, 1, 1, tzinfo=EAT) + timedelta(days=rng.uniform(0, 360))
            )
            rows.append(
                {
                    "event_type": "nest_id",
                    "time": registered,
                    "geometry": where,
                    "event_details": {"Nest ID": nest, "Species": species},
                }
            )
            for check in _season(nest, species, kind, rng):
                when = max(check.pop("_time"), registered + timedelta(hours=1))
                # the observer stands near the nest, not on it
                at = Point(where.x + rng.gauss(0, 0.0004), where.y + rng.gauss(0, 0.0004))
                rows.append({"event_type": "nest_check", "time": when, "geometry": at, "event_details": check})
    keys = sorted({k for r in rows for k in r["event_details"]})
    events = []
    for r in sorted(rows, key=lambda r: r["time"]):
        events.append(
            {
                "id": _uuid(rng),
                "time": pd.Timestamp(r["time"]).tz_convert("UTC"),
                "event_type": r["event_type"],
                "event_category": "monitoring",
                "reported_by": {"name": rng.choice(OBSERVERS)},
                "serial_number": serial,
                "created_at": pd.Timestamp(r["time"]).tz_convert("UTC") + timedelta(minutes=rng.uniform(1, 30)),
                "event_details": {k: r["event_details"].get(k) for k in keys},
                "geometry": r["geometry"],
            }
        )
        serial += 1
    return gpd.GeoDataFrame(pd.DataFrame(events), geometry="geometry", crs="EPSG:4326")


def build_patrols(rng: random.Random):
    """The revisitation grid's synthetic patrols, moved to Naboisho in October 2026."""
    spec = importlib.util.spec_from_file_location("grid_fixtures", GRID_BUILDER)
    grid = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grid)
    grid.CENTRE = (35.335, -1.405)  # longitude, latitude: the middle of Naboisho
    grid.MONTH_START = PERIOD_START
    return grid.build(rng)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    events = build_nest_events(random.Random(SEED))
    events.to_parquet(OUT / "nest-events.example-return.parquet")
    patrols, obs, legs = build_patrols(random.Random(SEED + 1))
    patrols.to_parquet(OUT / "patrols.example-return.parquet")
    obs.to_parquet(OUT / "patrol-observations.example-return.parquet")
    legs.to_parquet(OUT / "patrol-legs.example-return.parquet")
    print(events["event_type"].value_counts().to_string())
    print(f"{len(patrols)} patrols, {len(legs)} legs, {len(obs)} fixes")


if __name__ == "__main__":
    main()
