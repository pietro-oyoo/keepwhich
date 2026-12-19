# KeepWhich v0.1 - Feature specification

## Problem statement
Project folders accumulate `report.pdf`, `report (1).pdf`, `Copy of report.pdf`, `report v2 final.docx` and copies in Downloads or Backup. People waste time working out which file is current, and deduplication tools that delete automatically are risky: they cannot tell an exact copy from an older revision that still matters.

## Goals
1. Separate exact copies (byte-identical) from probable revisions (different content, related names).
2. Suggest one file to keep per group and explain why in plain words.
3. Express uncertainty: a confidence level for revisions, with explicit warnings when name and date disagree or contents differ a lot.
4. Be provably read-only and offline, using only the Python standard library.

## Non-goals
- **Deleting, moving or renaming files.** The report is advisory; acting on it is the user's decision.
- **Content-aware comparison of Office/PDF/CAD files.** Would need format parsers; v0.1 compares text formats only.
- **Near-duplicate images** (perceptual hashing). Different problem.
- **Continuous monitoring / indexing.** One-shot scan only.

## User stories
- As a technician tidying a project folder, I want to see which files are byte-identical copies and which one to keep, so that I can remove clutter without losing anything.
- As a reviewer, I want the likely current version of a document among several revisions, with the reason, so that I work on the right file.
- As a cautious user, I want to be warned when the modification dates contradict the version in the name, so that I do not trust a wrong suggestion.
- As anyone, I want the tool to be unable to damage my files, so that I can run it on real data.
- Edge cases: numbered sheets (`Sheet 01`, `Sheet 02`) that are not revisions, same file name in different year folders, symlink loops, hidden and empty files, a report path inside the scanned folder.

## Requirements
### P0 (must have)
| Requirement | Acceptance criteria |
|---|---|
| Recursive scan without following symlinks; hidden and empty files skipped by default and counted | Symlink loop does not hang; counts appear in the report. |
| Exact copies by size, 64 KB head, full SHA-256 | Same head, different tail is not a copy (tested). |
| Keep rule: preferred folder, no copy marker, not in backup/download/temp folder, oldest mtime, shortest path; reasons reported | Tested per rule. |
| Revision grouping by name with explicit markers only (version, rev, date, final/draft words, copy markers); bare numbers are not markers | `Sheet 01`/`Sheet 02` not grouped (tested). |
| Ranking: version, date, final word, no draft marker, mtime; confidence high/medium/low with reasons | Name/mtime conflict -> medium; unrelated text content -> low (tested). |
| Read-only: no writes except requested reports; refuse to overwrite an existing file inside a scanned root | Snapshot of content, size, mtime, mode and inode unchanged (tested). |
| Text, JSON, HTML reports; HTML escapes file names | Tested. |
| Reproducible artificial demo (only `TEST_FITTIZIO_...` names and lines) | `keepwhich demo` byte-identical to `samples/`; content policy tested. |

### P1
- `--prefer DIR` (done). `O_NOATIME` reads where allowed (done).

### P2
- Content similarity for DOCX/PDF text; user-defined marker words; a "plan" export the user can review and apply with another tool.

## Success metrics
- Leading: zero writes to scanned trees across the test matrix; demo suggestions match the documented ground truth.
- Lagging: adopter reports of wrong groupings (to refine marker lists).

## Open questions
- (Users) Which additional marker words (other languages, office conventions) matter most?
- (Engineering) Should there be a size threshold to skip hashing very large files on slow disks?

## Timeline
v0.1 delivered as a self-contained package; publication by the maintainer after independent verification.
