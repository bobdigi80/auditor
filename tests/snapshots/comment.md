<!-- auditor:pr-comment -->
## Auditor: 3 verified findings (2 in files this PR changes)

`claude-haiku-5-5`, medium effort, checker feedback · 12 turns · 51,000 tokens in, 2,000 out · est. cost $0.0123

The checker dropped 1 finding whose quote it couldn't find at the cited line, or that weren't valid.

### In files this PR changes

**high** · bug · `app.py:12`
**Off by one in the loop**

```python
total = total - 1
```

Why it matters\.

*Fix:* How to fix it\.

**low** · bug · `app.py:30`
**Unused import**

```python
import os
```

Why it matters\.

*Fix:* How to fix it\.

<details>
<summary>1 finding elsewhere in the scanned folder</summary>

**medium** · bug · `lib/util.py:5`
**Swallowed error**

```python
except Exception:
    pass
```

Why it matters\.

*Fix:* How to fix it\.

</details>

---
<sub>[Auditor](https://github.com/bobdigi80/auditor) checks every quoted line against the code before showing it. Findings are a review aid, not a verdict. The cost is the SDK's estimate. · [This run](https://github.com/o/r/actions/runs/1)</sub>
