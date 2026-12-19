# KeepWhich - Test strategy

Run: `python -m unittest discover -s tests -t .` (standard library only, no network).

## Pyramid
| Layer | Files | What it covers |
|---|---|---|
| Unit - names | `test_names.py` | Extension split, version/rev/r/date markers (ISO and Italian day-month-year), final/draft words, copy markers in English and Italian, accents, bare numbers not treated as versions, marker words inside other words ignored. |
| Unit - analysis | `test_analyze.py` | Exact copies (same head/different tail excluded), keep rules and reasons, `--prefer`, revision ranking, confidence high/medium/low, mtime-only basis, draft marker vs newer mtime, same name in different folders not grouped, different extensions not grouped, exact copies collapsed before revision grouping. |
| Integration (CLI) | `test_cli.py` | **Read-only guarantee**: snapshot of every entry (mode, size, mtime, inode, content or link target) identical after a scan; symlinks (including a loop) not followed; hidden/empty skipping and opt-in flags; refusal to overwrite a scanned file with a report; overlapping roots counted once; HTML escaping of hostile file names; input errors. |
| End-to-end | `test_cli.py::DemoTest` | Demo regenerates `samples/` byte for byte; demo findings match the documented ground truth; `DemoContentPolicyTest` keeps the demo artificial (`TEST_FITTIZIO_...` only, `.txt`/`.md`/`.bin` only). |

## Business-critical cases
- No code path writes to a scanned tree (verified by snapshot, not by assumption).
- An older revision is never presented as an exact copy.
- Numbered documents (`Sheet 01`, `Sheet 02`) are not grouped as revisions.

## Compatibility
Suite run on Python 3.11 and 3.13; packaging verified in a clean virtual environment.

## Known gaps
- Permission-denied files and directories are handled by code paths covered by review only (tests run as root in CI-like containers, where permissions do not block reads).
- Windows-specific behaviour (no `O_NOATIME`, path separators) is not tested.
- No large-tree performance test.
