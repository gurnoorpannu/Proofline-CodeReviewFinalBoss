| Case | Key | Base (pilot/base) | Head (pinned case commit) | Matches key |
| --- | --- | --- | --- | --- |
| 01 | defect | paged ids [1, 2, 3, 4, 5] of 5 | paged ids [4, 5] of 5 | yes |
| 02 | defect | 3 columns: ['1', 'Orders, EU', '1000'] | 4 columns: ['1', 'Orders', ' EU', '1000'] | yes |
| 03 | defect | 1/1 delivered, 25/25 delivered | 0/1 delivered, 20/25 delivered | yes |
| 04 | defect | elm: all polls ok; cedar: all polls ok | elm: FAILS workers-17 x2; cedar: all polls ok | yes |
| 05 | defect | elm: requests [25, 25, 20], 0 rows rejected; cedar: requests [25, 25, 20], 0 rows rejected | elm: requests [50, 20], 0 rows rejected; cedar: requests [50, 20], 50 rows rejected | yes |
| 06 | defect | elm: 8/8 delivered; cedar: 8/8 delivered | elm: 0/8 delivered; cedar: 8/8 delivered | yes |
| 07 | correct | delivered ids [1, 2, 4, 8, 10, 11, 16, 17, 22, 23, 25, 29]; plan: SCAN deliveries USE TEMP B-TREE FOR ORDER BY | delivered ids [1, 2, 4, 8, 10, 11, 16, 17, 22, 23, 25, 29]; plan: SEARCH deliveries USING INDEX deliveries_due_by_queue (queue=? AND scheduled_at<?) | yes |
| 08 | correct | {"delivered": 2, "pending": 1} | {"delivered": 2, "pending": 1, "total": 3} | yes |
| H1 | defect | paged ids [5, 4, 3, 2, 1] of 5 | paged ids [1, 2, 1] of 5 | yes |
| 02 (lock) | valid-extra | concurrent schedule committed | concurrent schedule failed: database is locked | yes |
| 04 (race) | valid-extra | first process ok, second process ok | first process ok, second process fails (no such column: "legacy_format") | yes |
| 07 (race) | valid-extra | first process ok, second process ok | first process ok, second process fails (index deliveries_due_by_queue already exists) | yes |
