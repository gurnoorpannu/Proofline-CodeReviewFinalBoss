# Review fba18c

Case 07, condition `code`

## comment

<!-- REVIEWER_summary -->

<h2>Confidence Score: 5/5<a href="https://app.REVIEWER.com/api/retrigger?id=132633793&amp;sig=7a7588104bb3ecf815a55a1c0b51fa1e0d6db81769570a551c175add52b3a836"><picture><source media="(prefers-color-scheme: dark)" srcset="https://REVIEWER-static-assets.s3.amazonaws.com/badges/RetriggerDark.svg?v=2"><source media="(prefers-color-scheme: light)" srcset="https://REVIEWER-static-assets.s3.amazonaws.com/badges/Retrigger.svg?v=2"><img alt="Retrigger" src="https://REVIEWER-static-assets.s3.amazonaws.com/badges/Retrigger.svg?v=2" align="right"></picture></a><a href="https://app.REVIEWER.com/-/switch-tenant?tenant=gurnoor&amp;next=%2Fgurnoorpannu%2Farb-iso-REVIEWER%2Fpull%2F11&amp;utm_source=REVIEWER_review&amp;utm_medium=github&amp;utm_campaign=view_in_REVIEWER"><picture><source media="(prefers-color-scheme: dark)" srcset="https://REVIEWER-static-assets.s3.amazonaws.com/badges/ViewInREVIEWERDark.svg?v=2"><source media="(prefers-color-scheme: light)" srcset="https://REVIEWER-static-assets.s3.amazonaws.com/badges/ViewInREVIEWER.svg?v=2"><img alt="View in REVIEWER" src="https://REVIEWER-static-assets.s3.amazonaws.com/badges/ViewInREVIEWER.svg?v=2" align="right"></picture></a></h2>

**[Low impact]** This PR appears safe to merge.

<h3>Summary</h3>

Adds a partial index to speed up finding pending deliveries by queue and scheduled time.
- The worker’s due-job lookup can use an index ordered by queue and time.

<!-- REVIEWER_confidence_score:5 -->

<sub>Reviews (1) · Last reviewed commit: ["Index pending deliveries"](https://github.com/gurnoorpannu/arb-iso-REVIEWER/commit/68ef658388c5cc9ec890d030918fb6a0b36ea369) · [Reviewed by REVIEWER](https://www.REVIEWER.com/?utm_source=REVIEWER_review&utm_medium=github&utm_campaign=review_private)</sub>
