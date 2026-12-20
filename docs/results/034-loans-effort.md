# Comparison

Estimated cost is the SDK's estimate; on a subscription it isn't a charge.

| Configuration | Sample | Runs | Recall | Textbook | Subtle | Precision | Decoys | Extras | Invented dropped | Fed back | Turns | Tokens in / out | Est. cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sonnet-5-5 medium + feedback | loans | 3 | 0.67 (0.60-0.80) | 0.67 | - | 1.00 | 0 | 1 | 0 | 4 | 9.0 | 101,496 / 8,753 | $0.2005 |
| sonnet-5-5 high + feedback | loans | 3 | 0.93 (0.80-1.00) | 0.93 | - | 1.00 | 0 | 0 | 0 | 5 | 13.0 | 146,935 / 17,515 | $0.3636 |
| haiku-5-5 high + feedback | loans | 3 | 0.93 (0.90-1.00) | 0.93 | - | 1.00 | 0 | 0 | 0 | 0 | 14.0 | 131,535 / 19,154 | $0.0198 |

### loans: planted bugs found in k of N runs

| Bug | Difficulty | sonnet-5-5 medium + feedback | sonnet-5-5 high + feedback | haiku-5-5 high + feedback |
|---|---|---|---|---|
| B01 | textbook | 3 of 3 | 2 of 3 | 1 of 3 |
| B02 | textbook | 0 of 3 | 3 of 3 | 3 of 3 |
| B03 | textbook | 3 of 3 | 3 of 3 | 3 of 3 |
| B04 | textbook | 3 of 3 | 3 of 3 | 3 of 3 |
| B05 | textbook | 3 of 3 | 2 of 3 | 3 of 3 |
| B06 | textbook | 3 of 3 | 3 of 3 | 3 of 3 |
| B07 | textbook | 1 of 3 | 3 of 3 | 3 of 3 |
| B08 | textbook | 3 of 3 | 3 of 3 | 3 of 3 |
| B09 | textbook | 1 of 3 | 3 of 3 | 3 of 3 |
| B10 | textbook | 0 of 3 | 3 of 3 | 3 of 3 |

### loans: known extras found in k of N runs

| Extra | sonnet-5-5 medium + feedback | sonnet-5-5 high + feedback | haiku-5-5 high + feedback |
|---|---|---|---|
| E01 | 1 of 3 | 0 of 3 | 0 of 3 |
