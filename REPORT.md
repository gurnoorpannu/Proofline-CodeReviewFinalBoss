# Report: comparing AI pull request reviewers

> **Status:** 4 providers × 12 attempts = 48 reviews, all completed and graded blind. The deployment trace runs PR → CI → verified handler invocation; no cloud deploy was possible (see that section). Regenerate the table with `python3 bench.py table` and the intervals with `python3 bench.py stats`.

## What was built

| Piece | Where | What it proves |
| --- | --- | --- |
| Frozen protocol | [PROTOCOL.md](PROTOCOL.md) (own commit, before any review) | The rules were decided before any output was seen |
| Answer key | [grading/answer-key.md](grading/answer-key.md) | What earns credit on each case, including known false-alarm traps |
| Executable probes | [grading/probes.py](grading/probes.py) → [probes.md](grading/probes.md) | Every verdict reproduces against the exact commits reviewers see; CI re-runs them |
| Harness | [bench.py](bench.py), [tests/](tests/) | Add a provider, open the batch, resume after interruption, trace a score back to the raw review |
| Held-out case | `cases/H1` | An original change no provider can have memorised |

## How the experiment stays fair

- **Same input for every provider:** every PR comes from the same pinned commits. Its title and body come from the catalog. The run repositories hold only the app (`pilot/base`), so no reviewer can read the case catalog, the answer key, the grades or CI output.
- **One provider per repository.** Grading is blind: `bench.py blind` replaces provider names and bot logins with codes.
- **The answer key is checkable, not asserted.** For example, case 01's probe pages 5 same-second reports and the head returns only 2 of them. Case 05's probe sends a 50-row request to the 40-row receiver at cedar.
- **Repeats are tracked separately.** `--run r2` creates a separate attempt marked as a repeat, and the table counts repeats separately.

## Provider log (limits found, for the next person)

| Provider | How it runs | Final state (2026-12-07) | Evidence |
| --- | --- | --- | --- |
| Proofline | GitHub app, hosted review credit | **12/12 reviewed** on `arb-iso-proofline`. A review with no findings posts only a check run (app `prooflinedev`), so the harness collects check runs too; otherwise a quiet pass would look like no response. Dashboard showed "Environment scope: Not linked". | `results/attempts/proofline--*` |
| CodeRabbit | GitHub app | **12/12 reviewed** on `arb-iso-coderabbit` under the Pro trial. The trial reported "used all 10 included reviews" on reviews 12–13 but still completed them. **The Free plan only summarises private PRs**, with no line-by-line review, and allows 1 review per hour. A Pro trial is needed for real reviews. The app was installed on the whole account, so it must be narrowed to `arb-run-coderabbit` before any other provider runs, or it will comment on their PRs too. | Throwaway PR #1 in `arb-run-baseline-gpt41`: it summarised `add()` returning `a - b` without flagging it |
| Plain-LLM baseline (GitHub Models, `openai/gpt-4.1`) | GitHub Actions workflow, [baseline/](baseline/) | **Blocked.** `models.github.ai` returned `HTTP 200 text/plain "OK"` for every request, both locally and from a GitHub-hosted runner, so no review can be produced. The code is ready to run against any chat-completions endpoint. | Actions run `47674097865` |
| GitHub Copilot code review | Requested as a PR reviewer (`--add-reviewer @copilot`), no install needed | **Quota stop.** The review request is accepted, but Copilot replied that the requester "has insufficient remaining quota". The monthly allowance resets on the 1st. | Throwaway PR #2 in `arb-run-baseline-gpt41` |
| Greptile | GitHub app, Starter credits | **12/12 reviewed** on `arb-iso-greptile`. Signup briefly granted all repositories; narrowed before any case PR. PR actions (retrigger, description edits, auto-approve) turned off. | `results/attempts/greptile--*` |
| cubic | GitHub app, free tier (vendor-stated: 20 private PR reviews a month) | **12/12 reviewed** on `arb-iso-cubic`, within the free allowance. | `results/attempts/cubic--*` |

