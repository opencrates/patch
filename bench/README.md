# Bench tests

Code that proves a guide step's "check it works" line, named by the step's `bench:` field. Patch has none yet:
they come with PatchOS and the first real build. `tools/check.py` only counts tests pytest really runs
(module-level `test_` functions and methods of `Test` classes, not skipped).
