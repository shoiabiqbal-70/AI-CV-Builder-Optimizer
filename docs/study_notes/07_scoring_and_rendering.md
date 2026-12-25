# Scoring and files

Files: `scoring/`, `rendering/`

## What to know

- `score_cv()` is the only scoring function, used before and after.
- `build_document()` joins approved lines with locked fields. It prints every job, even one the Writer forgot.
- PDF and DOCX come from the same `CVDocument`.
- `fit_to_pages()` removes one bullet at a time until the CV fits two pages.

## Questions you may be asked

**Why is the score code and not a model?**
It is repeatable, free, and cannot be talked into 100.

**Can the score rise through a lie?**
Only words in the CV count, and rejected claims never reach it.
