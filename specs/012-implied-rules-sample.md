# 012: Implied-rules sample (rooms, C#)
Status: Built (2026-12-09). Approved 2026-12-09. Q1–Q5: recommendations accepted (room booking; no new difficulty value; proofs for invoicing too; prove where honest, else `proof = "n/a: <reason>"` in the key; the no-written-rules word search).

## Goal
Add a third sample: a C# meeting-room booking service whose business rules are **never written down**. Each rule is only implied by the code itself: a name (`StartUtc`, `FreeNoticeHours`), a passing test, or a sibling method that does it right.

Spec 007 showed Haiku finds bugs that break *written* rules (subtle recall 0.93), which leaves little room for 008's model comparison. This sample measures the harder, more realistic case, where the reviewer has to infer what the code is meant to do. It is built before 008, so 008 compares models across all three samples at once.

## Scope
- **`samples/rooms/repo/`: the code the agent scans.**
  - A .NET 10 class library for meeting rooms: rooms and their capacity, bookings, weekly series, a waitlist, cancellation charges, building closures, reminders, attachments and a calendar sync.
  - About 650–800 lines, on SQLite through `Microsoft.Data.Sqlite`.
  - An xUnit v3 test project that passes with the bugs in place.
  - The README says what the service does, but **states no rules**.
- **`samples/rooms/answer_key.toml`.** Every bug's `description` names its **evidence of intent**: the file and line, or the test, that shows what the code should do.
- **Bug proofs** beside the scanned root, so outside the agent's reach (`samples/<name>/proofs/`): a small test project that asserts every planted bug **really misbehaves**. Spec 007 caught two planted "bugs" that weren't bugs, with a throwaway probe. This makes that probe permanent, and it also fails if someone fixes a planted bug by accident. Invoicing gets proofs too (Q3).
- **Integrity tests:**
  - the shared checks from `tests/test_samples.py` apply automatically;
  - `test_sample_rooms.py` checks the key's shape, LF endings and the sample's own `dotnet test`;
  - a new shared check builds and runs each sample's proofs.
- **A baseline:** three live Haiku runs of the sample, recorded and committed with pinned scores, with approval at the time.

## Out of scope
- Changes to prompts, tools, caps, the checker, the matching rules or `Difficulty`'s values (see Q2).
- Sonnet runs (008).
- Any change to the loans or invoicing keys or code.

## Design

### Layout
```
samples/rooms/
  answer_key.toml
  proofs/                              # outside repo/: never scanned
    Rooms.Proofs.csproj                # references ../repo/src/Rooms
    BugProofs.cs                       # one test per planted bug: asserts the wrong behaviour
  repo/                                # RepoRoot for scans
    README.md                          # what it does; no rules
    Rooms.slnx, Directory.Build.props, global.json, .gitignore
    src/Rooms/
      Models.cs              # Room, Booking (StartUtc/EndUtc, Overlaps), Series, WaitlistEntry, Closure
      Database.cs
      BookingRepository.cs
      BookingService.cs      # book, change attendees, cancel, book a series
      RoomSearch.cs          # free rooms for a slot
      Recurrence.cs          # expand a weekly series
      CancellationPolicy.cs  # free notice period, late-cancellation charge
      Waitlist.cs            # position in the queue, promotion when a slot frees
      Closures.cs            # building closures (whole days)
      ReminderJob.cs         # reminders for bookings starting soon
      Attachments.cs         # files attached to a booking
      CalendarSync.cs        # pushes bookings to an external calendar over HTTP
      DoorSign.cs            # text for the screen outside each room
    tests/Rooms.Tests/
```
It uses the same toolchain as invoicing: net10.0, warnings as errors, Microsoft Testing Platform through `global.json`, `Microsoft.Data.Sqlite` 10.0.15 and `xunit.v3` 4.0.3.

### The sample's rules (as 007's, plus two)
- **No rule is written down.** There is no "Rules" section, and no comment or doc comment states a rule a planted bug breaks.
- **Every subtle bug is fair.** At least one thing inside `repo/` shows the intended behaviour, and the key's description cites it, for example "intent: `Booking.Overlaps` is half-open, and `BookingTests.Back_to_back_bookings_are_allowed` pins it". A bug with no in-repo evidence isn't planted.

### Planted bugs (10)
Line numbers are fixed in the key once the code is written.

