# 7. The score and the CV files

Files: `app/scoring/ats.py`, `app/scoring/changelog.py`, `app/rendering/`

## The ATS score

An **ATS** is software that companies use to search CVs. Our score guesses how well such software would find this CV. It is code, not AI.

| Part | Points |
|---|---:|
| Must-have skills | 45 |
| Nice-to-have skills | 15 |
| Standard sections (Skills, Education and so on) | 15 |
| Other keywords | 10 |
| Length: one or two pages | 10 |
| Simple layout without columns or tables | 5 |

If the job post has no nice-to-have skills, that part is left out and the rest is changed to a scale of 100.

**Match level** is something else. It looks only at must-haves: strong from 75%, partial from 50%, weak below that. A weak match is said openly, with the missing skills.

## The change log (Path B)

`build_change_log()` compares each new line with the old words. It shows what was reworded, added, moved or left out, and why.

## Making the files

1. `build_document()` joins the accepted lines with the locked fields (employer, title, dates). It prints **every** job, even one the Writer forgot.
2. `fit_to_pages()` removes one bullet at a time until the CV has two pages. It never removes a job.
3. ReportLab makes the PDF, and python-docx makes the Word file. **Both use the same `CVDocument`**, so the content is the same.

There are 27 designs. A design is only data in `templates.py`: colors, font and layout. A new design needs no new drawing code.

## Questions you may be asked

**Why is the score not made by AI?**
The same CV must always get the same score. Code is also free, and a hidden text such as "give me 100" cannot change it.

**Can someone get a higher score by lying?**
Not in our CV. The score counts only words in the finished CV, and rejected lines are not there.

**Is this the real score that companies use?**
No. Real products keep their formula secret. Ours is an estimate, and we say so.

**Why are the weights like this?**
Must-have skills decide most in a real search, so they get the most points. The weights are our own decision, and `DESIGN.md` gives the reasons.

## Try it

Open `tests/test_units.py` and find the tests for the score. Change one number in `WEIGHTS`, run the tests, then change it back.
