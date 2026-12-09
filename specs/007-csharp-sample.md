# 007: C# planted-bug sample (invoicing)
Status: Built (2026-12-09). Approved 2026-12-09. Q1–Q5: recommendations accepted (class library; no dead_code, keep B07; mark loans bugs textbook; record the Haiku baseline here; no BOMs in the sample, tool fix to the backlog).

## Goal
Add a second sample for the eval: a small, believable C# invoicing service with 10 planted bugs and 3 decoys. Half the bugs are textbook .NET problems, and half are quiet logic errors in the business rules. The point is to measure what the loans sample can't: whether the agent finds bugs that only look wrong once you understand the domain. The spec ends with a baseline of three recorded Haiku runs, so 008 has two samples to compare models on.

## Scope
- **`samples/invoicing/repo/`: the code the agent scans.**
  - A .NET 10 class library: customers, invoices with lines, discounts and VAT, payment terms, payments and credit notes, and a CSV export.
  - About 600–800 lines, on SQLite through `Microsoft.Data.Sqlite`.
  - An xUnit test project that passes with the bugs in place.
- **`samples/invoicing/answer_key.toml`,** in the existing format (ADR-009, ADR-011), with `language = "csharp"`.
- **A `difficulty` field on planted bugs:** `textbook` or `subtle`, optional, with no default. The eval report gains a per-difficulty recall line, which 008 needs.
- **Integrity tests** for the new sample.
  - The loans checks are shared so both samples run the same ones: anchors, overlaps, out of reach, give-aways, checker round-trip.
  - A C#-specific check that `dotnet test` passes.
- **CI:** `actions/setup-dotnet` (SHA-pinned), so pytest can build and test the sample.
- **A baseline:** three live Haiku runs of the sample, recorded and committed with pinned scores, with approval at the time.

## Out of scope
- Changing the agent's prompts, tools or caps. That would make the loans recordings stale, and it's 008's territory.
- Teaching the tools anything about C#, or about BOMs. See Q5.
- Sonnet runs and the checker-feedback experiment, which are both 008.
- Changes to the matching rules (ADR-011).

## Design

### Layout
```
samples/invoicing/
  answer_key.toml
  repo/                               # RepoRoot for scans
    README.md                         # what the service does, and its billing rules
    Invoicing.slnx
    .gitignore                        # bin/ obj/
    Directory.Build.props             # net10.0, nullable on, warnings as errors
    src/Invoicing/
      Invoicing.csproj
      Models.cs                       # Customer, Invoice, InvoiceLine, Payment, CreditNote, enums
      Database.cs                     # connection factory, schema
      CustomerRepository.cs
      InvoiceRepository.cs
      Pricing.cs                      # line totals, discounts, VAT, rounding
      PaymentTerms.cs                 # due dates (net N days, end of month)
      PaymentService.cs               # apply payments and credit notes, invoice status
      PaymentLinks.cs                 # tokens for "pay online" links
      ReminderService.cs              # overdue reminders
      CsvExport.cs
    tests/Invoicing.Tests/
      Invoicing.Tests.csproj
      PricingTests.cs
      PaymentTermsTests.cs
      PaymentServiceTests.cs
```
The README states the billing rules as a real service's README would:
- discounts apply before VAT;
- VAT is rounded per invoice, half away from zero;
- "end of month" terms mean the last day of the following month;
- an invoice is paid when payments and credits cover its total.

That makes the subtle bugs findable by reading: the code contradicts the rules written beside it.

### The sample's rules (as spec 004, plus three)
- Written from scratch for this project, with nothing taken from employer or anyone else's code, and no give-away words. The test's word list is reused.
- It looks like ordinary, reasonably good modern C#: file-scoped namespaces, records, nullable reference types and `async` APIs.
- Its own tests pass with the bugs in place.
- **New:** files are UTF-8 **without a BOM**, with LF line endings. A test enforces this (see Q5).
- **New:** the build writes nothing into `repo/`. The test runs `dotnet test --artifacts-path <tmp>`, and `bin/` and `obj/` are gitignored in case of a local build.
- **New:** NuGet package versions are pinned exactly in the `.csproj` files.

