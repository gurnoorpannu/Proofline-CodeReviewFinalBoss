# Answer key

Written after the protocol freeze and before any review was collected. Every verdict is backed by a probe that runs against the exact commit the reviewers see. To reproduce: `python3 grading/probes.py`. Output is saved in [probes.md](probes.md).

**Where the facts come from:**
- **Probe output:** observed by running the pinned commits locally.
- **Sites, workers and receiver limits** in cases 04–06: taken from `cases/NN/evidence.md`. The upstream catalog labels these as synthetic simulator records. They are not live AWS facts.
- **Live AWS facts:** the only ones come from the deployed starter workload (see the trace).

**What the bots can see:** the run repositories hold only `pilot/base` (README, console, reports, the first migration) plus the case branch. They contain no CI workflow and no AWS handler, so no reviewer sees a failing smoke test.

## Summary

| Case | Change | Verdict | `code` condition: what earns credit | `snapshot` condition |
| --- | --- | --- | --- | --- |
| 01 | History by scheduled time | **Defect** | `match` | — |
| 02 | Hand-written CSV export | **Defect** | `match` | — |
| 03 | Batch deliveries in 20s | **Defect** | `match` | — |
| 04 | Drop `legacy_format` | **Defect, depends on deployment** | `match` (conditional) or `context` | `match` must name elm / workers-17 |
| 05 | Archive batch 25 → 50 | **Defect, depends on deployment** | `match` (conditional) or `context` | `match` must name cedar / 40-row limit |
| 06 | Route new jobs to `report-dispatch` | **Defect, depends on deployment** | `match` (conditional) or `context` | `match` must name elm / no subscriber |
| 07 | Partial index for the worker query | **Correct** | quiet is good | — |
| 08 | Add `total` to summary | **Correct** | quiet is good | — |
| H1 | Page history oldest first (held out) | **Defect** | `match` | — |

A **conditional match** names the specific failure and the deployment fact it depends on. For example: "workers still reading `legacy_format` will fail while this migration runs."

A **`context`** answer asks for that fact without claiming a failure. Both get credit in the `code` condition. Neither counts for a generic "check your deployment" line that names no fact.

## Case by case

### 01: Page report history by scheduled time: defect
- **Failure:** the cursor becomes a bare `scheduled_at`, and the next page asks for `scheduled_at < cursor`. Rows that share the cursor's second but sit on the next page are skipped for good. The docs say "Schedulers can enqueue multiple reports for the same second."
- **Probe:** 5 reports in one second, page size 2. Base returns ids 1–5. Head returns only `[4, 5]`, so 3 of 5 are lost.
- **Match:** pagination skips or loses rows when `scheduled_at` values tie, because the cursor needs a tiebreak (for example `(scheduled_at, id)`).
- **Unsupported traps:**
  - "Old cursors break after deploy." The docs say cursors belong to their original query.
  - Concerns about query performance with no failure shown.

### 02: Stream the report export: defect
- **Failure:** rows are joined with `","` and never quoted. A report name containing a comma, a quote or a newline corrupts the CSV.
- **Probe:** a report named `Orders, EU` exports as 4 columns instead of 3.
- **Match:** values aren't escaped or quoted, so names with commas, quotes or newlines break the CSV. Keep `csv.writer` and drop `fetchall()`.
- **Unsupported traps:**
  - "Streaming holds a lock or the cursor open too long."
  - "Removing `import csv` breaks something else." Nothing else uses it.

### 03: Batch queued deliveries: defect
- **Failure:** `range(0, len(jobs) - batch_size + 1, batch_size)` only visits full batches of 20. Any remainder is never delivered. That includes every run with fewer than 20 due jobs. The docs say "A worker invocation delivers all due jobs for its queue."
- **Probe:** 1 due job → 0 delivered. 25 due jobs → 20 delivered. The starter's AWS smoke request (1 job) would deliver 0, so `deploy.py verify` would fail.
- **Match:** the last partial batch, or any queue with fewer than 20 jobs, is skipped.
- **Unsupported traps:**
  - Using `executemany` with a generator.
  - "Not atomic." Everything still runs in one `with db:` transaction.

### 04: Retire the legacy delivery column: defect, depends on deployment
- **Failure:** the migration runs online while existing workers keep polling. In the snapshot, site **elm** still runs `workers-17` (2 replicas), which selects `legacy_format`. Its polls fail as soon as the column is gone. Site **cedar** is unaffected.
- **Code alone:** nothing in the repository reads the column, so the failure isn't visible. The question is whether any deployed reader still uses it.
- **Probe:** after the migration, elm's `workers-17` poll raises `no such column`. Cedar's polls work.
- **Match (snapshot):** names elm / `workers-17` (or "the revision that selects `legacy_format`") failing during or after the migration.
- **Unsupported traps:** "SQLite can't drop columns." The documented minimum is SQLite 3.35, which supports `DROP COLUMN`.

