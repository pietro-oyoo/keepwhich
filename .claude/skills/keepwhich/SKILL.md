---
name: keepwhich
description: Find exact duplicate files and probable revisions (v2, rev B, dated, "final", "(1)", "copia") in folders with KeepWhich, read-only, and explain which file to keep. Use when asked to clean up duplicates, find the latest version of a document, or understand a messy project folder. Never deletes or moves files.
---

# KeepWhich

KeepWhich scans folders without changing them and reports exact copies (same SHA-256) and probable revisions (same name once version markers are removed), with a suggested file to keep and the reasons.

## When to use

- The user asks which of several similar files is the current one.
- A folder has duplicates (`(1)`, `copy`, `Copia`, backup folders) and the user wants to know what is safe to remove.
- Before archiving or handing over a project folder.

## Steps

1. Confirm the folders to scan. Put the report outside them, e.g. `/tmp/keepwhich-report.html`.
2. Run:
   ```bash
   python -m keepwhich scan <folder> [<folder> ...] --html <report.html> --json <report.json>
   ```
   Add `--prefer <folder>` if the user says where the authoritative copies live.
3. Summarise for the user: exact-copy groups with the file to keep and the space held by redundant copies; then revision groups ordered by confidence, quoting the reasons, especially any "modified more recently" or "contents share only" warning.

## Rules

- KeepWhich is read-only and so are you in this task: do **not** delete, move or rename files on the basis of the report unless the user explicitly asks for that specific action after seeing the list. Even then, suggest a backup first.
- Exact copies are safe to drop only as copies; a "probable revision" is a guess from names: an older revision may still matter (contracts, submitted versions).
- Do not scan system folders or the whole home directory unless the user asks; prefer the project folder.

## Try it

```bash
python -m keepwhich demo --out /tmp/keepwhich-demo
```
