# Code score v3: smaller wins, and stays fixed (Joel 11-26, revised 11-28)

Joel: "find a different reward system that rewards simplicity and small size." This file replaces the old code score
for every blind grader, the CTO codegate and every project. It grades a change against CODING_RULES.md. Pass = 90,
OR all 4 gates pass AND no grader can name a smaller change that does the job (then it is the bare minimum; the score
still goes on the weekly tally). A grader who scores < 90 must name the smaller change or say "none found".

## Gates (any failure = BOUNCE, no score)
1. **It does the job, and nothing else broke.** The spec line works, the read-back matches, and it is walked or
   pinned. The full suite and every proof row still pass. (Rules 1, 20)
2. **No duplicates.** No double write, no double pay. (Rule 8)
3. **No new gate.** No new portal gate, hold, refusal, confirmation or "admin's" list unless Joel's spec names it.
   Acumatica or Simpro decides, and its answer is shown in plain words. (Rule 8)
4. **Nothing left behind.** Nothing the change made unused is left in the code. No generated output, probe script,
   run state or secret is committed. (Rules 15–18)

## Score (100)
| Part | Points | How |
|---|---|---|
| **Size: net product lines** (tests not counted; counted AFTER the formatter, ruff format / prettier) | 35 | Net ≤ 0 = 35 · 1–15 = 30 · 16–40 = 22 · 41–80 = 12 · 81–150 = 5 · > 150 = 0 |
| **Deletion credit** | +10 bonus (cap 100) | 10+ product lines removed in the same change (dead code, a duplicate, a second owner, an old path) |
| **Reach: files and concepts touched** | 15 | 1–2 product files = 15 · 3–4 = 9 · 5+ = 3. −5 for each NEW switch, table, column, class, module or state. A root-cause fix is scored on the reach of the cause, not of the patch it avoided |
| **One owner** | 15 | Reuses the existing function, rule or helper = 15. Adds a second place that does the same job (decides, writes, retries, calls Simpro or Acumatica, formats, checks access) = 0 (Rules 2, 3, 6) |
| **Root cause** | 10 | Fixes the cause = 10. Patches a symptom or adds a special case = 0, and the grader names the cause (Rule 7) |
| **Plain to read** | 15 | A reader gets it in one pass. No clever code, no new layers or wrappers, no code crammed to save lines. Comments say why in one or two lines; who ruled what goes in the spec or commit, never in the code (Rules 12, 13) |
| **Proof is proportionate** | 10 | Each changed behaviour has one pin + one mutant. Tests that only grow the count earn nothing |

## Rules that go with it
- **Every sha posts `+A −R product, +T tests, files F`.** No numbers = no grade. `claude/lean/score_check.py`
  prints this line, gate 4 and the measured parts (size, deletion, reach, one owner). Graders use its numbers and
  score only what it leaves to them.
- **A smaller fix wins.** A builder names the smaller option it considered and why it didn't use it. A grader who sees
  a smaller fix that does the job bounces with it.
- **No growth after a bounce.** A re-submit may not grow net lines unless the bounce asked for it.
- **Tally, posted weekly by AOcos:** each seat's net product lines in signed work, and its **reopens**. A team ranks
  well when the tally is low or negative, reopens are zero, and Joel's features work. A seat whose signed work grows
  the most explains on the desk what it could have cut.
- **Reopens: fixed must stay fixed.** When a later fix traces to a signed sha (the bug was in it, or it broke
  something else), that sha is a reopen. It is listed against its builder AND its graders on the tally. A signed sha
  with zero reopens after 30 days earns +1 on the tally for the builder and each grader.
- **Cleanup work counts.** A change whose only job is removal (duplicates, dead code, old paths), with every gate
  passing, scores on the same table. Its negative net lines rank on the tally like any other signed work. A CoS
  schedules at least one cleanup task per project per week.
- **Money paths** still get TWO blind graders, each using this score.
