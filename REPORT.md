# Report: comparing AI pull request reviewers

> **Status:** the harness, protocol, answer key and held-out case are done. Reviews are pending provider installs. Sections marked _pending_ get filled in from `python3 bench.py table` and the saved evidence.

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

| Provider | How it runs | State on 2026-12-06 | Evidence |
| --- | --- | --- | --- |
| Proofline | GitHub app, hosted review credit | Run repo ready (`arb-run-proofline`); app not yet installed | — |
| CodeRabbit | GitHub app | **The Free plan only summarises private PRs**, with no line-by-line review, and allows 1 review per hour. A Pro trial is needed for real reviews. The app was installed on the whole account, so it must be narrowed to `arb-run-coderabbit` before any other provider runs, or it will comment on their PRs too. | Throwaway PR #1 in `arb-run-baseline-gpt41`: it summarised `add()` returning `a - b` without flagging it |
| Plain-LLM baseline (GitHub Models, `openai/gpt-4.1`) | GitHub Actions workflow, [baseline/](baseline/) | **Blocked.** `models.github.ai` returned `HTTP 200 text/plain "OK"` for every request, both locally and from a GitHub-hosted runner, so no review can be produced. The code is ready to run against any chat-completions endpoint. | Actions run `47674097865` |
| GitHub Copilot code review | Requested as a PR reviewer (`--add-reviewer @copilot`), no install needed | **Quota stop.** The review request is accepted, but Copilot replied that the requester "has insufficient remaining quota". The monthly allowance resets on the 1st. | Throwaway PR #2 in `arb-run-baseline-gpt41` |
| Greptile | GitHub app, Starter credits | Not yet installed | — |
| cubic | GitHub app, free tier (vendor-stated: 20 private PR reviews a month) | Not yet installed | — |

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

_Pending._ Run `python3 bench.py table` and paste the output here. The table shows every provider × case cell, including no-response, quota, error and not-attempted. It lists distinct providers, distinct cases, completed reviews and repeats as separate counts.

## One result, end to end

_Pending:_ commit → original review comment → behaviour verified with the probe → score assigned.

## Live deployment trace

_Pending AWS:_ PR → CI (`check.yml` packages and smoke-tests the commit) → `aws.yml` deploys to Lambda → `deploy.py verify` invocation receipt.

**Where the facts come from:** the Lambda receipt is the only live AWS fact. The two-site records in cases 04–06 are synthetic simulator snapshots. Probe results are local runs of the pinned commits.

## A limitation that could change the conclusion

- Eight related changes to one small app are thin evidence. A provider that catches 5 of 6 defects and one that catches 3 of 6 can't be ranked with any confidence on this many cases.
- Provider plans also differ: free tiers and trials may run smaller models or shallower reviews than paid plans.
- Results describe each **tier as tested**, not the product at its best.
