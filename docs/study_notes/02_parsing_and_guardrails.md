# Reading files and guardrails

Files: `parsing/files.py`, `guardrails.py`

## What to know

- The file type comes from the first bytes, because names can lie.
- `_find_gutter()` looks for an empty vertical strip with enough words on both sides. That means two columns.
- White or tiny characters are dropped before the text is read.
- `mask_contacts()` replaces private details with tags such as `[EMAIL]` before a model sees the text.
- `as_data()` wraps user text in tags and removes look-alike tags, so the text cannot end the block early.

## Questions you may be asked

**Can your injection patterns be bypassed?**
Yes. That is why agents have no tools, and every output still goes through the evidence check and the Fact-Checker.

**Why refuse scanned CVs?**
OCR is heavy for a free server, and a misread date would become a false fact.
