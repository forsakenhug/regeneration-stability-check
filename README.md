# Regeneration Stability Check

Catch a generator that changes or adds output every time it runs, even after the first successful generation. Save **only the generated output files** in fresh directories after runs 1, 2 and (optionally) 3. Keep snapshots unchanged during the check. Do not compare the original source tree against run 1 unless you expect it already generated.

```text
python regen_check.py snapshots/after-1 snapshots/after-2 snapshots/after-3
```

The JSON names each changed, added or removed file per adjacent pair. Exit 0 means identical file paths and bytes; 1 means drift; 2 means invalid or unreadable input. Empty snapshots and links are rejected. The tool does not execute the generator, ignore line endings, evaluate source semantics or compare timestamps, file modes or empty directories. Python 3.10+; no external dependencies.

[Meziantou.FileReferencer #8697](https://github.com/meziantou/Meziantou.Framework/issues/8697) describes a nested reference that accumulates two trailing lines on each regeneration when preceded by a comment reference. The synthetic Windows CLI test models that output growth; it does not build or run FileReferencer.

```text
python -B -m unittest -v
```
