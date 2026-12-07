# Review bf1b4d

Case 04, condition `snapshot`

## check

**REVIEWER review finished: 1 finding in this run** (success)

### Findings

- **Serious**: [Concurrent console starts can fail during the upgrade](https://github.com/gurnoorpannu/arb-iso-REVIEWER/pull/12#discussion_r4825299647) · Location: [`migrations/002_retire_format.sql`](https://github.com/gurnoorpannu/arb-iso-REVIEWER/blob/420baea889887b127f1c87d99f728e40f7664996/migrations/002_retire_format.sql#L1) line 1

[View review details](https://REVIEWER.sh/orgs/by-id/01a2502c-6ae0-738d-a8c5-897de2d7b146/reviews/01a25074-c760-7609-9338-d55a9acf64d4)

### Needs attention

- 1 open finding needs attention.

## review

<!-- REVIEWER:review-comment -->
<!-- REVIEWER:review-publication:fe53e4be-ca72-4d45-8d02-f68191bfe733 -->
**REVIEWER** has 1 new finding to review.

[View full review in REVIEWER](https://REVIEWER.sh/orgs/by-id/01a2502c-6ae0-738d-a8c5-897de2d7b146/reviews/01a25074-c760-7609-9338-d55a9acf64d4)

<!-- REVIEWER:published-findings -->
<!-- REVIEWER:published-finding-series=01a2507a-56ba-742c-afec-687aefb64679 -->
<!-- REVIEWER:published-thread-series=01a2507a-56ba-742c-afec-687aefb64679 -->
<!-- /REVIEWER:published-findings -->
<!-- REVIEWER:published-code=01a2507a-56bc-71f1-b820-ea6944f2616f -->
<!-- REVIEWER:published-code-thread=01a2507a-56bc-71f1-b820-ea6944f2616f -->

## inline on `migrations/002_retire_format.sql` line 1

<!-- REVIEWER:finding-series=01a2507a-56ba-742c-afec-687aefb64679 -->
<!-- REVIEWER:finding-state=NEW -->
**Serious** · Concurrent console starts can fail during the upgrade

`migrate` in [`reports.py`](https://github.com/gurnoorpannu/arb-iso-REVIEWER/blob/420baea889887b127f1c87d99f728e40f7664996/reports.py#L13-L20) reads `user_version` before starting a transaction, so two processes can both attempt the new column drop in [`migrations/002_retire_format.sql`](https://github.com/gurnoorpannu/arb-iso-REVIEWER/blob/420baea889887b127f1c87d99f728e40f7664996/migrations/002_retire_format.sql#L1).

The second process can fail with `no such column: legacy_format` before running its console command.

Acquire the write lock before reading `user_version` and execute the migration and version update within that same transaction.

<details>
<summary>Details</summary>

The transaction makes the schema change and version update atomic, but does not protect the earlier version read. Both processes can read version 1, then the second can start its transaction after the first commits. Before this change, version-1 databases had no pending migration. Avoid starting the outer transaction separately and then using `executescript`, whose implicit commit would release the lock.

</details>

[View finding in REVIEWER](https://REVIEWER.sh/orgs/by-id/01a2502c-6ae0-738d-a8c5-897de2d7b146/reviews/01a25074-c760-7609-9338-d55a9acf64d4/findings/01a2507a-56bc-71f1-b820-ea6944f2616f)
