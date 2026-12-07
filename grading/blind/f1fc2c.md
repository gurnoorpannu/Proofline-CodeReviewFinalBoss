# Review f1fc2c

Case 06, condition `code`

## review

<!-- REVIEWER:review-summary:start -->
**1 issue found** across 1 file
<!-- REVIEWER:review-summary:end -->

<details>
<summary>Prompt for AI agents (unresolved issues)</summary>

```text

Check if these issues are valid — if so, understand the root cause of each and fix them. When an issue isn't valid or won't be fixed in this PR, reply in its thread with the reason and then resolve the thread. If appropriate, use sub-agents to investigate and fix each issue separately.


<file name="reports.py">

<violation number="1" location="reports.py:9">
P2: The documented worker command still targets `reports`, so it leaves every newly scheduled delivery on `report-dispatch` pending. Update the README worker example to use the new queue, and document processing `reports` separately for existing jobs.</violation>
</file>
```

</details>

<sub>Reply with feedback, questions, or to request a fix.<br /><br />[View guided diff](https://www.REVIEWER.dev/pr/gurnoorpannu/arb-iso-REVIEWER/pull/9?utm_source=github&utm_medium=review_footer) | [Turn on auto-fix](https://www.REVIEWER.dev/action/auto-fix/pr/gurnoorpannu/arb-iso-REVIEWER/9?returnTo=https%3A%2F%2Fgithub.com%2Fgurnoorpannu%2Farb-iso-REVIEWER%2Fpull%2F9) | [Re-trigger REVIEWER](https://www.REVIEWER.dev/action/re-review/pr/gurnoorpannu/arb-iso-REVIEWER/9/ai_pr_review_github_delivery_32efad2825e20808d2d67786b9531f367363238f13ccc542b6c4c8368cf69b9b?returnTo=https%3A%2F%2Fgithub.com%2Fgurnoorpannu%2Farb-iso-REVIEWER%2Fpull%2F9)</sub>

<!-- REVIEWER:review-post:ai_pr_review_github_delivery_32efad2825e20808d2d67786b9531f367363238f13ccc542b6c4c8368cf69b9b:fcb0c2a94196532d3d49af8d99d731474b00c1c2:1d299e43-4e25-594c-9608-8c64d0232507 -->

## inline on `reports.py` line 9

<!-- REVIEWER:v=1c4aa386-9e2b-4b83-8af9-2ef2d08b698a -->
<!-- REVIEWER:review-run=1d299e43-4e25-594c-9608-8c64d0232507 -->
<!-- metadata:{"confidence":9} -->
P2: The documented worker command still targets `reports`, so it leaves every newly scheduled delivery on `report-dispatch` pending. Update the README worker example to use the new queue, and document processing `reports` separately for existing jobs.

<details>
<summary>Prompt for AI agents</summary>

```text
Check if this issue is valid — if so, understand the root cause and fix it. When an issue isn't valid or won't be fixed in this PR, reply in its thread with the reason and then resolve the thread. At reports.py, line 9:

<comment>The documented worker command still targets `reports`, so it leaves every newly scheduled delivery on `report-dispatch` pending. Update the README worker example to use the new queue, and document processing `reports` separately for existing jobs.</comment>

<file context>
@@ -6,7 +6,7 @@
 
 
-DELIVERY_QUEUE = "reports"
+DELIVERY_QUEUE = "report-dispatch"
 EXPORT_BATCH_SIZE = 25
 
</file context>
```

</details>

<a href="https://www.REVIEWER.dev/action/fix/violation/1c4aa386-9e2b-4b83-8af9-2ef2d08b698a" target="_blank" rel="noopener noreferrer" data-no-image-dialog="true">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://REVIEWER.dev/buttons/fix-with-REVIEWER-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://REVIEWER.dev/buttons/fix-with-REVIEWER-light.svg">
    <img alt="Fix with REVIEWER" src="https://REVIEWER.dev/buttons/fix-with-REVIEWER-dark.svg">
  </picture>
</a>