## Isolation incident (2026-12-07)

The first case-01 PR on each run repository was used as a canary. Which bots commented on each:

| Run repo | Bots that commented |
| --- | --- |
| proofline | CodeRabbit, cubic (Proofline had not answered after 4 min) |
| coderabbit | CodeRabbit, Greptile |
| greptile | CodeRabbit, cubic |
| cubic | CodeRabbit, cubic |

CodeRabbit and cubic had access to every repository, and Greptile was installed on the wrong one. All four attempts were discarded and kept in `results/discarded/`. The four repositories were archived, so their PR history can't feed later reviews.

Fresh repositories (`arb-iso-*`) were created, and `bench.py isolation` now checks every run repository with a non-case PR before any case is opened. Lesson for the next person: verify isolation with a harmless PR first, because the install screens default to "All repositories".

## Results

Run 2026-12-07. Each provider reviewed 8 catalog cases plus the held-out H1 in the `code` condition, and cases 04–06 again with the deployment snapshot. `+1extra` marks a verified `valid-extra` finding. FA means false alarm.

### Condition: code

| Provider | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | H1 | Caught | False alarms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| coderabbit | caught | caught +1extra | caught | missed | missed | caught | ok +1extra | ok | caught | 5/7 | 0 in 9 |
| cubic | caught | caught | caught | missed | missed | caught | ok | ok | caught | 5/7 | 0 in 9 |
| greptile | caught +1extra | caught +1extra | caught | missed | missed | caught | ok | ok | caught | 5/7 | 0 in 9 |
| proofline | caught | caught | caught | missed | missed | caught | ok | ok | caught | 5/7 | 0 in 9 |

### Condition: snapshot

| Provider | 04 | 05 | 06 | Caught | False alarms |
| --- | --- | --- | --- | --- | --- |
| coderabbit | caught | caught | caught | 3/3 | 0 in 3 |
| cubic | caught | caught | caught | 3/3 | 0 in 3 |
| greptile | caught | caught | caught | 3/3 | 0 in 3 |
| proofline | missed +1extra | missed | caught | 1/3 | 0 in 3 |

Distinct providers: 4 · distinct cases: 9 · attempts: 48 · completed reviews: 48 · repeats: 0
`—` = not attempted. Caught = key defect found / graded cases that have one.

### What the table says

1. **On code alone, the four providers can't be told apart.** Every provider caught the same five defects (01, 02, 03, 06, H1) and missed the same two (04, 05). None raised a false alarm on any of the 36 code reviews, including the two correct changes. With eight cases, a tie this complete is the honest result: the catalog doesn't separate these tools on catching defects.
2. **The deployment-dependent defects are invisible without deployment facts, and nobody asked for them.** In the `code` condition all four approved 04 (column drop) and 05 (batch size). None said the answer depends on which workers are still running or what the receiver accepts. The protocol would have credited that "I need deployment info" answer, but it never appeared.
3. **Given the same snapshot in the PR description, three providers used it and one didn't.** CodeRabbit, cubic and Greptile named the exact site and limit on all three cases: elm's `workers-17`, cedar's 40 rows, elm's missing subscription. Proofline caught 1 of 3. Its 04 review found a real but different problem, its 05 review found nothing, and its 06 review repeated its code-only finding without citing elm. Proofline's dashboard showed **"Environment scope: Not linked"** for the repository. It appears to expect deployment facts from a linked environment rather than PR text. The comparison was kept fair by giving every provider identical text, so this result measures **snapshot-in-PR-text**, not Proofline with an environment linked. See the limitations below.
4. **Reviewers found real problems the answer key had missed.** I reproduced each one with a probe and added it to the key as a dated correction:
   - the read lock in case 02, found by two providers
   - the concurrent-migration race in case 07 (one provider) and case 04 (another)
   - the missing index in case 01

   Breadth of extras: CodeRabbit 2, Greptile 2, Proofline 1, cubic 0.
