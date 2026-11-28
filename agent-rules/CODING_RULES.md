# Coding rules: every agent, every repo

Every chief of staff gives this file to each agent it seats that writes, reviews or grades code. It is that agent's
first read, before its charter tasks. A rule marked **[J]** is Joel's own words (11-26). Where a project spec is
stricter, the spec wins. How code is tested, reviewed and released is in PROJECT-COS-STANDARDS.md §3 and §6, not here.

**The bar [J]:** "Less gates, less code, less everything, and more simplicity." Every change is the smallest one that
does the job.

## Before you write

1. **Code only what the spec asks for.** Find the spec line first. Anything else goes to the ideas queue, not the code. [J]
2. **Search before you write.** If code for the job exists, reuse it or fix it. Never add a second version. [J]
3. **One owner per job.** Each outside system (Simpro, Acumatica, Microsoft) and each rule (send and read-back,
   permission check, audit, notify) lives in exactly one place. Use that place. Never build a path beside it.
4. **Write the rule before the code.** A behaviour that can fail (writes, retries, undo, timeouts, sync) gets its rule
   in the spec first. The code names that spec line.
5. **One task, one agent, one small change.** No refactors, new files, new settings or fallback paths without Joel's
   OK, asked through AOcos. [J] Don't redo work another seat owns. If you find a problem in it, tell its owner.

## While you write

6. **Replace, don't add.** Change the original. No `_v2`, `_new`, `_old` or `legacy/` code, no fallback path, and no
   flag that keeps the old way alive.
7. **Fix the cause, not the symptom.** No special-case patches. [J] If the fix needs a special case, the design is
   wrong, so go up the decision ladder.
8. **No gates of our own.** The source system decides, and its answer is shown in plain words. The one check we add is
   no duplicates: no double writes, no double pay. [J]
9. **No speculative code.** No settings, hooks, parameters or abstractions for a need that doesn't exist yet. Two
   similar blocks are fine. Abstract on the third.
10. **Validate at the edge, then trust.** Check input where it enters (a route, a reply from Simpro or Acumatica, a
    file), and nowhere after that.
11. **Never swallow an error.** Handle one named failure properly, or let it through. No bare `except`, no
    `except: pass`, no silent `None`.
12. **Code says what is true now.** A comment explains *why*, in one or two lines. Who ruled what, and when, goes in
    the spec or the commit message, never in a code comment.
13. **Small units.** One function, one job. A file over about 500 lines needs a reason.
14. **Match the patterns already here.** If a pattern is wrong, change it everywhere in its own change, not in one place.

## Keep the repo for source

15. **Commit source and its docs only.** Generated output (CSV, XLSX, JSON dumps, reports, run state, evidence, logs)
    goes in a gitignored folder or outside the repo. A repo lists any other source type it needs in `.lean-source`.
16. **Probes and experiments go in `scratch/` (gitignored)** and are deleted when they have answered their question.
    What they learned goes into the spec, or a `FOLD:` line for Simpro and Acumatica facts.
17. **No secrets, ever.** Config that needs them gets a `*.example` file with placeholders.

## Before you report done

18. **Delete what your change made unused, in the same change:** code, imports, files, settings, and tests for
    removed behaviour.
19. **Report lines added and removed.** If it adds more than it removes, justify it or find a smaller way. [J]
20. **Done means verified on staging, with nothing else broken.** [J] Report with proof (sha, test, proof row), not
    claims.
21. **Name what looks dead.** If you think code is unused but can't prove it, say so in your report. Keeping it
    in silence is not the safe choice.
22. **When unsure, stop and ask** up the decision ladder. Don't guess at payroll or money logic. [J]

## How these rules change

23. **Change rules by principle, not by incident.** When something slips through, first ask whether an existing rule
    covers it. If one does, fix how that rule is checked, not this list. Add a rule only when the incident shows a
    missing principle. Every automated check names the rule it enforces, and no check exists without one. This list
    stays at 23 rules: adding one means merging or removing another, with Joel's yes.
