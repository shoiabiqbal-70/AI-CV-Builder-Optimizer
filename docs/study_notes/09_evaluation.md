# Evaluation

Files: `evals/`

## What to know

- The simulated candidate answers from a hidden fact sheet only.
- `fabrication()` checks exact facts with code, then asks the judge about meaning.
- The baseline is one agent with all prompts. It types employers and dates itself.
- `summarize()` lists every fabricated claim and every failed run, so nothing is hidden.

## Questions you may be asked

**Why not use the Fact-Checker as the judge?**
It would be marking its own work.

**Why label claims by hand?**
To find out whether the judge can be trusted.

**What does the third configuration show?**
How many false claims the Fact-Checker stops.
