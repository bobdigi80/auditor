# Review checklist

Reviews (agent or human) check changes against this list and cite item IDs (e.g. "P2").

Only add a rule once it has actually been asked for: a review comment, a CLAUDE.md rule or a decision. When a human catches something this list missed, add a line.

## C. Conventions (house style)
C1 <to be filled in after the 001 pilot, with only the rules I actually care about>

## D. Design
D1 Functions return typed objects (pydantic models or dataclasses), not bare dicts or tuples, so fields can be added without breaking callers.
D2 Settings someone will change (model, caps) are CLI options or config, not hard-coded. Don't add settings nobody will tune.
D3 Depend on abstractions where a seam exists (the model client is swappable for a fake or a replay).
D4 Permanent failures fail fast; no endless retries. Retries only for transient API errors, bounded.
D5 Missing required configuration (e.g. no API key for a live run) stops with a clear message.
D6 Pass dependencies in (arguments, constructors) rather than reaching for globals.
D7 New dependencies are permissively licensed (MIT, Apache-2.0, BSD, ISC, PSF or similar). Check the version that actually installs.

## O. Operability
O1 Every run prints and saves what it did: model, turns, tokens in and out, cost, duration.
O2 Errors carry enough context to diagnose (which tool, which path, which turn). No secrets in logs or run output.

## S. Security
Report only issues that are plausibly exploitable or leak data, with the concrete scenario.
S3 No string-built shell commands or paths from model or user input.
S6 File handling checks size and prevents path traversal (see P1).
S7 No secrets in code, committed config, recordings or run output.
S10 New or updated dependencies have no known vulnerabilities.

## P. Project-specific
P1 Every tool path is resolved and confirmed to be inside the target root; `..`, absolute paths and symlinks pointing outside are rejected.
P2 No live API calls in tests or CI. Tests use a fake client or recordings.
P3 Every model output passes schema validation and the checker before anything uses it.
P4 Every run reports token counts and cost, and respects the turn, token and cost caps.
P5 Agent tools are read-only. A tool that writes, executes or reaches the network needs an ADR.
P6 Sample repos and recordings contain only code written for this project: nothing from an employer or anyone's private code.

## Known false positives (don't raise)
- Planted bugs inside `samples/`: they are deliberate and listed in each sample's answer key.
