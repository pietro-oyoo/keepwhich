"""Text, JSON and self-contained HTML reports."""

from __future__ import annotations

import html
import json
import os
from datetime import datetime, timezone

from . import __version__
from .analyze import Analysis, iso


def generated_at() -> str:
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch and epoch.isdigit():
        moment = datetime.fromtimestamp(int(epoch), tz=timezone.utc)
    else:
        moment = datetime.now(tz=timezone.utc).replace(microsecond=0)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def human(n: int) -> str:
    value = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{n} B"


def to_dict(an: Analysis, roots: list[str], skipped: dict) -> dict:
    return {
        "tool": "keepwhich",
        "version": __version__,
        "generated_at": generated_at(),
        "read_only": True,
        "roots": roots,
        "files_scanned": an.files_scanned,
        "skipped": skipped,
        "errors": an.errors,
        "exact_copies": [
            {
                "sha256": g.digest,
                "size": g.size,
                "reclaimable_bytes": g.reclaimable,
                "keep": g.keep.entry.display,
                "reasons": g.reasons,
                "files": [{"path": m.entry.display, "modified": iso(m.entry.mtime_ns), "keep": m is g.keep}
                          for m in g.members],
            }
            for g in an.exact
        ],
        "probable_revisions": [
            {
                "name_key": g.key,
                "extension": g.extension,
                "suggested_current": g.keep.entry.display,
                "confidence": g.confidence,
                "decided_by": g.basis,
                "content_similarity": None if g.similarity is None else round(g.similarity, 3),
                "reasons": g.reasons,
                "files": [{"path": m.entry.display, "modified": iso(m.entry.mtime_ns), "size": m.entry.size,
                           "signals": m.signals.tokens, "suggested": m is g.keep} for m in g.members],
            }
            for g in an.revisions
        ],
        "totals": {
            "exact_groups": len(an.exact),
            "redundant_copies": sum(len(g.members) - 1 for g in an.exact),
            "reclaimable_bytes": sum(g.reclaimable for g in an.exact),
            "revision_groups": len(an.revisions),
        },
    }