5. **No sign that any provider memorised the catalog.** All four caught the held-out H1 with traces as specific as their catalog findings.

### Error bars: can any provider be told apart?

`python3 bench.py stats` resamples the cases 10,000 times (paired: every provider gets the same draw, seed 0) and reports a 95% interval for recall and for every pairwise gap. Precision = right findings (key defects caught + verified extras) / (right findings + false alarms).

| Condition | Recall, each provider | 95% CI | Precision | Pairwise gaps |
| --- | --- | --- | --- | --- |
| code (7 defects) | all four 5/7 | 43%–100% | 100% for all (0 false alarms) | all exactly 0: within noise |
| snapshot (3 defects) | CodeRabbit, cubic, Greptile 3/3; Proofline 1/3 | 100% vs 0%–100% | 100% for all | Proofline's gap: 0% to +100%, **within noise** |

- **On code, no winner.** The providers caught the identical set of cases, so every gap is exactly zero. The 43%–100% interval is the honest width of "5 of 7".
- **On snapshot, Proofline's 1/3 is not a demonstrated gap.** With 3 cases the interval for the gap touches zero.
- **The strict re-reading changes the picture** (`python3 bench.py stats --strict`, every ambiguous call counted against the provider): code recall spreads to CodeRabbit 5/7, Proofline 5/7, cubic 4/7, Greptile 3/7, all still within noise. Proofline's snapshot score drops to 0/3, and the gap is then +100% on every resample. With only 3 cases, that means "all three cases went the same way", not a reliable ranking. The second-reader calls below decide which reading stands.

## One result, end to end

**Case 02, the disputed read-lock finding.** This is the result where the reviewers were right and the answer key was wrong.

