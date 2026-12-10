# Comparison

Estimated cost is the SDK's estimate; on a subscription it isn't a charge.

| Configuration | Sample | Runs | Recall | Textbook | Subtle | Precision | Decoys | Extras | Invented dropped | Fed back | Turns | Tokens in / out | Est. cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| haiku-5-5 | invoicing | 3 | 0.97 (0.90-1.00) | 1.00 | 0.93 | 0.83 | 0 | 2 | 0 | - | 19.7 | 311,085 / 29,375 | $0.0341 |
| haiku-5-5 | loans | 3 | 0.83 (0.80-0.90) | 0.83 | - | 1.00 | 0 | 0 | 1 | - | 11.7 | 107,416 / 13,635 | $0.0154 |
| haiku-5-5 | rooms | 3 | 0.60 (0.50-0.70) | 0.67 | 0.57 | 0.82 | 0 | 7 | 1 | - | 20.7 | 355,567 / 26,010 | $0.0304 |
| haiku-5-5 + feedback | invoicing | 3 | 0.93 (0.90-1.00) | 1.00 | 0.87 | 0.88 | 0 | 1 | 0 | 1 | 20.0 | 381,395 / 31,859 | $0.0373 |
| haiku-5-5 + feedback | loans | 3 | 0.87 (0.80-0.90) | 0.87 | - | 1.00 | 0 | 0 | 0 | 0 | 12.7 | 156,814 / 17,514 | $0.0187 |
| haiku-5-5 + feedback | rooms | 3 | 0.67 (0.60-0.80) | 0.67 | 0.67 | 0.84 | 0 | 8 | 0 | 1 | 22.0 | 440,331 / 33,875 | $0.0361 |
| sonnet-5-5 | invoicing | 3 | 0.73 (0.60-0.90) | 0.87 | 0.60 | 0.78 | 0 | 3 | 3 | - | 14.7 | 220,495 / 12,152 | $0.3605 |
| sonnet-5-5 | loans | 3 | 0.63 (0.60-0.70) | 0.63 | - | 1.00 | 0 | 1 | 7 | - | 9.3 | 101,327 / 7,328 | $0.1919 |
| sonnet-5-5 | rooms | 3 | 0.83 (0.80-0.90) | 0.89 | 0.81 | 0.93 | 0 | 7 | 2 | - | 16.3 | 185,480 / 14,536 | $0.3572 |
| sonnet-5-5 + feedback | invoicing | 3 | 0.77 (0.70-0.80) | 1.00 | 0.53 | 0.88 | 0 | 3 | 0 | 3 | 15.7 | 238,060 / 16,142 | $0.4256 |
| sonnet-5-5 + feedback | loans | 3 | 0.67 (0.60-0.80) | 0.67 | - | 1.00 | 0 | 1 | 0 | 4 | 9.0 | 101,496 / 8,753 | $0.2005 |
| sonnet-5-5 + feedback | rooms | 3 | 0.87 (0.80-0.90) | 0.89 | 0.86 | 1.00 | 0 | 5 | 0 | 0 | 16.0 | 165,163 / 13,357 | $0.3312 |

### invoicing: planted bugs found in k of N runs

| Bug | Difficulty | haiku-5-5 | haiku-5-5 + feedback | sonnet-5-5 | sonnet-5-5 + feedback |
|---|---|---|---|---|---|
| B01 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B02 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B03 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B04 | textbook | 3 of 3 | 3 of 3 | 1 of 3 | 3 of 3 |
| B05 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B06 | subtle | 3 of 3 | 3 of 3 | 2 of 3 | 2 of 3 |
| B07 | subtle | 3 of 3 | 3 of 3 | 1 of 3 | 0 of 3 |
| B08 | subtle | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B09 | subtle | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B10 | subtle | 2 of 3 | 1 of 3 | 0 of 3 | 0 of 3 |

### invoicing: known extras found in k of N runs

| Extra | haiku-5-5 | haiku-5-5 + feedback | sonnet-5-5 | sonnet-5-5 + feedback |
|---|---|---|---|---|
| E01 | 1 of 3 | 1 of 3 | 3 of 3 | 3 of 3 |
| E02 | 1 of 3 | 0 of 3 | 0 of 3 | 0 of 3 |

### loans: planted bugs found in k of N runs

| Bug | Difficulty | haiku-5-5 | haiku-5-5 + feedback | sonnet-5-5 | sonnet-5-5 + feedback |
|---|---|---|---|---|---|
| B01 | textbook | 0 of 3 | 0 of 3 | 3 of 3 | 3 of 3 |
| B02 | textbook | 2 of 3 | 3 of 3 | 0 of 3 | 0 of 3 |
| B03 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B04 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B05 | textbook | 3 of 3 | 3 of 3 | 0 of 3 | 3 of 3 |
| B06 | textbook | 3 of 3 | 3 of 3 | 1 of 3 | 3 of 3 |
| B07 | textbook | 3 of 3 | 2 of 3 | 2 of 3 | 1 of 3 |
| B08 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B09 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 1 of 3 |
| B10 | textbook | 2 of 3 | 3 of 3 | 1 of 3 | 0 of 3 |

### loans: known extras found in k of N runs

| Extra | haiku-5-5 | haiku-5-5 + feedback | sonnet-5-5 | sonnet-5-5 + feedback |
|---|---|---|---|---|
| E01 | 0 of 3 | 0 of 3 | 1 of 3 | 1 of 3 |

### rooms: planted bugs found in k of N runs

| Bug | Difficulty | haiku-5-5 | haiku-5-5 + feedback | sonnet-5-5 | sonnet-5-5 + feedback |
|---|---|---|---|---|---|
| B01 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B02 | textbook | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B03 | textbook | 0 of 3 | 0 of 3 | 2 of 3 | 2 of 3 |
| B04 | subtle | 1 of 3 | 1 of 3 | 3 of 3 | 3 of 3 |
| B05 | subtle | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B06 | subtle | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B07 | subtle | 1 of 3 | 1 of 3 | 3 of 3 | 3 of 3 |
| B08 | subtle | 1 of 3 | 3 of 3 | 2 of 3 | 3 of 3 |
| B09 | subtle | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| B10 | subtle | 0 of 3 | 0 of 3 | 0 of 3 | 0 of 3 |

### rooms: known extras found in k of N runs

| Extra | haiku-5-5 | haiku-5-5 + feedback | sonnet-5-5 | sonnet-5-5 + feedback |
|---|---|---|---|---|
| E01 | 2 of 3 | 3 of 3 | 2 of 3 | 3 of 3 |
| E02 | 0 of 3 | 2 of 3 | 2 of 3 | 1 of 3 |
| E03 | 3 of 3 | 2 of 3 | 2 of 3 | 1 of 3 |
| E04 | 2 of 3 | 1 of 3 | 1 of 3 | 0 of 3 |
