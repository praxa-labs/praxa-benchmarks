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
PAPER_TITLE = "From Proposal to Verified Effect: Praxa, an Evidence-Bound Harness for Governed AI Agent Execution"
REPRODUCIBILITY_TIMESTAMP = datetime(2026, 7, 27, 4, 0, 0, tzinfo=timezone.utc)
REPRODUCIBILITY_EPOCH = int(REPRODUCIBILITY_TIMESTAMP.timestamp())


def run(command: list[str], cwd: Path) -> None:
    print("+", " ".join(command))
    environment = os.environ.copy()
    environment["SOURCE_DATE_EPOCH"] = str(REPRODUCIBILITY_EPOCH)
    subprocess.run(command, cwd=cwd, check=True, env=environment)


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


def python_environment(executable: str, distributions: list[str]) -> dict:
    script = """
import importlib.metadata
import json
import platform
import sys

packages = json.loads(sys.argv[1])
print(json.dumps({
    "implementation": platform.python_implementation(),
    "version": platform.python_version(),
    "packages": {name: importlib.metadata.version(name) for name in packages},
}))
"""
    result = subprocess.run(
        [executable, "-c", script, json.dumps(distributions)],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def figure_font_identity() -> dict:
    script = """
from matplotlib import font_manager
print(font_manager.findfont("DejaVu Sans", fallback_to_default=False))
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        capture_output=True,
        text=True,
    )
    font_path = Path(result.stdout.strip()).resolve()
    return {
        "family": "DejaVu Sans",
        "file": font_path.name,
        "sha256": sha256(font_path),
    }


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
    normalize_docx_archive()


def normalize_docx_archive() -> None:
    """Rewrite OOXML container metadata so identical inputs yield identical bytes."""
    normalized = DOCX_OUTPUT.with_suffix(".normalized.docx")
    with zipfile.ZipFile(DOCX_OUTPUT, "r") as source, zipfile.ZipFile(
        normalized,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as target:
        for member in sorted(source.infolist(), key=lambda item: item.filename):
            info = zipfile.ZipInfo(
                member.filename,
                date_time=(2026, 7, 27, 4, 0, 0),
            )
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            target.writestr(info, source.read(member.filename))
    os.replace(normalized, DOCX_OUTPUT)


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
            info = zipfile.ZipInfo(archive_name, date_time=(2026, 7, 27, 4, 0, 0))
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
    source_files = [
        ROOT / "README.md",
        ROOT / "CITATION.cff",
        PAPER / "README.md",
        PAPER / "arxiv-metadata.json",
        PAPER / "PIPELINE-IMPROVEMENT-ROADMAP.md",
        PAPER / "main.tex",
        PAPER / "references.bib",
        PAPER / "requirements-publication.txt",
        PAPER / "requirements-publication.lock.txt",
    ]
    for directory in (PAPER / "data", PAPER / "protocols", PAPER / "schemas", PAPER / "scripts"):
        if directory.exists():
            source_files.extend(sorted(path for path in directory.iterdir() if path.is_file()))
    source_files.extend(sorted((PAPER / "figures").glob("*.pdf")))
    docx_python = os.environ.get("PRAXA_DOCX_PYTHON", sys.executable)
    manifest = {
        "schema_version": "1.0",
        "paper_title": PAPER_TITLE,
        "author": "Stefan G. Creadore",
        "affiliation": "Independent Researcher, Valrico, Florida, United States",
        "publication_date": "2026-07-22",
        "revision_date": "2026-07-27",
        "publication_version": "1.4.0",
        "reproducibility_epoch_utc": REPRODUCIBILITY_TIMESTAMP.isoformat(),
        "tools": {
            "tectonic": version(["tectonic", "--version"]),
            "pandoc": version(["pandoc", "--version"]),
            "figure_and_validation_python": python_environment(
                sys.executable,
                ["matplotlib", "jsonschema", "cryptography"],
            ),
            "docx_python": python_environment(docx_python, ["python-docx"]),
            "figure_font": figure_font_identity(),
            "docx_requested_fonts": ["Aptos", "Aptos Display", "Menlo"],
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
