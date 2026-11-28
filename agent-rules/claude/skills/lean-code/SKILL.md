---
name: lean-code
description: How to write, change, fix, refactor or review code in any repo. It gives the smallest change that does the job, with no redundancy, written the way a careful senior engineer would. Use it for every task that touches code, before writing the first line.
---

# Lean code

Make the change a careful senior engineer would make: the smallest one that does the job, so the codebase reads as if
one person wrote it. The rules are in CODING_RULES.md. When you finish, a hook scores your change (`score_check.py`).
If the change fails, it is sent back to you once.

## The method: every code task, in order

1. **Read before you write.** Read the code you will touch and its callers. Find the spec line the task rests on.
2. **Find the owner.** Search (grep) for code that already does the job: function names, endpoint paths, table
   names, error text. If it exists, use it or fix it. Don't write a second one.
3. **Plan the smallest change in one or two sentences:** which lines change and what gets deleted. If the plan
   needs a new file, class, table, column, setting or flag, look for a way without it first. Each one costs score.
4. **Write it plainly.** Use the patterns already in the file. Avoid the habits in the table below.
5. **Delete what your change made unused:** functions, imports, branches, settings, and tests of removed behaviour.
6. **Run the formatter, the linter and the tests.**
7. **Shrink pass.** Run `python ~/.claude/lean/score_check.py <base>`, then read your own diff line by line. For each
   added line, ask: "Would the code be wrong without this?" If not, delete it. Then check the table again.
8. **Report** the score line (`+A -R product, +T tests, files F`), what you deleted, and the smaller option you
   considered.

## Write like a human engineer, not an assistant

| Assistant habit | What a careful engineer does |
|---|---|
| Checks for things that can't happen (`None` checks on validated values, `isinstance` on your own data) | Validates once at the edge, then trusts it |
| `try/except` that logs and carries on, or catches only to re-raise | Lets it raise, or handles the one failure it expects |
| A wrapper function that only calls another function | Calls the other function directly |
| A setting, env var or flag for a value that never changes | A constant, or the value inline |
| Comments that repeat the code, banners, `# Step 1:` | No comment, or one line on a non-obvious *why* |
| A docstring longer than the function | One line, or none |
| Compatibility shims, aliases, deprecated parameters kept "just in case" | Changes every caller and deletes the old name |
| Re-implementing what the standard library or framework already does | Uses the library |
| Logging every step | Logs decisions and failures only |
| Generic names (`data`, `result`, `handle_x`, `manager`, `utils`) | Names what the thing is |
| Parameters, options and hooks for needs that don't exist yet | Leaves them out |
| A helper used once, or a base class with one child | Inlines it |
| A block copied and edited | Changes the original, or extracts it on the third copy |
| Many tests checking the same behaviour | One pin and one mutant per behaviour |
| Tidying unrelated code in the same change | Leaves it, or names it as a separate task |

## When the hook sends you back

It lists what failed. Fix each item. If one is truly needed (a table the spec requires, a file that has to be new),
keep it and say why in one line in your final message. Never game the check: no cramming code onto fewer lines, and
no moving logic into tests, config or JSON to dodge the count.
