"""Ingest a folder of documents into one normalised corpus.

Design rules, in order of importance:
1. Nothing leaves the machine. No network calls here, ever.
2. Every document keeps its date, because half the eval depends on time.
3. Unknowns are marked as unknowns. A date is taken from the document or it is absent; the
   file's modification time is never used, because it is a fact about the checkout rather
   than about the note.

Usage:
    python -m trueline_gate.ingest --vault /path/to/vault --out corpus
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from dataclasses import dataclass, asdict, field
from datetime import date, datetime
from pathlib import Path

from .extract import SUFFIXES, extract

# Only directories that cannot hold notes are pruned. A folder called "attachments" or
# "Templates" can hold either, and silently dropping it makes a vault report fewer documents
# than it has, so those are read and reported like any other folder.
SKIP_DIRS = {".git", ".obsidian", ".trash", "node_modules", ".venv", "__pycache__", ".cache"}
TEXT_SUFFIXES = SUFFIXES
FM_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)
DATE_IN_NAME = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:[#|][^\]]*)?\]\]")
TAG = re.compile(r"(?:^|\s)#([A-Za-z][\w/-]{1,60})")

# Source type by top-level folder, then by filename shape.
FOLDER_SOURCE = {
    "Keep": "keep",
    "Daily": "daily",
    "Templates": "template",
    "templates": "template",
    "agent-vault": "agent",
    "conversations": "conversation",
    "work": "work",
}


@dataclass
class Doc:
    id: str
    path: str
    source: str            # keep | journal | note | daily | quote | template | agent
    date: str | None       # ISO date, or None when genuinely unknown
    date_confidence: str   # frontmatter | filename | unknown
    title: str
    text: str
    chars: int
    links: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    frontmatter_keys: list[str] = field(default_factory=list)


def parse_frontmatter(raw: str) -> tuple[dict, str]:
    """Minimal YAML frontmatter reader: flat keys only, no dependency.

    Obsidian frontmatter in this vault is flat (id, type, aliases, date, tags).
    Anything nested is left as a raw string; that is enough for retrieval.
    """
    m = FM_RE.match(raw)
    if not m:
        return {}, raw
    block, body = m.group(1), raw[m.end():]
    meta: dict = {}
    for line in block.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip().lower()] = v.strip().strip("'\"")
    return meta, body


def coerce_date(value: str | None) -> date | None:
    if not value:
        return None
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value[: len(fmt) + 2], fmt).date()
        except ValueError:
            continue
    m = DATE_IN_NAME.match(value)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def source_for(rel: Path, meta: dict) -> str:
    top = rel.parts[0] if len(rel.parts) > 1 else ""
    if top in FOLDER_SOURCE:
        return FOLDER_SOURCE[top]
    name = rel.name.lower()
    if "quote" in name or "lines worth keeping" in name.lower():
        return "quote"
    if meta.get("type") in {"journal", "quote", "daily"}:
        return str(meta["type"])
    # Root-level dated prose is the journal; root-level undated is a note.
    if DATE_IN_NAME.search(rel.name):
        return "journal"
    return "note"


def doc_id(rel: Path) -> str:
    return "d" + hashlib.sha1(str(rel).encode("utf-8")).hexdigest()[:10]


LEVEL_SOURCES = {
    "L1": {"keep", "journal", "note", "daily", "quote"},
    "L2": {"keep", "journal", "note", "daily", "quote", "conversation"},
    "L3": {"keep", "journal", "note", "daily", "quote", "conversation", "work"},
}


def ingest(vault: Path, out: Path, level: str = "L3") -> dict:
    allowed = LEVEL_SOURCES[level]
    docs: list[Doc] = []
    skipped: dict[str, list[str]] = {}
    unsupported: Counter[str] = Counter()
    for root, dirs, files in os.walk(vault):
        descend = []
        for name in sorted(dirs):
            if name in SKIP_DIRS:
                continue
            path = Path(root) / name
            if path.is_symlink():
                reason = "symlinked directory"
            elif name.startswith("."):
                reason = "hidden directory"
            else:
                descend.append(name)
                continue
            skipped.setdefault(reason, []).append(str(path.relative_to(vault).as_posix()))
        dirs[:] = descend
        for name in sorted(files):
            p = Path(root) / name
            suffix = p.suffix.lower()
            if suffix not in SUFFIXES:
                unsupported[suffix or "(no extension)"] += 1
                continue
            rel = p.relative_to(vault)
            raw, status = extract(p)
            if status != "ok":
                skipped.setdefault(status, []).append(rel.as_posix())
                continue
            meta, body = parse_frontmatter(chr(10).join(raw.splitlines()))
            body = body.strip()
            if not body:
                continue  # empty shells carry no evidence
            d = coerce_date(meta.get("date") or meta.get("created"))
            conf = "frontmatter" if d else "unknown"
            if d is None:
                m = DATE_IN_NAME.search(rel.name)
                if m:
                    try:
                        d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                        conf = "filename"
                    except ValueError:
                        pass
            # No mtime fallback. A file's modification time says when this checkout wrote it,
            # not when the note was written: a fresh clone changes it, and with it the digest,
            # so identical content would score differently on two machines. An undated note
            # stays undated, and the question generator refuses to ask about recency from it.
            title = meta.get("title") or rel.stem
            src = source_for(rel, meta)
            if src not in allowed or src == "template":
                continue
            docs.append(
                Doc(
                    id=doc_id(rel),
                    path=rel.as_posix(),
                    source=src,
                    date=d.isoformat() if d else None,
                    date_confidence=conf,
                    title=title,
                    text=body,
                    chars=len(body),
                    links=sorted({m.strip() for m in WIKILINK.findall(body)}),
                    tags=sorted({t.lower() for t in TAG.findall(body)}),
                    frontmatter_keys=sorted(meta.keys()),
                )
            )
    docs.sort(key=lambda x: (x.date or "9999", x.path))
    out.mkdir(parents=True, exist_ok=True)
    with (out / "documents.jsonl").open("w", encoding="utf-8", newline="") as fh:
        for d in docs:
            fh.write(json.dumps(asdict(d), ensure_ascii=False) + "\n")
    for status, files in sorted(skipped.items()):
        if status in ("hidden directory", "symlinked directory"):
            label = status if len(files) == 1 else status[:-1] + "ies"
            print(f"skipped {len(files)} {label} ({', '.join(files[:3])})", file=sys.stderr)
        elif status == "missing:pypdf":
            print(f"skipped {len(files)} PDFs: install the docs extra, pip install 'trueline-gate[docs]'",
                  file=sys.stderr)
        else:
            print(f"skipped {len(files)} file(s) ({status}): {', '.join(files[:3])}"
                  + (" ..." if len(files) > 3 else ""), file=sys.stderr)
    skipped_counts = {k: len(v) for k, v in skipped.items()}
    if unsupported:
        count = sum(unsupported.values())
        if count == 1:
            extension = next(iter(unsupported))
            print(f"skipped 1 file with an extension trueline does not read: {extension}",
                  file=sys.stderr)
        else:
            extensions = ", ".join(f"{suffix} ({n})" for suffix, n in sorted(unsupported.items()))
            print(f"skipped {count} files with extensions trueline does not read: {extensions}",
                  file=sys.stderr)
        skipped_counts["unsupported"] = count
    return {"documents": len(docs), "out": str(out / "documents.jsonl"),
            "skipped": skipped_counts}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", required=True, help="path to the vault root")
    ap.add_argument("--out", default="corpus", help="output directory")
    ap.add_argument("--level", default="L3", choices=["L1", "L2", "L3"],
                    help="L1 notes only, L2 plus conversations, L3 plus the work record")
    a = ap.parse_args()
    vault = Path(a.vault).expanduser().resolve()
    if not vault.is_dir():
        sys.exit(f"not a directory: {vault}")
    summary = ingest(vault, Path(a.out), a.level)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
