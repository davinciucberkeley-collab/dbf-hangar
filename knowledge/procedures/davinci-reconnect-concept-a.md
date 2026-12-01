---
id: davinci-reconnect-concept-a
title: Davinci Reconnect Concept A
topic: davinci-reconnect-concept-a
source_repo: DBF-Combined @ be7a25b5
source_rows: [DAVINCI.md#s1, DAVINCI.md#s6, davinci-findings.md#D-264, davinci_import.json#package_ids]
created: 2026-11-30
verified: false
---

## Purpose
Reconnect to the concept A design data in DaVinci after a token expires or on a new machine, and push a new design snapshot without creating duplicates. Run before any DaVinci import of concept A.

## Steps
1. Put a new personal access token in the git-ignored `.env` of DBF-Combined as `DAVINCI_API_KEY`; never print or commit it. [DAVINCI.md#s1]
2. Check access with `python -I tools/davinci_status.py --project bbb1b6e0-63d1-4a95-8e6d-0e300beed2c9` (organisation `design-build-fly`, project `Concept A`). [DAVINCI.md#s1]
3. Import the design data onto a new branch `concept-a-snapshot-<sha>` with `tools/davinci_import_a.py --project <id> --sha <commit>`. [DAVINCI.md#s6]
4. When geometry changed: export per-part meshes from the gated GLB (`tools/davinci_export_meshes.py`), build STEPs (`tools/davinci_step_build.py`), build the lite whole-aircraft STEP (`tools/blender_decimate_whole.py`, `tools/mesh_to_step.py`), then upload and commit with `tools/davinci_geometry_a.py`. [davinci-findings.md#D-264]
5. Never use the DaVinci agent and never write `main`; a person changes main on purpose. [DAVINCI.md#s6]

## Checks and stop conditions
- Object ids are uuid5 under the namespace `uuid5(NAMESPACE_URL, "https://github.com/davinciucberkeley-collab/DBF-Combined/concept-a-snapshot")`; if it is lost, a re-run creates duplicates instead of updating. [davinci_import.json#package_ids]
- Package ids: root `7a556fc3-9624-5b25-9553-13347611b24f`, hard `0fa81edb-47ad-54a8-b047-236e0029ccac`, parts `e9ab1cd7-b5d5-52a2-a936-0ad81bc8761a`, bom `51c7184b-2671-5ac6-ac40-7b6a59a99abb`, reqs `f22e6fbb-80c9-5b29-a0db-928aac70f94f`, tests `2c955c34-c5b7-5011-ae73-444a2caec674`. [davinci_import.json#package_ids]
- Stop on 401 from the API (expired token, step 1); a 401 from the upload grant mid-run is handled by re-opening the session. [davinci-findings.md#D-264]
- Read API usage before and after each run; it stayed at 49.060351 USD through the 2026-11-30 run. [davinci-findings.md#D-264]

## Notes
Current snapshot: branch `concept-a-snapshot-be7a25b5` (D-264): data, 129 part STEPs, lite whole-aircraft STEP. Earlier: `concept-a-snapshot-2aba012d` (data at 2aba012d, STEP commit `bf0a3803`). The old test project `b53fed82-b072-43c2-9994-de76de845d93` and scratch branch `claude-scratch-20261123-2340` are deleted. `davinci-mapping.md` and `davinci-step-parts.csv` stay in DBF-Combined `docs/integration/`.
