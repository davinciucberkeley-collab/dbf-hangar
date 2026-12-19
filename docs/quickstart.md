# First 30 minutes in dbf-hangar

Goal: a working `plane`, one validated design, one scratch change checked, and the three day-one rules. Times are from a fresh clone on Windows 11 with Git Bash (2026-12-01). Run from the repo root. CI uses Python 3.12.

## 1. Clone and install (about 4 minutes)

```bash
git clone https://github.com/davinciucberkeley-collab/dbf-hangar.git
cd dbf-hangar
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -e ".[mcp,dev,aero]"
plane --version
```

You should see `plane, version 1.0.0.dev0`. If not, an older `plane` is first on PATH: run `.venv/Scripts/plane` instead.

- Windows: use Git Bash. PowerShell blocks the activate script by default (see [README.md](../README.md) for the PowerShell lines).
- macOS: the activate script is `source .venv/bin/activate` and the command is `.venv/bin/plane`. Not run on macOS yet.

## 2. Look around (under 1 minute)

```bash
plane --help
plane design list
plane design list --all
```

`plane design list` prints one row per active design (`id name status lift vtol_method`). `--all` also shows archived designs (`status: retired`), which are hidden by default.

## 3. Validate a design (12 s quick, about 2 min full)

```bash
plane design validate designs/c172-rc --tier 0
plane design validate designs/c172-rc
```

- `--tier 0` runs only the schema, generator and mission checks: about 12 s. It is a quick look only; a partial run is never accepted.
- With no flag the full run (T0 to T9) took about 2 min on c172-rc. It exits 1 when the design is not accepted.
- c172-rc is not accepted today: it has 85 SKIP rows (recorded in its `baseline.json`) and the run ends `Accepted: no`. Accepted means a full run with no FAIL and no SKIP rows; WARN rows do not block it.

Read the scorecard from the top:

- `Accepted:` and `Summary:` give the verdict and the counts of FAIL, WARN, not checked, not applicable and PASS.
- Each table row is `Tier | Status | Check | Result | Criterion`. FAIL and WARN rows say what to fix.
- SKIP means a tool or input is missing, and the row names the fix. A SKIP is not a pass. Fix the design, never the threshold (thresholds live in `standards/*.yaml`).

## 4. Make one change on a scratch copy (about 2 min)

The scratch design is a new folder under `designs/`. Do not commit it.

```bash
plane design new qs-scratch --template concept-a
plane design set designs/qs-scratch flight.cl_max --value 1.2 --why "quickstart scratch change"
plane design validate designs/qs-scratch
rm -rf designs/qs-scratch
```

- `set` prints the old and new value (`flight.cl_max: 0.75 -> 1.2`) and appends the change to `CHANGELOG.yaml`.
- The validate run takes about 53 s and exits 1: concept-a is not accepted (10 FAIL, 148 WARN), and the scratch copy shows the same counts as `designs/concept-a`.
- A bad value or key exits 2 and leaves the file untouched. `flight.cl_max` changes the physics; `requirements.mtow_g` does not change the results.

## 5. Propose a change, and three day-one rules

For a real change, make it with `plane design set`, then:

```bash
plane design propose designs/<id> "Short title"
```

It commits only that design folder on a new branch `design/<id>/<slug>`, pushes it and opens a PR against `main`. Do not commit first. It needs `gh` logged in and push access. Do not run it on the scratch design.

1. Designs are data. Change them with `plane design set` and the other `plane design` commands. Never edit code to change a design, and never edit a threshold to make a design pass.
2. A PR that touches `designs/` must not touch `core/`, unless it has the `migration` label.
3. CI must be green before review or merge. Check it with `gh run list --branch <your-branch>`.

## 6. Studio (about 2 minutes)

```bash
plane studio
```

It serves the app at http://127.0.0.1:8765 and opens your browser (`--no-browser` keeps it closed, `--port` changes the port). It caches results in `.studio/`. It opens the home page; the Plane Studio app is one click away (Tools, or the "Open the 3-D model" button).

First clicks, on the Design tab (the default):

1. In the Designs list on the left, click `c172-rc`. The model loads.
2. The scorecard (FAIL rows first) is in the right column, under the inspector, and always visible on the Design tab.
3. Click a part, or a row in the list, to open it in the inspector. Drag to orbit, scroll to zoom.
4. The top tabs are Design, Analysis, BOM/Budget, Build and Ledger. The Compare button next to them splits Design into two views: click designs in the list to fill slots A and B.

Stop with Ctrl+C. A new design appears in the list once `designs/<id>/plane.yaml` exists.

## 7. Where next

- [team-guide.md](team-guide.md): how each teammate works with Claude, the setups and the tasks (design, gates, standards, knowledge, FEA).
- [cli.md](cli.md): every command with its arguments.
- [pdl/README.md](pdl/README.md): the PDL language for `plane.yaml`.

The team rules, and the `plans/`, `ledger/` and `reviews/` process, can wait. You do not edit those folders.
