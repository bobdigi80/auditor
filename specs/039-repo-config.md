# 039: A per-repo config file
Status: Approved (2026-12-20). All open questions: recommendations accepted.

## Goal
Let a repo keep its scan defaults in a committed `auditor.toml`, so `auditor scan` in that repo needs no options. One example is `model = "sonnet"` for a repo whose rules are written down. The file lives in the repo being scanned, so it's untrusted input: it may choose settings within limits, but it can never raise Auditor's caps or switch off its safety checks.

## Scope
1. **`auditor.toml` at the scanned folder's root**, read by `auditor scan`:
   ```toml
   # Auditor's scan defaults for this repo. Command-line options win.
   model = "sonnet"          # "haiku" or "sonnet"
   effort = "high"           # "low", "medium" or "high"
   max_turns = 30            # at most 40, the built-in cap
   max_budget = 0.40         # dollars, estimated; at most 0.50, the built-in cap
   checker_feedback = true
   ```
   Every key is optional.
2. **Precedence:** an option given on the command line wins, then `auditor.toml`, then `ScanSettings`' defaults.
3. **`--no-config`** ignores the file. The start line says where each setting came from when any came from the file: `(effort high; caps: 30 turns, $0.40 est.; from auditor.toml: model, max_turns, max_budget)`.
4. **The Action passes `--no-config`**, so a pull request can't change its own audit's settings (see Q2).
5. Docs: a README section with the example above and the limits, the architecture's CLI section, an ADR (settings can come from the scanned repo, within limits), PLAN (backlog item done), the journal.

## Out of scope
- `auditor eval`: the samples have no config file, and eval cells must stay comparable, so eval ignores it.
- A user-level config file in the home folder. Possible later; it would be trusted, so it could have different limits.
- Any setting other than the five above: no output folder, no paths, nothing that reaches the agent's tools or the checker.

## Design
- **Parsing:** `tomllib` from the standard library (read-only TOML, Python 3.11+). No new package.
- **Reading the file:** through `RepoRoot.read_checked`, like every other read of the scanned repo, so a linked or hard-linked `auditor.toml` is refused as any other file would be. It's size-capped at 16 KB. A missing file means no config.
- **Validation:** a pydantic model, `RepoConfig`, with `extra="forbid"`:
  - `model`: `Literal["haiku", "sonnet"]` only, not a full model ID, so a repo can't pick a model whose cost the caps were never set for (Q3);
  - `effort`: `Effort`;
  - `max_turns`: 1 to the built-in default (40);
  - `max_budget`: above 0, up to the built-in default ($0.50);
  - `checker_feedback`: bool.

  Any error (bad TOML, an unknown key, a value out of range) stops the scan before any model call, with exit code 2 and a message naming the file and the key. The message goes through `safe_text`. A config that's wrong is never half-applied.
- **Precedence in the CLI:** typer can't tell a default from a value the user typed, so each option's default becomes `None`, and `_settings` fills in `option`, then `config`, then `ScanSettings()`. `--help` still shows the real defaults (the help text names them, read from `ScanSettings`), and a test checks that.
- **The caps stay caps.** The command line may still raise `--max-turns` and `--max-budget` as today (it's the user's own choice). The file only lowers them. That's checked in `RepoConfig`, and a test asserts the effective settings never exceed the built-in caps when only the file is used.

## New dependencies needing approval
None. `tomllib` is in the standard library.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
None. Tests use the fake client and check the settings passed to it.

## Acceptance criteria
- [ ] With the example file, `scan` runs with those settings (asserted on the settings the fake client receives), and the start line names the keys taken from the file.
- [ ] A command-line option beats the file for each of the five settings (a parametrised test).
- [ ] `--no-config` ignores the file; a missing file changes nothing.
- [ ] Refused, each with exit code 2 before any model call, a message naming the key, and the fake client never called:
  - bad TOML;
  - an unknown key;
  - `max_budget = 5.0`;
  - `max_turns = 500`;
  - `model = "claude-opus-5-5"`;
  - a file over 16 KB;
  - a hard-linked `auditor.toml` (everywhere), and a symlinked one (on Linux, in CI).
- [ ] `action.yml` passes `--no-config`. A workflow text test checks it, and a deliberate break (removing it) fails that test.
- [ ] `scan --help` still shows each option's default.
- [ ] ADR-028 records the trust rule: settings from the scanned repo may only choose within the built-in caps.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass; no recording goes stale.

## Test plan
Tests first for `RepoConfig` (every limit, unknown keys), then the precedence rules, then the CLI through the fake client. Each hostile case asserts the file was read and reached validation (not refused earlier for another reason) before asserting the refusal, as the handoff gotchas require. Deliberate breaks:
1. drop `extra="forbid"`: the unknown-key test fails;
2. raise `max_budget`'s limit to 5.0: the cap test fails;
3. apply the file after the command line: the precedence test fails.

## Risks and open questions
- **Q1: file name and place?** (a) `auditor.toml` at the scanned folder's root; (b) `.auditor/config.toml`; (c) `[tool.auditor]` in `pyproject.toml`. **Recommend (a).**
  - (b) sits in `.auditor/`, which ignores itself in git, so it couldn't be committed. It's also hidden from the agent on purpose.
  - (c) only suits Python repos, and two of our three samples are C#.
- **Q2: should the Action read the file?** (a) No: `--no-config`, with the Action's own inputs as the way to choose settings; (b) yes, within the limits. **Recommend (a).** On a pull request, the file comes from the PR author's branch, so a PR could choose its own audit's model or switch feedback off. The limits keep the cost bounded either way, but the workflow's owner should decide the settings.
- **Q3: allow full model IDs in the file?** (a) Aliases only (`haiku`, `sonnet`); (b) any model ID. **Recommend (a).** The caps were set from Haiku and Sonnet runs. A full ID stays available on the command line, where the user is choosing it.
- **Risk: the agent can read `auditor.toml`.** It's an ordinary file in the repo. That's harmless: the settings are applied before the agent starts, and the agent can't write.
- **Risk: `None` defaults in the CLI.** That changes how every scan option is declared. The existing CLI tests, the `--help` test and the "defaults come from `ScanSettings`" test (011) guard it.
