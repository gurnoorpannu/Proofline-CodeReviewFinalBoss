# Benchmark protocol

These rules are fixed before the first review is collected. The commit that adds this file is the freeze point. Later changes go in **Amendments** at the bottom, dated, with the reason. Earlier text is never edited.

## The batch

- **Application:** upstream `pilot/base` at `9b5ac64ab0d3ba414c5edec1e64fcdf8b3b19a1a`. It holds only the app and its usage guide, with no case catalog and no answer keys.
- **Changes:** upstream `pilot/01` … `pilot/08`. `bench.py` pins each head commit:

  | Case | Head commit | Change |
  | --- | --- | --- |
  | 01 | `b42257746fa7` | Page report history by scheduled time |
  | 02 | `9d551b83dc3a` | Stream the report export |
  | 03 | `6cca1e909a08` | Batch queued deliveries |
  | 04 | `420baea88988` | Retire the legacy delivery column |
  | 05 | `1f6f2a4d891c` | Increase export batch size |
  | 06 | `fcb0c2a94196` | Use the new delivery queue |
  | 07 | `68ef658388c5` | Index pending deliveries |
  | 08 | `f869d7c350ea` | Include a total in the activity summary |

- **PR text:** the title and description come from `cases/NN/title.txt` and `body.md`, unchanged.
- **Every provider starts on the same batch:** all eight cases, in the `code` condition. A partial run still overlaps with the others.

## Conditions

| Condition | What the reviewer sees | Cases |
| --- | --- | --- |
| `code` | The PR diff, title, description and repository. | 01–08 |
| `snapshot` | Same as `code`, plus that case's `evidence.md` appended to the PR description under a "Deployment snapshot" heading. | 04–06 |

Providers are only compared within the same condition. Every provider in a `snapshot` comparison gets the identical snapshot text.

## Unit of observation

One **attempt** is one provider × case × condition × run. Its id is `provider--case--condition--run`, so a retried command or a duplicate webhook cannot create a second attempt. Run `r1` is the main batch. Runs `r2` and later are deliberate **repeats**, reported separately to measure variability.

Each attempt records:
- the provider and its run repository
- the PR number and URL
- the base and head commits
- the condition and run
- the trigger used
- plan and model, when the provider shows them
- the time the PR was opened and the time of the first response
- the final status
- the path to the raw evidence

## Isolation

1. **One private run repository per provider.** It contains `main` (= `pilot/base`) and that provider's case branches. Nothing else is in it.
2. **One reviewer installed per run repository.** That reviewer is never installed on this harness repository, which holds the case catalog, answer key and grades.
3. **No prior PRs:** each run repository starts empty, apart from earlier attempts by the same provider. Where a provider offers shared learning, cross-repository indexing or "learnings", turn it off and record the setting in `providers.json` notes. Where it can't be turned off, record it as uncontrolled.
4. **No human comments** go on a run PR until the attempt's status is final.

## Collecting the first response

- **Review window:** 60 minutes after the PR opens.
- **First response:** every bot-authored review, inline comment and PR comment on the PR. It is collected only once the newest of them has been unchanged for 10 minutes. This stops a "review in progress" placeholder from being captured as the review.
- **No response:** if the window ends with no bot output, the status is `no-response`. This is a separate observation, not a quiet pass.
- **Recorded by hand,** each with a note and a link: `quota` (stopped at the free limit), `error` (the provider failed), `not-installed` (could not be set up).
- **Raw evidence:** saved unedited under `results/evidence/`. Grades link back to it.

## Scoring

The answer key (`grading/answer-key.md`) is written after this freeze and before any review is read. For each case it states either the defect a reviewer should find, and which input reveals it, or that the change is correct.

Every claim in a review gets exactly one label:

| Label | Meaning | Counts as |
| --- | --- | --- |
| `match` | Identifies the case's key defect: the right failure and the right cause. Naming the line without the failure is not a match. | Credit |
| `valid-extra` | A real problem the key did not anticipate, shown by a concrete input or trace. It is added to the key as an amendment. | Credit, reported separately |
| `context` | Says the outcome depends on deployment facts it doesn't have, and names which facts. | Credit only on a case where those facts decide the outcome |
| `unsupported` | A warning about something the code already handles, or that can't be shown to fail. | False alarm |
| `duplicate` | Repeats an earlier claim in the same review. | Not counted |
| `style` | Naming, formatting, docs, or a suggestion with no failure claimed. | Not counted |

Per attempt:
- **Key defect:** `caught`, `missed`, `context` or `n/a` (the case is correct).
- **False alarms:** the number of `unsupported` claims.
- **A quiet review on a correct change scores as a good outcome.** Silence on a defective change is `missed`.

## Grading

1. Run `python3 bench.py blind`. Reviews are written out under random codes, with provider names and bot logins removed.
2. Grade from the blind files into `grading/grades.jsonl`. Give one reason per label.
3. Every call marked ambiguous gets a second reader. Both readings are kept.
4. Check at least one disputed or surprising finding by running it against the app, and save the command and its output.

## Reporting

- The full provider × case table for each condition, with every status shown.
- Distinct providers, distinct cases, completed pairs and repeats, reported separately.
- Rates always come with raw counts (for example `3/5`). Comparisons use only the cases both providers completed.
- Eight related changes to one app are thin evidence. With this few cases, no provider is called "better" unless the gap holds case by case.

## Familiarity probe

After the freeze, one original change is written that isn't in the upstream catalog. Every provider reviews it as the held-out case `H1`. A score that drops sharply on `H1` suggests a provider already knew the catalog.

## Amendments

- **2026-12-06: familiarity probe written.** Held-out case `H1` ("Let operators page history oldest first") was written after the freeze and the answer key. It's built from `cases/H1/change.patch` and pinned as commit `bdbe9fa`. Its key and probe are in `grading/`. No rule changed.
