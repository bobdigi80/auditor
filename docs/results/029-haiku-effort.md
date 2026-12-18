# Comparison

Estimated cost is the SDK's estimate; on a subscription it isn't a charge.

| Configuration | Sample | Runs | Recall | Textbook | Subtle | Precision | Decoys | Extras | Invented dropped | Fed back | Turns | Tokens in / out | Est. cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| haiku-5-5 medium + feedback | invoicing | 3 | 0.93 (0.90-1.00) | 1.00 | 0.87 | 0.88 | 0 | 1 | 0 | 1 | 20.0 | 381,395 / 31,859 | $0.0373 |
| haiku-5-5 high + feedback | invoicing | 3 | 0.97 (0.90-1.00) | 1.00 | 0.93 | 0.91 | 0 | 4 | 0 | 1 | 20.7 | 310,765 / 42,727 | $0.0439 |
| sonnet-5-5 high + feedback | invoicing | 3 | 1.00 (1.00-1.00) | 1.00 | 1.00 | 0.88 | 0 | 3 | 0 | 4 | 19.7 | 347,901 / 26,967 | $0.6260 |

### invoicing: planted bugs found in k of N runs

| Bug | Difficulty | haiku-5-5 medium + feedback | haiku-5-5 high + feedback | sonnet-5-5 high + feedback |
|---|---|---|---|---|
| B01 | textbook | 3 of 3 | 3 of 3 | 3 of 3 |
| B02 | textbook | 3 of 3 | 3 of 3 | 3 of 3 |
| B03 | textbook | 3 of 3 | 3 of 3 | 3 of 3 |
| B04 | textbook | 3 of 3 | 3 of 3 | 3 of 3 |
| B05 | textbook | 3 of 3 | 3 of 3 | 3 of 3 |
| B06 | subtle | 3 of 3 | 3 of 3 | 3 of 3 |
| B07 | subtle | 3 of 3 | 3 of 3 | 3 of 3 |
| B08 | subtle | 3 of 3 | 3 of 3 | 3 of 3 |
| B09 | subtle | 3 of 3 | 3 of 3 | 3 of 3 |
| B10 | subtle | 1 of 3 | 2 of 3 | 3 of 3 |

### invoicing: known extras found in k of N runs

| Extra | haiku-5-5 medium + feedback | haiku-5-5 high + feedback | sonnet-5-5 high + feedback |
|---|---|---|---|
| E01 | 1 of 3 | 2 of 3 | 3 of 3 |
| E02 | 0 of 3 | 2 of 3 | 0 of 3 |
