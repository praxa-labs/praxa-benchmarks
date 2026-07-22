#!/usr/bin/env python3
"""Build the Praxa preprint PDF, DOCX, and deterministic arXiv archive."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "paper"
BUILD = ROOT / "build"
PDF_OUTPUT = ROOT / "output" / "pdf" / "praxa-harness-preprint.pdf"
DOCX_OUTPUT = ROOT / "output" / "doc" / "praxa-harness-preprint.docx"
ARXIV_OUTPUT = ROOT / "output" / "arxiv" / "praxa-harness-arxiv-source.zip"
MANIFEST_OUTPUT = ROOT / "output" / "publication-manifest.json"


def run(command: list[str], cwd: Path) -> None:
    print("+", " ".join(command))
    subprocess.run(command, cwd=cwd, check=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def version(command: list[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    raw = result.stdout.splitlines()[0].strip()
    match = re.search(r"(?<![\d.])\d+(?:\.\d+){1,3}(?![\d.])", raw)
    return f"{Path(command[0]).name} {match.group(0)}" if match else raw


def build_pdf() -> None:
    outdir = BUILD / "latex"
    if outdir.exists():
        shutil.rmtree(outdir)
    outdir.mkdir(parents=True)
    run(
        [
            "tectonic",
            "--keep-logs",
            "--keep-intermediates",
            "--outdir",
            str(outdir),
            "main.tex",
        ],
        PAPER,
    )
    PDF_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(outdir / "main.pdf", PDF_OUTPUT)


def build_docx() -> None:
    DOCX_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if DOCX_OUTPUT.exists():
        DOCX_OUTPUT.unlink()
    run(
        [
            "pandoc",
            "main.tex",
            "--from=latex",
            "--to=docx",
            "--citeproc",
            "--bibliography=references.bib",
            "--resource-path=.",
            "--metadata",
            "link-citations=true",
            "--metadata",
            "reference-section-title=References",
            "--output",
            str(DOCX_OUTPUT),
        ],
        PAPER,
    )
    docx_python = os.environ.get("PRAXA_DOCX_PYTHON", sys.executable)
    run([docx_python, str(PAPER / "scripts" / "finish_docx.py"), str(DOCX_OUTPUT)], ROOT)


def archive_members() -> list[tuple[Path, str]]:
    members: list[tuple[Path, str]] = [
        (PAPER / "main.tex", "main.tex"),
        (PAPER / "references.bib", "references.bib"),
    ]
    for path in sorted((PAPER / "figures").glob("*.pdf")):
        members.append((path, f"figures/{path.name}"))
    return sorted(members, key=lambda pair: pair[1])


def build_arxiv_archive() -> None:
    ARXIV_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if ARXIV_OUTPUT.exists():
        ARXIV_OUTPUT.unlink()
    with zipfile.ZipFile(ARXIV_OUTPUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for source, archive_name in archive_members():
            info = zipfile.ZipInfo(archive_name, date_time=(2026, 7, 22, 12, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, source.read_bytes())


def write_manifest() -> None:
    artifacts = {}
    for path in (PDF_OUTPUT, DOCX_OUTPUT, ARXIV_OUTPUT):
        artifacts[str(path.relative_to(ROOT))] = {
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
        }
    source_files = [PAPER / "main.tex", PAPER / "references.bib"]
    source_files.extend(sorted((PAPER / "data").glob("*.json")))
    manifest = {
        "schema_version": "1.0",
        "paper_title": "From Proposal to Proof: Praxa, an Evidence-Bound Harness for Governed AI Agent Utilization",
        "author": "Stefan Creadore",
        "affiliation": "Praxa Labs",
        "publication_date": "2026-07-22",
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "tools": {
            "tectonic": version(["tectonic", "--version"]),
            "pandoc": version(["pandoc", "--version"]),
        },
        "sources": {
            str(path.relative_to(ROOT)): {"sha256": sha256(path), "bytes": path.stat().st_size}
            for path in source_files
        },
        "artifacts": artifacts,
    }
    MANIFEST_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_OUTPUT.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    run([sys.executable, str(PAPER / "scripts" / "build_figures.py")], ROOT)
    build_pdf()
    build_docx()
    build_arxiv_archive()
    write_manifest()
    print(f"Built {PDF_OUTPUT.relative_to(ROOT)}")
    print(f"Built {DOCX_OUTPUT.relative_to(ROOT)}")
    print(f"Built {ARXIV_OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
