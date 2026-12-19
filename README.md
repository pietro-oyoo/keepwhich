# KeepWhich

KeepWhich looks at a folder full of `report.pdf`, `report (1).pdf`, `report v2 final.docx` and `Backup/report.pdf` and tells you, with reasons, **which file to keep**. It separates two different situations:

- **Exact copies**: byte-identical files (same SHA-256). Removing the extra copies loses nothing.
- **Probable revisions**: different files whose names say they are versions of one document (`v2`, `rev B`, a date, `final`). KeepWhich suggests the likely current one and says how sure it is.

It is **read-only**: it never moves, renames or deletes anything. It works offline with the Python standard library only.

## Quick start

```bash
python -m keepwhich demo --out keepwhich-demo
```

This builds a small artificial folder tree in `keepwhich-demo/files/` and scans it. Every folder, file name and line in it is a numbered `TEST_FITTIZIO_...` marker (plain text or `.bin` files, no documents, images or personal data): only the structure matters, with exact copies, a backup and a download folder, version and date markers, a name that disagrees with the modification date, and a similar name with unrelated content. Open `keepwhich-demo/report.html`. The same files are committed under [`samples/`](samples/) (Git does not keep modification times, so scan the tree produced by `demo`, not the committed copy, if you want the same results).

Scan your own folders:

```bash
python -m keepwhich scan ~/Documents/Projects --html keepwhich-report.html
```

Requires Python 3.11+. Optional install: `pip install .` gives a `keepwhich` command.

## How the suggestion is made

**Exact copies** are found by size, then the first 64 KB, then a full SHA-256. Among identical files the one to keep is, in this order:

1. inside a folder you named with `--prefer DIR` (repeatable);
2. without a copy marker in its name: `(1)` or `[2]` at the end, `copy`/`copia` (optionally followed by a number) at the end, `Copy of`/`Copia di` at the start;
3. not in a backup, download or temporary folder (`backup`, `bak`, `old`, `tmp`, `temp`, `trash`, `cestino`, `downloads`, `scaricati`, `copia`, ...). The root's own name and its sub-folders count; folders above the root do not, so `scan Docs Backup` and `scan .` give the same answer;
4. the oldest modification time (most likely the original);
5. the shortest path, then alphabetical order (tie-break only).

The report lists the reasons that actually separated the chosen file from the others.

**Probable revisions** are files with the same extension whose names become identical once revision markers are removed. Markers are: `v2`, `v1.2`, `ver 2`, `version 1.2.3`, `versione 3` (`v2.0` equals `v2`), `rev B`, `rev02`, `rev 2`, `_r3`/`-r3` (one or two digits after `_` or `-`, so room codes like `R101` are not versions), dates such as `2025-11-15`, `20251115`, `2025.11.15` or `15-11-2025`, the words `final`, `finale`, `def`, `definitivo/a`, `approved`, `approvato/a`, `draft`, `bozza`, `wip` at the start or end of the name, and `old`, `vecchio/a`, `obsolete`, `superseded` at the end. Bare numbers are **not** markers: `Sheet 01.pdf` and `Sheet 02.pdf`, or `Plan v1 01.pdf` and `Plan v1 02.pdf`, are treated as different documents. Accents and letter case are ignored when comparing names.

Within a group the likely current file is decided by, in this order: version, date in the name, `final`-type word, absence of draft/old/copy markers, modification time. Confidence:

| Confidence | When |
|---|---|
| High | the name decides and the newest modification time agrees |
| Medium | the name decides but another file was modified more recently, **or** only the modification time decides |
| Low | the files cannot be told apart by name or date (the order shown is arbitrary), **or**, for text files (≤ 2 MB, UTF-8), the two leading candidates share less than 30% of their lines, so they may be different documents with similar names |

Exact copies are collapsed before revisions are grouped, so a backup copy of `v1` does not appear as an extra revision.

## Options

```
keepwhich scan ROOT [ROOT ...] [--html FILE] [--json FILE] [--prefer DIR] [--hidden] [--empty]
```

- Hidden files and folders (names starting with `.`) and empty files are skipped unless `--hidden` / `--empty` is given; the report says how many were skipped.
- Symbolic links inside the scanned folders are never followed (no loops, no escaping the folder). A root given on the command line that is itself a link is scanned at its target. A file reached twice (hard link, overlapping roots) is counted once.
- File names that are not valid UTF-8 are shown with a replacement character (`�`) in the reports; the files are still read correctly.
- Exit code `0` after a scan (findings are not errors), `2` for input errors, including a root that cannot be listed.

## Read-only guarantee

Scanned files are only opened for reading (with `O_NOATIME` where the OS allows it, so access times are not touched either). KeepWhich writes nothing except the report files you ask for, and those must be **outside** the scanned folders: a report path inside a scanned folder, behind a symbolic link, or that is a hard link to a scanned file is refused (exit 2). Reports are written to a temporary file and renamed into place, so an existing file at that path is replaced, never written through, and a failed write leaves it intact. The test suite checks that a scan leaves every file's content, size, modification time, mode and inode unchanged, including the hard-link case.

## Limits (v0.1)

- Revision grouping is based on **names**. Two revisions with unrelated names (`Doc A.docx` and `Doc A for review.docx`) are not linked; two unrelated documents with matching names can be grouped (text files get a content check, others do not).
- Content similarity is only computed for plain-text formats, as the share of lines the two files have in common (order ignored). Office files, PDFs, CAD and images are compared by name, date and bytes only.
- `RevB` (no space) and `v2a` are not recognised as versions; `Annex (1)` and `Annex (2)` are read as copy markers of `Annex`, which is right for browser downloads but not for numbered annexes.
- The modification time can be changed by copying, syncing or unzipping, which is why it ranks after the name signals.
- Version markers in other languages or conventions beyond those listed are not recognised.
- On filesystems or mounts where `O_NOATIME` is not permitted, reading a file may update its access time (never its content or modification time).
- Very large trees are hashed only where sizes collide, but a full scan of a big disk still takes time; there is no progress bar.

## Development

```bash
python -m unittest discover -s tests -t .
```

The demo test regenerates the samples and compares them byte for byte with `samples/`; another test checks that the demo contains only `TEST_FITTIZIO_...` names and lines. Test fixtures use the same kind of artificial names. Design notes are in [`docs/`](docs/).

## Use with Claude Code

`.claude/skills/keepwhich/SKILL.md` tells Claude Code when and how to run KeepWhich, and that it must not delete files on its own.

## License

MIT, © 2026 Studio OYOO. See [LICENSE](LICENSE).