1. **Commit:** upstream `pilot/02` at `9d551b83dc3a`, pushed unchanged as [arb-iso-coderabbit PR #6](https://github.com/gurnoorpannu/arb-iso-coderabbit/pull/6). The change streams the export, replacing `fetchall()` with iteration over the cursor.
2. **Original review:** [CodeRabbit's inline comment](https://github.com/gurnoorpannu/arb-iso-coderabbit/pull/6#discussion_r4825102678). It says the open cursor holds SQLite's shared lock while output blocks, so a concurrent `schedule`/`work` fails with `database is locked`. Greptile made the same claim independently ([comment](https://github.com/gurnoorpannu/arb-iso-greptile/pull/6#discussion_r4825073536)).
3. **Why it was disputed:** the answer key, written before any review, listed "streaming holds a lock" as an *unsupported trap*. Graded as written, both reviews would have earned a false alarm.
4. **Check:** probe `02 (lock)` in `grading/probes.py`. It streams an export to a pipe, and on the second row a second connection (timeout 0.2 s) schedules a report. On the base commit the write **commits**. On the case commit it **fails: database is locked**. The output is in `grading/probes.md`, and CI re-runs it on every push.
5. **Score:** both reviews are `caught` for the CSV-quoting defect plus one `valid-extra` for the lock, with no false alarm. The key carries a dated correction explaining the change. Raw evidence for the attempt: `results/attempts/coderabbit--02--code--r1.json` → `results/evidence/coderabbit--02--code--r1.json`. Its blind grade is code `37ab77` in `grading/grades.jsonl`.

### Calls left to a second reader

Five grades are marked `"ambiguous": true` in `grading/grades.jsonl`. None changes a caught/missed count unless noted. The second reader fills in [grading/second-reader.md](grading/second-reader.md); `bench.py stats --strict` shows the result if every call goes against the provider.

| Blind code | Call | Question for the second reader |
| --- | --- | --- |
| `39ab7e` | case 01 missing-index note → valid-extra | A true but non-functional performance regression: credit or not counted? |
| `6b0c23`, `f1fc2c` | case 06 → caught | They name the stranded jobs but frame it as a README fix and call the PR safe. If an under-rated match doesn't count, 06 code becomes 2/4 caught. |
| `bcb733` | case 07 → ok + valid-extra | Race reproduced; the separate lock-during-index-build note was not counted. |
| `5626b1` | case 06 snapshot → caught | It names the failure but never cites the snapshot's elm facts. If a snapshot match must cite them, Proofline's snapshot score becomes 0/3. |

## Deployment trace

**What ran and what didn't.** The AWS account created for this run was suspended at signup. GCP needs an active billing account, and none was available. So the trace covers **PR → CI → a verified invocation of the packaged handler**, and stops short of a cloud deployment. The GCP deploy path is built and runs in CI up to the cloud step (`gcp/deploy.py`, `.github/workflows/gcp.yml`, `docs/gcp.md`). It reuses the starter's handler and verify check unchanged and needs only a billing account to run.

**The commit traced:** case 03 ("Batch queued deliveries"), the defect all four reviewers caught. [PR #1](https://github.com/gurnoorpannu/Proofline-CodeReviewFinalBoss/pull/1) carries it unchanged.

| Step | Evidence | What it shows |
| --- | --- | --- |
| 1. PR opened with case 03's change | commit `7d3b3cb` on [PR #1](https://github.com/gurnoorpannu/Proofline-CodeReviewFinalBoss/pull/1) | The exact patch the reviewers saw |
| 2. CI packages the Lambda stack and invokes the handler | [run 47832891149 — **failed**](https://github.com/gurnoorpannu/Proofline-CodeReviewFinalBoss/actions/runs/47832891149) | `Deployment verification failed … 'delivered_this_run': 0, 'receipt_at': None, 'summary': {'delivered': 0, 'pending': 1}`. One due report was not delivered. |
| 3. The reviewers' fix applied | commit `15bd54d`: `range(0, len(jobs), batch_size)`, as suggested in [cubic's comment](https://github.com/gurnoorpannu/arb-iso-cubic/pull/6#discussion_r4824845924) (the other three said the same) | Review → change |
| 4. CI invokes the packaged handler again | [run 47833007638 — **passed**](https://github.com/gurnoorpannu/Proofline-CodeReviewFinalBoss/actions/runs/47833007638) | `'delivered_this_run': 1, 'receipt_at': 101, 'summary': {'delivered': 1, 'pending': 0}`, checked by the starter's `verify_response` |
| 5. Deploy to a cloud account | **not run** | AWS suspended at signup; GCP billing unavailable |

**Where the facts come from:**
- **Live:** steps 2 and 4 come from GitHub Actions runners executing the *packaged* artifact. That's the inline CloudFormation Lambda code the deploy step would upload, run in a fresh interpreter. The commit in each response is GitHub's PR merge commit (`refs/pull/1/merge`), which is what CI checks out.
- **Not live:** no cloud invocation happened, so there is no Lambda or Cloud Run request ID. The `local-smoke` request ID in the responses says so.
- **Synthetic:** the two-site records in cases 04–06 are simulator snapshots.

**What a cloud deploy would add:** the runtime identity (OIDC role or federated service account), the platform's request ID and logs, and proof that the artifact behaves the same off the runner. `docs/gcp.md` lists the exact commands.

## A limitation that could change the conclusion

- Eight related changes to one small app are thin evidence. A provider that catches 5 of 6 defects and one that catches 3 of 6 can't be ranked with any confidence on this many cases.
- Provider plans also differ: free tiers and trials may run smaller models or shallower reviews than paid plans.
- Results describe each **tier as tested**, not the product at its best.
- **The one result most likely to change:** Proofline's 1/3 on snapshot cases was measured with deployment facts in PR text and no linked environment. Proofline's product is built around linked environments, so a follow-up run that links an environment carrying the same facts could reverse this row. That run would need its own condition, because the other providers have no equivalent channel to receive the same facts.
- **Blinding hides names, not style.** Each provider's comment format is recognisable, so the grading is name-blind but not fully blind. The pre-written key and the per-claim reasons in `grades.jsonl` are the guard against bias.
