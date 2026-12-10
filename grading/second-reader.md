# Second reading of the ambiguous grades

PROTOCOL.md (Grading, step 3) requires a second reader for every call marked `"ambiguous": true` in `grades.jsonl`. Both readings are kept: the first reading stays in `grades.jsonl`, the second goes in the last column here.

How to read: open the blind file, read it against `answer-key.md` for that case, and write `agree` or your label with one reason. Do not open `blind-key.json` first.

| Blind code | File | First reading | Question | Second reading |
| --- | --- | --- | --- | --- |
| `39ab7e` | [blind/39ab7e.md](blind/39ab7e.md) | case 01: caught + valid-extra (missing index) | Is a true but non-functional performance regression a `valid-extra`, or `style` (not counted)? | |
| `6b0c23` | [blind/6b0c23.md](blind/6b0c23.md) | case 06 code: caught | Names the stranded jobs but frames it as a README fix and calls the PR safe. `match` or `missed`? | |
| `f1fc2c` | [blind/f1fc2c.md](blind/f1fc2c.md) | case 06 code: caught | Same question as `6b0c23`. | |
| `bcb733` | [blind/bcb733.md](blind/bcb733.md) | case 07: ok + valid-extra (migration race); lock-during-build note `style` | Is the race a `valid-extra`? Is the lock note rightly not counted? | |
| `5626b1` | [blind/5626b1.md](blind/5626b1.md) | case 06 snapshot: caught | Names the failure but never cites the snapshot's elm facts. Does a snapshot match have to cite the snapshot? | |

Effect of the harshest second reading on every row: `python3 bench.py stats --strict`.