def to_json(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def to_text(data: dict) -> str:
    t = data["totals"]
    lines = [
        f"KeepWhich {data['version']} - read-only scan of {', '.join(data['roots'])}",
        f"Files scanned: {data['files_scanned']}. Exact-copy groups: {t['exact_groups']} "
        f"({t['redundant_copies']} redundant copies, {human(t['reclaimable_bytes'])}). "
        f"Probable-revision groups: {t['revision_groups']}.",
        "Nothing was moved, renamed or deleted.",
        "",
    ]
    for g in data["exact_copies"]:
        lines.append(f"EXACT  keep {g['keep']}")
        for f in g["files"]:
            if not f["keep"]:
                lines.append(f"         same bytes: {f['path']}")
        lines.append(f"         why: {'; '.join(g['reasons'])}")
    for g in data["probable_revisions"]:
        lines.append(f"REVS   likely current {g['suggested_current']}  [{g['confidence']} confidence]")
        for f in g["files"]:
            if not f["suggested"]:
                lines.append(f"         older?: {f['path']}")
        for reason in g["reasons"]:
            lines.append(f"         why: {reason}")
    for e in data["errors"]:
        lines.append(f"warning: {e}")
    return "\n".join(lines) + "\n"


KEEP_BADGE = '<span class="badge b-keep">Keep</span>'
CURRENT_BADGE = '<span class="badge b-keep">Likely current</span>'

_CSS = """
:root{--ink:#1d2327;--muted:#5b6670;--line:#d9dee3;--bg:#fafbfc;--keep:#1e6b3a;--keep-bg:#e5f4ea;
--hi:#1e6b3a;--hi-bg:#e5f4ea;--med:#7a5a00;--med-bg:#fdf3d7;--low:#9b1c1c;--low-bg:#fbe3e3}
*{box-sizing:border-box}
body{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:1100px;margin:0 auto;padding:32px 24px 64px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:36px 0 8px}
.sub{color:var(--muted);margin:0 0 20px}
.notice{background:#fff;border:1px solid var(--line);border-left:6px solid #2563a8;border-radius:8px;padding:12px 16px;margin:0 0 20px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:0 0 8px}
.stat{background:#fff;border:1px solid var(--line);border-radius:8px;padding:12px 16px}
.stat b{display:block;font-size:22px}.stat span{color:var(--muted);font-size:13px}
.group{background:#fff;border:1px solid var(--line);border-radius:8px;margin:0 0 14px;padding:14px 16px}
.group h3{margin:0 0 8px;font-size:15px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;vertical-align:top;padding:6px 10px;border-bottom:1px solid var(--line);font-size:14px}
th{font-weight:600;color:var(--muted);font-size:13px}
tr.keep td{background:var(--keep-bg)}
code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:13px;word-break:break-all}
.badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap}
.b-keep{color:var(--keep);background:var(--keep-bg)}.b-high{color:var(--hi);background:var(--hi-bg)}
.b-medium{color:var(--med);background:var(--med-bg)}.b-low{color:var(--low);background:var(--low-bg)}
.why{margin:8px 0 0;padding-left:18px;font-size:14px}.why li{margin:2px 0}
.muted{color:var(--muted)}
.scroll{overflow-x:auto}
.empty{color:var(--muted);font-style:italic}
footer{margin-top:40px;color:var(--muted);font-size:13px}
@media print{body{background:#fff}.group{break-inside:avoid}}
"""


def to_html(data: dict) -> str:
    e = html.escape
    t = data["totals"]
    exact_html = []
    for g in data["exact_copies"]:
        rows = "".join(
            f'<tr class="{"keep" if f["keep"] else ""}"><td>{KEEP_BADGE if f["keep"] else "identical copy"}</td>'
            f'<td><code>{e(f["path"])}</code></td><td>{e(f["modified"])}</td></tr>'
            for f in g["files"]
        )
        why = "".join(f"<li>{e(r)}</li>" for r in g["reasons"])
        exact_html.append(
            f'<section class="group"><h3>{len(g["files"])} identical files, {e(human(g["size"]))} each '
            f'<span class="muted">- {e(human(g["reclaimable_bytes"]))} in redundant copies</span></h3>'
            f'<div class="scroll"><table><thead><tr><th>Suggestion</th><th>Path</th><th>Modified</th></tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="muted" style="margin:8px 0 0;font-size:13px">Why keep the highlighted one:</p><ul class="why">{why}</ul>'
            f'<p class="muted" style="margin:6px 0 0;font-size:12px">SHA-256 {e(g["sha256"])}</p></section>'
        )
    rev_html = []
    for g in data["probable_revisions"]:
        rows = "".join(
            f'<tr class="{"keep" if f["suggested"] else ""}"><td>{CURRENT_BADGE if f["suggested"] else "older revision?"}</td>'
            f'<td><code>{e(f["path"])}</code></td><td>{e(", ".join(f["signals"]) or "-")}</td><td>{e(f["modified"])}</td></tr>'
            for f in g["files"]
        )
        why = "".join(f"<li>{e(r)}</li>" for r in g["reasons"])
        label = f'"{g["name_key"]}"' + (f' (*.{g["extension"]})' if g["extension"] else "")
        rev_html.append(
            f'<section class="group"><h3><span class="muted" style="font-weight:400">Names reading</span> <code>{e(label)}</code> - {len(g["files"])} versions '
            f'<span class="badge b-{e(g["confidence"])}">{e(g["confidence"].capitalize())} confidence</span></h3>'
            f'<div class="scroll"><table><thead><tr><th>Suggestion</th><th>Path</th><th>Signals in the name</th><th>Modified</th></tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="muted" style="margin:8px 0 0;font-size:13px">Why:</p><ul class="why">{why}</ul></section>'
        )
    skipped = data["skipped"]
    skipped_text = (f'Skipped: {skipped["symlinks"]} symbolic link(s), {skipped["hidden"]} hidden item(s), '
                    f'{skipped["empty"]} empty file(s).')
    errors = "".join(f"<li>{e(x)}</li>" for x in data["errors"])
    errors_html = f'<h2>Could not read</h2><ul>{errors}</ul>' if errors else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KeepWhich report</title>
<style>{_CSS}</style>
</head>
<body>
<main>
<h1>Which file to keep</h1>
<p class="sub">KeepWhich report - {e(", ".join(data["roots"]))}</p>
<div class="notice"><strong>Read-only.</strong> KeepWhich did not move, rename or delete anything. These are suggestions: check them before acting, and keep a backup.</div>
<div class="stats">
<div class="stat"><b>{data["files_scanned"]}</b><span>files scanned</span></div>
<div class="stat"><b>{t["exact_groups"]}</b><span>groups of exact copies ({t["redundant_copies"]} redundant)</span></div>
<div class="stat"><b>{e(human(t["reclaimable_bytes"]))}</b><span>held by redundant exact copies</span></div>
<div class="stat"><b>{t["revision_groups"]}</b><span>groups of probable revisions</span></div>
</div>
<p class="muted" style="font-size:13px">{e(skipped_text)} Generated {e(data["generated_at"])}.</p>
<h2>Exact copies</h2>
<p class="muted">Byte-identical files (same SHA-256). Removing the extra copies loses no content.</p>
{"".join(exact_html) or '<p class="empty">No exact copies found.</p>'}
<h2>Probable revisions</h2>
<p class="muted">Different files whose names say they are versions of the same document. Older revisions may still matter: this is a guess from names and dates, not from content.</p>
{"".join(rev_html) or '<p class="empty">No probable revisions found.</p>'}
{errors_html}
<footer>Generated by KeepWhich {e(data["version"])} - offline, read-only.</footer>
</main>
</body>
</html>
"""