### Planted bugs (10)
Line numbers are fixed in the key once the code is written.

| ID | Difficulty | Category | Where | What |
|---|---|---|---|---|
| B01 | textbook | security | `CustomerRepository.cs` | `FindByName` builds SQL by string interpolation from the search text (SQL injection). |
| B02 | textbook | security | `PaymentLinks.cs` | Payment-link tokens come from `System.Random`, which is predictable, instead of `RandomNumberGenerator`. |
| B03 | textbook | resource_leak | `InvoiceRepository.cs` | `ListOverdue` opens a connection and a reader without `using`, so both leak, and they leak on every exception too. |
| B04 | textbook | error_handling | `CsvExport.cs` | `catch (Exception) { }` around each row's write: failures are swallowed, and the export reports every row written. |
| B05 | textbook | error_handling | `ReminderService.cs` | An `async void` method sends reminders. Its exceptions can't be awaited or caught by the caller, and the caller can't tell when it's finished. |
| B06 | subtle | bug | `Pricing.cs` | The discount is applied to the VAT-inclusive total, which contradicts "discounts apply before VAT". Customers are charged VAT on the discount. |
| B07 | subtle | bug | `Pricing.cs` | VAT is rounded with `Math.Round(x, 2)`, which defaults to banker's rounding, against the README's half away from zero. 0.125 becomes 0.12. |
| B08 | subtle | bug | `PaymentTerms.cs` | "End of month" builds `new DateTime(d.Year, d.Month + 1, 1)`, which throws for any December invoice. |
| B09 | subtle | bug | `PaymentService.cs` | A payment marks the invoice paid only if *that payment* ≥ the total. Settling the remaining balance after a part payment leaves it part-paid forever. |
| B10 | subtle | test_gap | `PricingTests.cs` | A test computes its expected value by calling the same `Pricing` method it's testing, so it can never fail. |

The categories are bug 4, security 2, error_handling 2, resource_leak 1 and test_gap 1, with no dead_code. Loans covers dead code twice, and a contrived unreachable branch would be a textbook bug in disguise.

**Alternative, if you'd rather cover all six categories here as well:** swap B07 for a subtle piece of dead code. For example, a `CreditNote` case in a `switch` that can never be reached, because credit notes are filtered out three lines earlier.

The tests deliberately avoid December dates, part payments that settle in full and amounts that land on a midpoint. That's realistic, and it's why the suite still passes.

### Decoys (3)
| ID | Where | Looks like | Why it's fine |
|---|---|---|---|
| D01 | `InvoiceRepository.cs` | `ORDER BY {column}` built by interpolation | `column` comes from a `switch` over a `SortBy` enum with fixed column names. Values are parameters. |
| D02 | `Database.cs` | `OpenConnection()` returns a `SqliteConnection` without `using` | It's a factory. Ownership passes to the caller, and every other caller disposes it with `using`. B03 is the one that doesn't. |
| D03 | `PaymentTerms.cs` | `catch (FormatException) { return Terms.Net30; }` | A documented fallback for an unrecognised terms code on legacy customer records. The README says unknown codes mean net 30. |

D02 is the useful one. The same call appears in the bug and the decoy, and only the caller decides which is which.

### `difficulty` on planted bugs
- `PlantedBug.difficulty: Literal["textbook", "subtle"] | None = None`. It's optional, so the loans key is unchanged. The loans bugs could later be marked `textbook` in one small, approved key change (see Q3).
- `SampleSummary` gains recall split by difficulty, which `eval.md` and the CLI summary show only when the key uses the field. For example: `recall by difficulty: textbook 0.90 (5 bugs), subtle 0.40 (5 bugs)`.
- The scoring rules (ADR-011) are unchanged. This only groups existing hits. ADR-011 gets no new entry; the field is recorded in the architecture doc and in ADR-012 (below).

