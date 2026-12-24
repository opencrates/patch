# Patch

Read README.md first: it explains the single-source layout and what `tools/check.py` enforces (the rules live in the Open Crate format, SPEC.md: https://github.com/opencrates/format). The layout and tools
mirror Skywave's (https://github.com/opencrates/skywave); keep their names in step so the Open Crate format can be
shared later.

Rules for any change:
- Words: a grown-up makes the crate (orders, prints, packs); the kid builds what's in it; someone designs a
  crate. Don't use "make" for anything else on the pages (a test checks).
- Change facts in `kit/` (parts, features, missions, ranks), never in generated output (`site/dist`).
- Nobody has built Patch yet. Don't write guide steps or hardware facts from memory of a product's manual: if a step
  isn't confirmed on a real build, put what's unconfirmed in its `verify:` field. Mark unproven fits `test` and
  guessed prices `est`.
- When code delivers a feature, set its `path:` and move it from `planned` to `built` in `kit/features.yaml` in the
  same commit. When a guide step's "check it works" can be tested in software, add a bench test under `bench/` and
  name it in the step's `bench:` field.
- Nothing here is for sale. Never add prices charged to families, margins or subscription terms. Part retail prices
  with a quoted date are fine. The original Patch pricing artifacts stay private.
- No family's location, names or contact details anywhere. A git-ignored `.private-words` file lists words that must
  never be published; `tests/test_tools.py` scans the repo and site for them.
- Validate every change: `uv run python tools/check.py`, `uv run pytest --cov=tools`, and build the site.
- Never break a real file to see if a test notices, not even for a moment: other sessions and reviewers test the same
  folder. Make the break in a copy of the repo (Skywave's `tools/try_breaks.py` does this: `uv run python
  tools/try_breaks.py FILE BREAKS TESTS` from a Skywave checkout) and throw the copy away.
- A stuck test ends the whole pytest run after 120 seconds (`pytest-timeout`, thread method). Fix the stuck one first:
  tests that failed earlier in that run show only as an `F`.
- Commits are GPG-signed and end with `Co-Authored-By: AI`.