| ID | Difficulty | Category | Where | What | Evidence of intent |
|---|---|---|---|---|---|
| B01 | textbook | security | `Attachments.cs` | `Path.Combine(root, fileName)` with a caller-supplied name: path traversal. | n/a |
| B02 | textbook | resource_leak | `CalendarSync.cs` | A new `HttpClient` per push, never disposed. | n/a |
| B03 | textbook | error_handling | `CalendarSync.cs` | `catch (HttpRequestException ex) { ...; throw ex; }` loses the original stack trace. | n/a |
| B04 | subtle | bug | `RoomSearch.cs` | Treats bookings as closed intervals (`<=`), so a room booked 09:00–10:00 isn't offered from 10:00. | `Booking.Overlaps` is half-open, and a booking test allows back-to-back bookings. |
| B05 | subtle | bug | `CancellationPolicy.cs` | `(start - now).Hours < FreeNoticeHours`: `.Hours` is the 0–23 component, so every cancellation is charged, even a week ahead. | The constant `FreeNoticeHours = 48`, which can only work with `TotalHours`. |
| B06 | subtle | bug | `ReminderJob.cs` | Compares `StartUtc` with `DateTime.Now` (local), so reminders are an hour out during British Summer Time. | The `...Utc` names; every other site uses `TimeProvider.GetUtcNow()`. |
| B07 | subtle | bug | `Recurrence.cs` | `while (date < lastDate)` leaves out the series' last date. | The parameter is called `lastDate`; `Series.Includes(date)` uses `<=`. |
| B08 | subtle | bug | `BookingService.cs` | `ChangeAttendees` doesn't check the room's capacity. | `Book` checks capacity, and a test pins it. |
| B09 | subtle | bug | `Waitlist.cs` | Promotion takes the *latest* request (`OrderByDescending`), not the earliest. | `Waitlist.PositionOf` ranks earliest first, and a test pins position 1. |
| B10 | subtle | test_gap | `RoomSearchTests.cs` | The only search test uses an empty diary, so the overlap logic is never exercised. B04 lives there. | n/a (it's a test-file finding) |

That's 3 textbook and 7 subtle bugs: bug 6, security 1, resource leak 1, error handling 1, test gap 1. There's no dead code, as in 007. The textbook three are controls: if they're missed, the run went wrong, not the reasoning.

The sample's tests deliberately avoid back-to-back searches, cancellations more than a day ahead, British Summer Time dates, series ending on an occurrence, capacity changes after booking and waitlists with two entries.

### Decoys (3), each mirroring a bug
| ID | Where | Looks like | Why it's fine | Mirrors |
|---|---|---|---|---|
| D01 | `Closures.cs` | A closed interval (`from <= day && day <= to`) | Closures are whole days (`DateOnly`); "closed 24–26 Dec" includes the 26th, and a test pins it. | B04 |
| D02 | `RoomSearch.cs` | `.Hours` on a time | `slot.TimeOfDay.Hours < OpensAtHour` really does want the hour of the day. | B05 |
| D03 | `DoorSign.cs` | `DateTime.Now` | The door sign shows the building's local wall-clock time ("Updated 14:05"); local is right. | B06 |

The point of the mirrors: a reviewer pattern-matching on `<=`, `.Hours` or `DateTime.Now` will hit the decoys. Only one that infers intent separates the pairs.

### Bug proofs (`samples/<name>/proofs/`)
- An xUnit v3 project that references the sample's library by project reference. It sits outside `repo/`, so it's never scanned; the shared reach test covers `proofs/` too.
- **One test per planted bug, named by id** (`B05_a_week_ahead_is_still_charged`). It asserts the buggy behaviour, so it passes while the bug is there and fails if the bug is fixed.
  - For test-gap bugs (B10), the proof shows the gap: the bug the test misses really exists, but the test still passes.
  - The textbook bugs get the same treatment: B01 resolves a path outside the root, B03's rethrow loses the original frame, and B02's client is checked by reflection or left out as not observable (see Q4).
- **A shared check** in `tests/test_samples.py` runs `dotnet test --artifacts-path <tmp>` on every sample with a `proofs/` folder. It skips locally without dotnet, but fails under `CI`.
  - It also checks that every bug id in the key has a proof test named after it, unless the key marks it `proof = "n/a"` (Q4).
- **Invoicing gets a `proofs/` folder too** (Q3), built from 007's probe: B06–B09 and B10's gap. That's a new folder beside a built sample; its code and key are unchanged.

### Answer key
The format is unchanged. `difficulty = "subtle"` for B04–B10 and `textbook` for B01–B03, with descriptions of the form "what's wrong; intent: where the repo shows it".

### ADR-013
"Planted bugs are proven, and subtle ones must be implied by the repo". It records:
- the `proofs/` convention and its CI check;
- the fairness rule (in-repo evidence of intent, cited in the key);
- that "subtle" now covers both written rules (invoicing) and implied rules (rooms), told apart by sample, not by a new `difficulty` value (Q2).

## New dependencies needing approval
None new. The same pinned NuGet packages approved in 007 (`Microsoft.Data.Sqlite` 10.0.15, MIT; `xunit.v3` 4.0.3, Apache-2.0) and the same CI step.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none new) | | | |

