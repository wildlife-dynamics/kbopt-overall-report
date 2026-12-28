# KBOPT Nest Monitoring Report

![Active nests in Naboisho by species, from made-up data](resources/thumbnail.png)

*Active nests in Naboisho, coloured by species, from the `mock` test case. Every image in this
repository is made from synthetic nests and patrols, not from KBOPT's records.*

Raptor nest monitoring for the Kenya Bird of Prey Trust (KBOPT), from its EarthRanger. For each
area KBOPT works in, the workflow works out every nest's status for the period from the nest
checks, maps the active and inactive nests, shows where patrols went and how often, and fills in
KBOPT's quarterly Word report.

## What it produces

**A dashboard with one view per area** (pick the area at the top). Each view has 10 widgets:

| Widget | What it shows |
|---|---|
| Nests identified | Nests registered (Nest ID events) in the area up to the end of the period |
| Nest checks in the period | Nest check events in the period |
| Active nests | Nests with a breeding attempt in the period (see below) |
| Monitored inactive nests | Nests checked in the period that were not active |
| Active nests by species and outcome | Eggs, chicks, fledglings, success, fail and unknown outcome per species |
| Active nests (map) | Active nests coloured by species |
| Nests not active (map) | The other nests, coloured by status: inactive, fallen, destroyed, unknown |
| Patrol tracks (map) | Done patrols' tracks in the area, one colour per ranger |
| Patrol visits per grid cell (map) | 1 km cells coloured by how many times patrols came into them |
| Patrol effort by ranger | Patrols, distance (km) and time on patrol (h) per ranger, in the area |

**A Word report per area** (`<Area>_nest_monitoring_report.docx`): KBOPT's template with the
area's introduction, field effort, nest status figures, the species table and the four maps.

**Files** (the dashboard's Files list), for each area:

- the Word report;
- the four maps as PNGs;
- five CSVs: `nest_monitoring_summary`, `nest_outcomes_by_species`, `all_nests` and
  `active_nests` (both with latitude and longitude, ready for ArcGIS), and
  `patrol_effort_by_ranger`.

Each file name starts with the area, e.g. `Mara_Triangle_active_nests.csv`.

## Before you run it

- An **EarthRanger connection** to KBOPT's site, with permission to read `nest_id` and
  `nest_check` events and patrols.
- Nests registered with a **Nest ID** event: a check is placed at its nest's registered location,
  so a nest and all its checks fall in the same area.

## Installation

In Ecoscope Desktop, add the workflow template from
`https://github.com/wildlife-dynamics/kbopt-overall-report`.

## Configuration

| Card | Field | Description | Default |
|---|---|---|---|
| Workflow Details | Workflow Name | The dashboard's title | required |
| | Workflow Description | Shown under the title | empty |
| Time Range | Since / Until | The reporting period, usually a quarter | required |
| | Timezone | Times in the tables and the report are shown in this time zone | |
| Data Source | Data Source | The EarthRanger connection to KBOPT's site | required |
| Areas | (list) | The areas to report on. Each gets a dashboard view and a Word report | Maasai Mara National Reserve, Mara Triangle, Naboisho, Sand River Area Of Interest |

The 32 areas, their boundaries, the species names and colours, the logo, the Word template and
each area's introduction ship with the `ecoscope-workflows-ext-kbopt` package: nothing is
downloaded during a run.

## How nests are counted

Each nest gets one status for the period, from its checks:

- **Active**: a check in the period recorded Success, Fail or In progress, or an unknown outcome
  (`OU`). Its outcome is Success, then Fail, then Unknown outcome, then the stage of the latest
  in-progress check (eggs, chicks, fledglings).
- Otherwise **Destroyed** if any check up to the end of the period recorded it destroyed.
- Otherwise **Fallen** or **Inactive** from its latest check in the period.
- Otherwise **Unknown**: registered, but not checked in the period.

Species come from the period's checks; checks with no species ("Not Applicable", "Unknown") don't
change it. An area only gets a view if it has nest checks in the period.

## Patrols

Done patrols in the period, their tracks cut to the patrols' legs (pauses and time outside the
period left out), as in the Patrol Revisitation Grid workflow. Each area's tracks, effort and grid
use only the track inside the area. A visit to a grid cell counts again when the patrol comes back
after at least 30 minutes away. An area no patrol entered shows its outline only, and its report's
field effort reads 0.

## Common problems

| Problem | What to do |
|---|---|
| An area is missing from the view picker | It had no nest checks in the period. |
| A nest is missing from the maps | It has no Nest ID event, or its Nest ID doesn't match the checks' Nest ID. |
| A species shows as "Unknown" | No check in the period recorded one. |
| A report's introduction is empty | That area has no introduction in `ext-kbopt` yet (Sand River Area Of Interest). |

## Development

```bash
./dev/recompile.sh --install   # compile spec.yaml and install the environment
./dev/pytest-cli.sh overall_report --case mock --skip-setup
```

- `mock` runs offline on made-up nests and patrols in Naboisho and Mara Triangle
  (`dev/mock-io/`, built by `dev/fixtures/build_mock_fixtures.py`). CI runs it.
- `wildlife-dynamics` runs live on the Wildlife Dynamics test instance; it needs a connection
  named "Wildlife Dynamics" and is not run in CI.

The tasks are in [wildlife-dynamics/kbopt](https://github.com/wildlife-dynamics/kbopt)
(`ecoscope-workflows-ext-kbopt`).
