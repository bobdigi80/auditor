# Comparison

Estimated cost is the SDK's estimate; on a subscription it isn't a charge.

| Configuration | Sample | Runs | Recall | Textbook | Subtle | Precision | Decoys | Extras | Invented dropped | Fed back | Turns | Tokens in / out | Est. cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sonnet-5-5 medium + feedback | invoicing | 3 | 0.77 (0.70-0.80) | 1.00 | 0.53 | 0.88 | 0 | 3 | 0 | 3 | 15.7 | 238,060 / 16,142 | $0.4256 |
| sonnet-5-5 high + feedback | invoicing | 3 | 1.00 (1.00-1.00) | 1.00 | 1.00 | 0.88 | 0 | 3 | 0 | 4 | 19.7 | 347,901 / 26,967 | $0.6260 |

### invoicing: planted bugs found in k of N runs

| Bug | Difficulty | sonnet-5-5 medium + feedback | sonnet-5-5 high + feedback |
|---|---|---|---|
| B01 | textbook | 3 of 3 | 3 of 3 |
| B02 | textbook | 3 of 3 | 3 of 3 |
| B03 | textbook | 3 of 3 | 3 of 3 |
| B04 | textbook | 3 of 3 | 3 of 3 |
| B05 | textbook | 3 of 3 | 3 of 3 |
| B06 | subtle | 2 of 3 | 3 of 3 |
| B07 | subtle | 0 of 3 | 3 of 3 |
| B08 | subtle | 3 of 3 | 3 of 3 |
| B09 | subtle | 3 of 3 | 3 of 3 |
| B10 | subtle | 0 of 3 | 3 of 3 |

### invoicing: known extras found in k of N runs

| Extra | sonnet-5-5 medium + feedback | sonnet-5-5 high + feedback |
|---|---|---|
| E01 | 3 of 3 | 3 of 3 |
| E02 | 0 of 3 | 0 of 3 |
