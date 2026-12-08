# W35-X1 recon: U20.3 Step 1, each teammate's design in one tool

Checked 2026-12-07. I read `.github/workflows/pages.yml`, `core/hangar/index.py` and `viewer/app.js` (it fetches only `data/index.json`, at lines 244 and 269). I did not find `design.propose` in `core/hangar/ops/design.py`, so I haven't verified how it opens a PR.

## Constraints that shape the choice
- **No backend.** The repo is public. The site is static Pages plus local Studio.
- **Pages build.** `pages.yml` runs only on push to main. It builds `viewer/data` with `plane build-index` and publishes via `upload-pages-artifact` and `deploy-pages`.
- **Index contents.** index.json (v2) already holds per-design entries, so a branch view is "same schema, different source".

## Approaches, same criteria

| # | Approach | How it works | Cost and complexity here | Adds / deletes (R47) | Risk |
|---|---|---|---|---|---|
| A | **Build-time all-branches index** | The Pages workflow also runs on push to any branch (and on a schedule). A step lists the remote branches, checks each out into a temp worktree, runs `plane build-index` and merges the entries into `viewer/data/branches/<branch>/index.json`. A top-level `branches.json` lists branch, last commit, author and the designs changed versus main. Compare reads `a=main` and `b=<branch>` from those static files. | Medium. About 40 lines of workflow plus a small `plane` op. No new runtime. Works on the public site and offline. | Adds one workflow step and one op. Deletes nothing, but the artifact grows (per-branch designs and GLBs). | Pages allows one deployment per repo and `concurrency` cancels in-progress runs, so every branch push redeploys the whole site. Data is stale until the build finishes. Size is bounded by the 10 GB tar limit (from the Pages docs I opened), but the repo uses LFS. |
| B | **Client-side fetch from GitHub API / raw** | The viewer calls `GET /repos/.../branches` (and `/contents` or raw) at runtime. The GitHub API supports CORS from any origin (docs opened). Unauthenticated access is 60 requests per hour per IP (docs opened), so use a few calls per view. | Low-medium for the branch list. High for the full views: the browser would need the `plane` logic (mass, validation, sweeps) that only exists as Python. | Adds a fetch layer to the viewer. Deletes nothing. It would duplicate index logic, which violates the "use plane for every operation" rule. | The 60/hour limit is hit fast by a team. Raw `plane.yaml` gives no computed mass or checks. LFS files (GLB) would need a different URL. |
| C | **Per-PR / per-branch preview deploys** (`rossjrw/pr-preview-action`) | Publishes each PR's build to `/pr-preview/pr-N/` on the `gh-pages` branch. It posts a sticky comment and removes the preview on close (README opened). | Medium. It needs Pages set to deploy from a branch, which means replacing the current `deploy-pages` flow. The action is strictly per PR, so branches without a PR have no preview. | Adds a third-party action. It would delete or rework the current artifact deploy. | Pages must be switched to branch deploys. Fork PRs are unsupported. A force-push on main wipes previews unless `clean-exclude` is set. Each preview is a separate site, so cross-branch compare needs hard-coded URLs. |
| D | **Local Studio reads git directly** | `studio.py` adds `/api/op/branches` and `/api/op/branch-index?ref=`. It runs `git fetch`, then `git worktree add` (or `git archive`) to a cache dir and `build-index` on it. The Design toggle gets a branch picker in place of the current two-design compare. | Low-medium. Uses plain git, no network service. | Adds two ops. Deletes nothing. | Local only, so it covers the teammate-on-laptop case but not "without installing". Worktree cleanup is needed. |
| E | **Reference: Onshape-style, hosted CAD** | Branch/merge built into the product. The help page I opened only introduces versioning and sharing and does not describe read-only links. | Not applicable (a paid hosted product that replaces the toolchain). | Would replace Studio. | Not evidence for read-only mechanics. I did not open the versions page, so I can't claim more. I tried the Fusion and DVC pages and did not open them, so there is nothing to cite from them. |

## Ranking
1. **A + D together (one data format, two producers).**
   - A is the only option that gives the public site the same read-only views with no installs, no rate limit, and `plane` as the sole computation engine.
   - D covers the local case from the same files.
   - Both emit `branches.json` plus per-ref `index.json`.
2. **B for the branch list only.** It is a cheap fallback for freshness, because the unauthenticated limit makes it unsuitable for the views themselves.
3. **C.** Rejected: it forces a Pages mode change and gives one site per PR.
4. **E.** Not a fit, and no usable source.

R56 "build console that syncs each person's login" is interpreted as: `branches.json` carries branch, owner (commit author or role), last commit time and the designs touched. The Design list then shows "who is working on what" and opens the latest design from each branch.

## Build outline (A + D)
1. **Branch index op.**
   - Add `plane build-branches` in `core/hangar/index.py`, with a thin CLI registration in the ops module.
   - For each ref it builds the per-design index into `<out>/branches/<slug>/` and writes `<out>/branches.json`: `[{ref, slug, author, date, sha, changed_designs}]`.
   - It reuses `design_entry`. Designs are tagged `branch` and `ref`. Keep the list to non-main branches with changes under `designs/`.
2. **Pages workflow.** Edit `.github/workflows/pages.yml`:
   - Trigger on push to all branches and on a nightly schedule.
   - Check out with `fetch-depth: 0`.
   - Replace the `build-index` step with `plane build-index` followed by `plane build-branches`.
   - Extend the existing assertion to check `branches.json`.
3. **Viewer (read-only).**
   - `viewer/app.js` fetches `branches.json` when present.
   - `viewer/modes/designs.js` shows a branch/owner picker.
   - `viewer/modes/compare.js` takes `a`/`b` as `ref:design` and loads from `data/branches/<slug>/index.json`. This keeps `#m=compare&a=&b=` working.
   - Edit mode stays disabled for non-main refs.
4. **Local Studio.** `core/hangar/studio.py` adds `/api/op/branches`, which runs `git fetch` and then the step 1 builder against a worktree cache. This is the same data shape, so the viewer needs no branching on source.

## Cheapest test
Run `plane build-branches --out %TEMP%\x` locally with one test branch. Then open `viewer` with `#m=compare&a=main:<id>&b=<branch>:<id>`.

## Open decisions for the conductor
- The keeper-per-design rule has no enforcement here. If it is wanted, GitHub CODEOWNERS or branch rulesets would be the place. I did not open those docs, so that is not a sourced recommendation.
- Whether per-branch GLBs (LFS) are published, or only the JSON.

## Sources opened
- https://docs.github.com/en/rest/branches/branches (2026-12-07): branch endpoints. The page says nothing on unauthenticated access.
- https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api (2026-12-07): 60 requests per hour unauthenticated.
- https://docs.github.com/en/rest/using-the-rest-api/using-cors-and-jsonp-to-make-cross-origin-requests (2026-12-07): CORS allowed from any origin.
- https://github.com/rossjrw/pr-preview-action (2026-12-07)
- https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages (2026-12-07)
- https://cad.onshape.com/help/Content/branching-merging.htm (2026-12-07): intro only.