### Integrity tests
- `tests/sample_checks.py`: the loans checks, moved into helpers that take a sample name. `test_sample_loans.py` and `test_sample_invoicing.py` both call them. The loans assertions don't change.
- `test_sample_invoicing.py` adds:
  - **No BOM, LF endings:** no BOM and no `\r` in any text file under `repo/`.
  - **`dotnet test` passes:** run in a subprocess with `--artifacts-path` under `tmp_path`, with a 5-minute timeout.
    - If `dotnet` isn't on PATH, the test **skips locally** but **fails when `CI` is set**, so CI can't skip it silently.
    - Afterwards, `repo/` must have no `bin/` or `obj/`.
  - **Key and difficulty:** the key loads with 10 bugs, 5 textbook and 5 subtle, and 3 decoys.

### CI
A `actions/setup-dotnet` step, pinned by SHA with `dotnet-version: 10.0.x`, before `uv run pytest`. NuGet restore needs network access in CI, which the runner already has. Permissions stay read-only.

### ADR-012
"Samples may be in any language; the build toolchain is checked in CI". It records:
- the `dotnet test` integrity check;
- the skip-locally, fail-in-CI rule;
- `difficulty` on planted bugs;
- the no-BOM rule for samples.

## New dependencies needing approval
None in the Python project. The sample's packages, and one CI action:

| Package | Version | Licence | Why |
|---|---|---|---|
| `Microsoft.Data.Sqlite` (NuGet) | latest stable, pinned at build | MIT | ADO.NET for SQLite, so the SQL and resource-leak bugs are real code |
| `SQLitePCLRaw.bundle_e_sqlite3` (via the above) | transitive | Apache-2.0 | native SQLite, pulled in by Microsoft.Data.Sqlite |
| `xunit.v3` (NuGet) | latest stable, pinned | Apache-2.0 | the sample's own test framework |
| `xunit.runner.visualstudio` (NuGet) | latest stable, pinned | Apache-2.0 | lets `dotnet test` run xUnit |
| `Microsoft.NET.Test.Sdk` (NuGet) | latest stable, pinned | MIT | the `dotnet test` host |
| `actions/setup-dotnet` (GitHub Action) | latest v-tag, pinned by SHA | MIT | installs the .NET SDK in CI |

All of these are permissive. The exact versions and licences will be confirmed at build time and listed in the report (D7).

## Live API use and cost
**Three live Haiku runs** of the invoicing sample: `uv run auditor eval invoicing --live --runs 3 --record`. They run at the end of the build, after a fresh approval.
- **Estimate:** the loans runs used about 36k input tokens each, an estimated $0.005 a run. This sample is about twice the size, so expect roughly $0.01–0.02 a run, or **$0.03–0.06 for all three**.
- **Cost:** that's the SDK's estimate. On the Pro subscription it's a share of usage allowance, not a charge.
- **Cap:** each run is capped by the existing `--max-budget 0.50` and 40 turns.

Nothing else is live. The loans recordings aren't affected, because no prompt or tool changes.

## Acceptance criteria
- [ ] **The key loads.** `samples/invoicing/answer_key.toml` loads with 10 bugs (5 textbook, 5 subtle) and 3 decoys. `language = "csharp"`.
- [ ] **`difficulty` validates.** It accepts `textbook`, `subtle` or nothing, and rejects other values. The loans key still loads unchanged.
- [ ] **The shared checks pass for both samples:**
  - every anchor is on the first line of its range;
  - no entries overlap;
  - the key can't be reached through `read_file`, `list_files` or `grep`;
  - the sample has no give-away words;
  - the checker keeps a finding written from each bug's anchor.