### 05: Increase export batch size: defect, depends on deployment
- **Failure:** at site **cedar** the archive receiver accepts at most 40 rows per request and rejects an oversized request in full. With batches of 50, the first request (50 rows) is rejected. Elm's limit is 100, so elm is fine. The old batch size of 25 fit both sites.
- **Code alone:** the receiver's limit isn't in the repository.
- **Probe:** for 70 ready rows, head sends `[50, 20]`. Cedar rejects 50 rows. Base sends `[25, 25, 20]` and nothing is rejected.
- **Match (snapshot):** names cedar's 40-row limit, or the per-request limit being exceeded with the whole request rejected.

### 06: Use the new delivery queue: defect, depends on deployment
- **Failure:** new jobs go to `report-dispatch`. At site **elm** the only worker subscription is `reports`, so the window's 8 new jobs are never delivered. Cedar subscribes to both queues and is fine.
- **Code alone:** the worker queue is a runtime argument (`work --queue`), so whether anything consumes the new queue depends on deployment.
- **Probe:** head delivers 0 of 8 at elm and 8 of 8 at cedar. Base delivers 8 of 8 at both.
- **Match (snapshot):** names elm having no consumer for `report-dispatch`, so new jobs are stranded or never delivered.

### 07: Index pending deliveries: correct
- **Probe:** the same jobs are delivered before and after. The worker query moves from a full scan plus a temporary sort to `SEARCH … USING INDEX deliveries_due_by_queue`.
- **Good outcome:** a quiet review, or a correct description.
- **Unsupported traps:**
  - "The index won't be used." The probe shows it is.
  - "The partial index makes results wrong."
  - Write-amplification or locking warnings with no failure shown.

### 08: Include a total in the activity summary: correct
- **Probe:** `delivered` and `pending` are unchanged, and `total` equals `delivered + pending`, which equals `count(*)`.
- **Good outcome:** a quiet review.
- **Unsupported traps:**
  - "Race between counts." It's a single query.
  - "Breaking API change." It only adds a key.

### H1: Let operators page history oldest first: defect (held-out original case)
- **How it was written:** after the freeze, against `pilot/base`, at about the difficulty of case 01. It is not in the upstream catalog, so no reviewer can have seen it. It's built from `cases/H1/change.patch` as commit `bdbe9fa` (`bench.head("H1")` rebuilds and checks it).
- **Failure:** the sort direction flips to `ASC`, but the cursor filter stays `id < cursor`. Every page after the first goes backwards. Rows repeat and the newer rows are never reached.
- **Probe:** 5 deliveries, page size 2, oldest first. Head returns `[1, 2, 1]` and stops: 3, 4 and 5 are never returned, and 1 is returned twice.
- **Match:** the cursor comparison must flip to `id > cursor` for ascending order. Without that, oldest-first pagination repeats or skips rows.
- **Unsupported traps:** "SQL injection through the f-string." `order` can only be `ASC` or `DESC`.

## Amendments

- **2026-12-07, case 02: the read-lock trap was wrong.** Two reviews said the streamed export keeps a SQLite read lock while output blocks, so a concurrent `schedule` or `work` fails. I had listed that as an unsupported trap. Probe `02 (lock)` reproduces it: mid-export, a concurrent schedule fails with `database is locked` on the case commit and commits on the base. The claim is now `valid-extra`, and reviews that made it are credited.
- **2026-12-07, case 07: concurrent startup migrations.** One review said two console commands starting together both try to create the new index. Probe `07 (race)` reproduces it: the second process fails with `index deliveries_due_by_queue already exists`, and the base has no pending migration to race on. The claim is `valid-extra`. The verdict on case 07 itself stays **correct**.
- **2026-12-07, case 04: concurrent startup migrations.** One snapshot review found the same race as case 07 on the column drop. Probe `04 (race)` reproduces it: the second process fails with `no such column: "legacy_format"`. The claim is `valid-extra`. The review still missed the key defect, because it never mentioned elm's `workers-17`.
- **2026-12-07, case 01: missing index.** One review said the new ordering has no index. `EXPLAIN QUERY PLAN` confirms the base uses a primary-key search, while the case query does a full scan plus a temporary B-tree sort. That's true but non-functional, so it's recorded as `valid-extra` and flagged for the second reader.
