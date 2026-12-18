# Comparison

Estimated cost is the SDK's estimate; on a subscription it isn't a charge.

| Configuration | Sample | Runs | Recall | Textbook | Subtle | Precision | Decoys | Extras | Invented dropped | Fed back | Turns | Tokens in / out | Est. cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| haiku-5-5 medium | rooms | 3 | 0.60 (0.50-0.70) | 0.67 | 0.57 | 0.82 | 0 | 7 | 1 | - | 20.7 | 355,567 / 26,010 | $0.0304 |
| haiku-5-5 medium + feedback | rooms | 3 | 0.67 (0.60-0.80) | 0.67 | 0.67 | 0.84 | 0 | 8 | 0 | 1 | 22.0 | 440,331 / 33,875 | $0.0361 |
| haiku-5-5 high + feedback | rooms | 3 | 0.83 (0.80-0.90) | 0.78 | 0.86 | 0.70 | 2 | 15 | 0 | 0 | 28.0 | 474,988 / 57,462 | $0.0557 |
| sonnet-5-5 medium | rooms | 3 | 0.83 (0.80-0.90) | 0.89 | 0.81 | 0.93 | 0 | 7 | 2 | - | 16.3 | 185,480 / 14,536 | $0.3572 |
| sonnet-5-5 medium + feedback | rooms | 3 | 0.87 (0.80-0.90) | 0.89 | 0.86 | 1.00 | 0 | 5 | 0 | 0 | 16.0 | 165,163 / 13,357 | $0.3312 |
| sonnet-5-5 high + feedback | rooms | 3 | 0.97 (0.90-1.00) | 1.00 | 0.95 | 0.76 | 0 | 9 | 0 | 1 | 21.7 | 306,180 / 24,486 | $0.5801 |

### rooms: planted bugs found in k of N runs

| Bug | Difficulty | haiku-5-5 medium | haiku-5-5 medium + feedback | haiku-5-5 high + feedback | sonnet-5-5 medium | sonnet-5-5 medium + feedback | sonnet-5-5 high + feedback |
|---|---|---|---|---|---|---|---|
| B01 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B02 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B03 | textbook | 0 of 3 | 0 of 3 | 1 of 3 | 2 of 3 | 2 of 3 | 3 of 3 |
| B04 | subtle | 1 of 3 | 1 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B05 | subtle | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B06 | subtle | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B07 | subtle | 1 of 3 | 1 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B08 | subtle | 1 of 3 | 3 of 3 | 3 of 3 | 2 of 3 | 3 of 3 | 3 of 3 |
| B09 | subtle | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B10 | subtle | 0 of 3 | 0 of 3 | 0 of 3 | 0 of 3 | 0 of 3 | 2 of 3 |

### rooms: known extras found in k of N runs

| Extra | haiku-5-5 medium | haiku-5-5 medium + feedback | haiku-5-5 high + feedback | sonnet-5-5 medium | sonnet-5-5 medium + feedback | sonnet-5-5 high + feedback |
|---|---|---|---|---|---|---|
| E01 | 2 of 3 | 3 of 3 | 3 of 3 | 2 of 3 | 3 of 3 | 3 of 3 |
| E02 | 0 of 3 | 2 of 3 | 3 of 3 | 2 of 3 | 1 of 3 | 1 of 3 |
| E03 | 3 of 3 | 2 of 3 | 3 of 3 | 2 of 3 | 1 of 3 | 2 of 3 |
| E04 | 2 of 3 | 1 of 3 | 1 of 3 | 1 of 3 | 0 of 3 | 1 of 3 |
| E05 | 0 of 3 | 0 of 3 | 1 of 3 | 0 of 3 | 0 of 3 | 2 of 3 |
| E06 | 0 of 3 | 0 of 3 | 3 of 3 | 0 of 3 | 0 of 3 | 0 of 3 |
| E07 | 0 of 3 | 0 of 3 | 1 of 3 | 0 of 3 | 0 of 3 | 0 of 3 |