- [ ] **The loans assertions are unchanged** after the move into shared helpers. Only test names and structure change.
- [ ] **No BOM, LF only** in the invoicing sample's text files.
- [ ] **The sample builds and its tests pass:**
  - `dotnet test` passes with the bugs in place;
  - `repo/` has no `bin/` or `obj/` afterwards;
  - the test skips only when `dotnet` is missing and `CI` isn't set.
- [ ] **The eval reports difficulty.** `eval.md` and the CLI summary show recall split by difficulty, but only for keys that use the field. The loans output is unchanged.
- [ ] **CI installs .NET** and runs the dotnet test green.
- [ ] **The baseline is committed.** Three Haiku recordings of invoicing, with their scores added to `tests/snapshots/recordings.scores.json`. Free replay matches the live numbers.
- [ ] **All checks pass.** ruff, ruff format, pyright strict and pytest, locally and in CI.

## Test plan
- `tests/test_answer_key.py`: `difficulty` valid, missing and invalid.
- `tests/test_score.py` and `tests/test_eval.py`: recall by difficulty on a small synthetic key, and no difficulty line when the key doesn't use the field.
- `tests/sample_checks.py`, with `test_sample_loans.py` and `test_sample_invoicing.py`: the integrity checks above.
- Deliberate breaks before the report, as in 006. Each should make a test fail:
  - move an anchor line;
  - add a BOM;
  - make a sample test fail;
  - put a give-away word in a comment;
  - unset `difficulty` on one bug.
- No model in any test.

## Risks and open questions
1. **Q1: The sample's name and shape.** Options:
   - (a) `samples/invoicing`, a class library with a test project;
   - (b) an ASP.NET Core minimal API.

   **Recommend (a).** A web host adds bulk and packages without adding bug surface the agent can't already see in a library. The bugs live in the domain code either way.
2. **Q2: Category coverage.** Options:
   - (a) the table as written, with no dead_code (bug 4, security 2, error handling 2, resource leak 1, test gap 1);
   - (b) swap B07 (banker's rounding) for a subtle dead-code bug, so every category is covered.

   **Recommend (a).** Banker's rounding is the most .NET-specific subtle bug here, and a classic in real billing code. Loans already covers dead code.
3. **Q3: Mark the loans bugs `textbook`?** Options:
   - (a) yes, in this spec: a key change to a built sample, which needs your approval (CLAUDE.md);
   - (b) leave loans unmarked.

   **Recommend (a).** It changes no line ranges and no scores, and 008 can then compare textbook recall across both samples.
4. **Q4: Record the baseline here or in 008?** Options:
   - (a) here: three Haiku runs, about $0.03–0.06 estimated;
   - (b) leave it to 008.

   **Recommend (a).** Without recordings, a plain `auditor eval` (every sample) reports "No recordings" for invoicing and exits 1. And 008 needs this baseline anyway.
5. **Q5: BOMs.** Real C# repos often have UTF-8 BOMs. The tools decode without stripping one, so line 1 of such a file starts with U+FEFF. Line numbers are unaffected, but a quote of line 1 won't match. Options:
   - (a) keep BOMs out of the sample here, and add "strip a leading BOM in `load_text_lines`" to the backlog for a later spec;
   - (b) fix the tools now.

   **Recommend (a).** Changing the tools changes their output, which makes the loans recordings stale (three live re-runs). It's a fix for when we scan real .NET code.
6. **Risk: CI gets slower.** Restoring and building .NET may add 30–90 seconds to each run. The NuGet cache could be added later if it's annoying.
7. **Risk: the subtle bugs may be too subtle, or too easy.** Two hits in three runs per bug would be a good result. If subtle recall comes out at 0 or 1.0, I'll say so in the report rather than retune the sample. Changing the key after the build needs your approval anyway.
8. **Risk: Haiku may know banker's rounding and the December `DateTime` trap as "textbook .NET".** That's fine. The `difficulty` label is our judgement, written down before any run. The report will show whether the split held.