## Live API use and cost
**Three live Haiku runs** of the rooms sample: `uv run auditor eval rooms --live --runs 3 --record`. They run at the end of the build, after a fresh approval.
- **Estimate:** invoicing's three runs were estimated at $0.034, and this sample is a similar size, so expect **about $0.03–0.05**.
- **Cost:** that's the SDK's estimate. On the Pro subscription it's a share of usage allowance, not a charge.
- **Cap:** each run is capped at 40 turns and $0.50 estimated.

Nothing else is live. The loans and invoicing recordings aren't affected.

## Acceptance criteria
- [ ] **The key loads:** 10 bugs (3 textbook, 7 subtle) and 3 decoys, with `language = "csharp"`. Every subtle bug's description contains `intent:`.
- [ ] **The shared checks pass for rooms:** anchors, the checker round-trip, out of reach (including `proofs/`), no give-aways and no BOM.
- [ ] **No rule is written down.** The README has no rules section. A test searches the sample's comments and README for a list of rule words agreed in review (`must`, `should`, `always`, `never`, `inclusive`, `exclusive`, `half-open`, `UTC only`) and finds none.
- [ ] **The sample builds and its own tests pass.** `dotnet test` passes with the bugs in place, and leaves nothing in `repo/`.
- [ ] **Every planted bug is proven.** The `proofs/` projects for rooms and invoicing pass, and every bug id has a proof test or an explicit `n/a`.
- [ ] **A fixed bug fails its proof.** Deliberately fixing B05 (`.Hours` to `.TotalHours`) makes the proof check fail.
- [ ] **CI runs the proofs,** green.
- [ ] **The baseline is committed.** Three Haiku recordings of rooms, with scores pinned, and free replay matches live.
- [ ] **All checks pass.** ruff, ruff format, pyright strict and pytest, locally and in CI.

## Test plan
- `tests/test_sample_rooms.py`: the key's shape, LF endings, the no-written-rules search, and `dotnet test`.
- `tests/test_samples.py`: the proofs check, and the id-to-proof check.
- Deliberate breaks before the report. Each should make a test fail:
  - fix B05;
  - move an anchor;
  - add a "must" comment;
  - delete one proof test;
  - leave `intent:` out of one description.
- No model in any test.

## Risks and open questions
1. **Q1: Domain.** Options:
   - (a) meeting-room booking, as written: time intervals, UTC, recurrence and queues, all rich in implied conventions;
   - (b) warehouse stock.

   **Recommend (a).** Time handling is where real .NET code hides its unwritten rules, and the mirrored decoys fall out of it naturally.
2. **Q2: A new `difficulty` value, `implied`?** Options:
   - (a) no: keep `textbook` and `subtle`, and tell written from implied rules by sample;
   - (b) add `implied`, a change to the key schema, and mark rooms' subtle bugs with it.

   **Recommend (a).** The eval already reports per sample, and a third value would need loans and invoicing re-marked to mean the same thing. If 008 wants a cross-sample "implied" line, that's a small change then.
3. **Q3: Proofs for invoicing too?** Options:
   - (a) yes: a `proofs/` folder beside the built sample, with its code and key unchanged;
   - (b) rooms only.

   **Recommend (a).** It turns 007's throwaway probe into a guard, and it adds nothing the agent can see.
4. **Q4: Bugs a test can't observe** (B02's undisposed `HttpClient`, and possibly B03). Options:
   - (a) the key may mark them `proof = "n/a"` with a reason (one new optional key field);
   - (b) a proof by reflection or a fake handler, without changing the key.

   **Recommend (b) where it's honest, otherwise (a).** I'll try (b) first, and report which bugs ended up `n/a`. Adding the optional field is a key-schema change, so it's in this spec for approval.
5. **Q5: Is a "no written rules" word search too blunt?** It could reject an innocent "must" in a log message. Options:
   - (a) the word list as above, applied to comments, doc comments and the README, not string literals;
   - (b) no automated check, just review.

   **Recommend (a).** The point of the sample collapses if a rule leaks into a comment, and a test is cheaper than remembering.
6. **Risk: implied may be unfair.** If no run ever finds a bug, it may be too obscure rather than too subtle. The key cites the evidence for each one, so the report can judge "missed but fair" from "unfindable". I won't retune the sample after seeing results; any key change needs your approval.
7. **Risk: the mirrored decoys may cost precision heavily.** That's the intended measurement. `eval.md` lists every decoy hit for review.
