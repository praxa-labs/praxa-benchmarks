#!/usr/bin/env python3
"""Validate source claims and generated publication artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "paper"
PDF = ROOT / "output" / "pdf" / "praxa-harness-preprint.pdf"
DOCX = ROOT / "output" / "doc" / "praxa-harness-preprint.docx"
ARXIV = ROOT / "output" / "arxiv" / "praxa-harness-arxiv-source.zip"
MANIFEST = ROOT / "output" / "publication-manifest.json"
TITLE = "From Proposal to Proof: Praxa, an Evidence-Bound Harness for Governed AI Agent Utilization"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def read_json(name: str) -> dict:
    return json.loads((PAPER / "data" / name).read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_source() -> None:
    validation = read_json("validation-summary.json")
    require(validation["evidence_class"] == "repository_local_regression_baseline", "Wrong validation evidence class")
    require(validation["tests"]["unit"] == {"passed": 1027, "total": 1027, "failed": 0}, "Unit count drift")
    require(validation["tests"]["workerd"] == {"passed": 89, "total": 89, "failed": 0}, "Workerd count drift")
    require(validation["coverage"]["expected_source_files"] == 363, "Expected source count drift")
    require(validation["coverage"]["instrumented_source_files"] == 363, "Instrumented source count drift")
    require(validation["coverage"]["missing_source_files"] == [], "Coverage inventory is incomplete")
    require("truncated to two decimal places" in validation["coverage"]["percent_reporting_method"], "Coverage reporting method missing")
    for category in ("statements", "branches", "functions", "lines"):
        row = validation["coverage"][category]
        require(row["percent"] >= row["regression_floor_percent"], f"{category} fell below floor")
    require(validation["production_graduation"]["production_graduated"] is False, "Production graduation must remain false")

    pilot = read_json("terminal-bench-pilot.json")
    baseline = pilot["arms"]["baseline"]
    reliable = pilot["arms"]["reliability_layer"]
    require((baseline["passed_trials"], reliable["passed_trials"]) == (17, 17), "Pilot result drift")
    require(sum(row["baseline"] for row in pilot["per_task_passes"]) == 17, "Baseline task sum mismatch")
    require(sum(row["reliability_layer"] for row in pilot["per_task_passes"]) == 17, "Reliability task sum mismatch")
    input_overhead = (reliable["input_tokens"] / baseline["input_tokens"] - 1) * 100
    output_overhead = (reliable["output_tokens"] / baseline["output_tokens"] - 1) * 100
    require(abs(input_overhead - pilot["token_overhead_percent"]["input"]) < 0.01, "Input overhead mismatch")
    require(abs(output_overhead - pilot["token_overhead_percent"]["output"]) < 0.01, "Output overhead mismatch")
    require(pilot["omitted_metric"]["name"] == "pass_at_k", "Metric-integrity caveat missing")
    require(any("resolved immutable provider model snapshot" in item for item in pilot["limitations"]), "Model-alias limitation missing")

    recursive = read_json("recursive-harness-conformance.json")
    require(recursive["provider_run_executed"] is False, "Provider run must remain false")
    require(recursive["production_eligible"] is False, "Synthetic conformance cannot be production eligible")
    require(recursive["promotion_status"] == "hold", "Promotion must remain on hold")
    synthetic = recursive["synthetic_conformance"]
    require(synthetic["candidate_accepted"] is True, "Synthetic gate decision drift")
    require(synthetic["matched_trial_count"] == 6 and synthetic["vetoes"] == [], "Synthetic pairing or veto drift")
    require((synthetic["baseline_p50_latency_ms"], synthetic["candidate_p50_latency_ms"]) == (1000, 900), "Synthetic p50 fixture drift")
    require((synthetic["baseline_p95_latency_ms"], synthetic["candidate_p95_latency_ms"]) == (1000, 900), "Synthetic p95 fixture drift")

    utilization = read_json("utilization-evidence.json")
    require(utilization["audit_tree_clean"] is False, "Dirty-tree caveat changed unexpectedly")
    require(utilization["publishable_as_primary_evidence"] is False, "Secondary audit cannot be primary evidence")
    require(len(utilization["evaluations"]) == 7, "Utilization evaluation inventory drift")

    tex = (PAPER / "main.tex").read_text(encoding="utf-8")
    for expected in (
        "Stefan Creadore",
        "Praxa Labs",
        "July 22, 2026",
        "https://praxa.io",
        "https://docs.praxa.io",
        "https://github.com/praxa-labs/praxa-benchmarks",
        "17 of 36",
        "37.49",
        "50.73",
    ):
        require(expected in tex, f"Missing manuscript token: {expected}")
    require("pass-at-$k$" in tex, "Omitted-metric explanation missing")
    for forbidden in ("TODO", "TBD", "FIXME", "XXX"):
        require(forbidden not in tex, f"Unresolved marker in manuscript: {forbidden}")
    require("production safety" in tex.lower(), "Production claim boundary missing")
    require("formal verification" in tex.lower(), "Formal-verification boundary missing")
    require((PAPER / "references.bib").read_text(encoding="utf-8").count("@") >= 20, "Bibliography too small")

    for figure in (
        "architecture.pdf",
        "coverage.pdf",
        "test-evidence.pdf",
        "terminal-bench-pilot.pdf",
        "terminal-bench-task-deltas.pdf",
        "evidence-ladder.pdf",
        "multi-runtime-utilization.pdf",
    ):
        require((PAPER / "figures" / figure).stat().st_size > 10_000, f"Missing or tiny figure: {figure}")


def validate_pdf() -> None:
    require(PDF.stat().st_size > 200_000, "PDF is unexpectedly small")
    info = subprocess.run(["pdfinfo", str(PDF)], check=True, capture_output=True, text=True).stdout
    page_match = re.search(r"^Pages:\s+(\d+)$", info, flags=re.MULTILINE)
    require(page_match is not None and int(page_match.group(1)) >= 14, "PDF page count is unexpectedly low")
    with tempfile.TemporaryDirectory() as temp:
        text_path = Path(temp) / "paper.txt"
        subprocess.run(["pdftotext", str(PDF), str(text_path)], check=True)
        text = text_path.read_text(encoding="utf-8", errors="replace")
    for expected in ("From Proposal to Proof", "Stefan Creadore", "17/36", "References", "Claim–evidence matrix"):
        require(expected in text, f"PDF text missing: {expected}")
    require("[?]" not in text, "PDF contains an unresolved citation")


def validate_docx() -> None:
    require(DOCX.stat().st_size > 100_000, "DOCX is unexpectedly small")
    with zipfile.ZipFile(DOCX) as archive:
        bad = archive.testzip()
        require(bad is None, f"DOCX zip member is corrupt: {bad}")
        names = archive.namelist()
        document_root = ET.fromstring(archive.read("word/document.xml"))
        word_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        ns = {"w": word_ns}

        def node_text(node) -> str:
            return " ".join(text.text or "" for text in node.iter(f"{{{word_ns}}}t")).strip()

        document_text = node_text(document_root)
        require(len([name for name in names if name.startswith("word/media/")]) >= 6, "DOCX images are missing")
        for expected in (
            "From Proposal to Proof",
            "Stefan Creadore",
            "17/36",
            "Claim–evidence matrix",
            "References",
            "National Institute of Standards and Technology",
            "Tramèr",
        ):
            require(expected in document_text, f"DOCX text missing: {expected}")
        require(re.search(r"\bp0\.\d+", document_text) is None, "DOCX contains a mangled LaTeX column specification")
        require("National Institute of Standards; Technology" not in document_text, "DOCX split a corporate bibliography author")

        tables = document_root.findall(".//w:tbl", ns)
        require(len(tables) == 9, f"DOCX table count drift: expected 9, found {len(tables)}")
        for index, table in enumerate(tables, start=1):
            rows = table.findall("./w:tr", ns)
            require(rows, f"DOCX table {index} has no rows")
            require(rows[0].find("./w:trPr/w:tblHeader", ns) is not None, f"DOCX table {index} header is not repeatable")
            if len(rows) >= 2:
                require(node_text(rows[0]) != node_text(rows[1]), f"DOCX table {index} duplicates its header row")


def validate_archive() -> None:
    require(ARXIV.stat().st_size > 100_000, "arXiv archive is unexpectedly small")
    with zipfile.ZipFile(ARXIV) as archive:
        names = archive.namelist()
        expected_names = sorted([
            "main.tex",
            "references.bib",
            *[f"figures/{path.name}" for path in sorted((PAPER / "figures").glob("*.pdf"))],
        ])
        require(names == expected_names, "arXiv archive members differ from the canonical source set")
        require(all(not name.startswith("/") and ".." not in Path(name).parts for name in names), "Unsafe archive path")
        require(archive.testzip() is None, "arXiv archive contains corrupt data")
        for name in names:
            require(archive.read(name) == (PAPER / name).read_bytes(), f"Stale arXiv archive member: {name}")
        with tempfile.TemporaryDirectory() as temp:
            extracted = Path(temp)
            archive.extractall(extracted)
            outdir = extracted / "build"
            outdir.mkdir()
            subprocess.run(
                ["tectonic", "--outdir", str(outdir), "main.tex"],
                cwd=extracted,
                check=True,
                capture_output=True,
                text=True,
            )
            require((outdir / "main.pdf").stat().st_size > 200_000, "Exact arXiv archive did not compile")


def validate_manifest() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    require(manifest["paper_title"] == TITLE, "Manifest title drift")
    tectonic_match = re.fullmatch(r"tectonic (\d+)\.(\d+)(?:\.(\d+))?", manifest["tools"]["tectonic"])
    require(tectonic_match is not None, "Malformed Tectonic version metadata")
    tectonic_version = tuple(int(part or 0) for part in tectonic_match.groups())
    require(tectonic_version >= (0, 15, 0), "Tectonic version is below the documented minimum")
    for relative, expected in manifest["sources"].items():
        path = ROOT / relative
        require(path.stat().st_size == expected["bytes"], f"Source size drift: {relative}")
        require(sha256(path) == expected["sha256"], f"Source hash drift: {relative}")
    for relative, expected in manifest["artifacts"].items():
        path = ROOT / relative
        require(path.stat().st_size == expected["bytes"], f"Artifact size drift: {relative}")
        require(sha256(path) == expected["sha256"], f"Artifact hash drift: {relative}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-only", action="store_true")
    args = parser.parse_args()
    validate_source()
    if not args.source_only:
        for path in (PDF, DOCX, ARXIV, MANIFEST):
            require(path.exists(), f"Missing generated artifact: {path.relative_to(ROOT)}")
        validate_pdf()
        validate_docx()
        validate_archive()
        validate_manifest()
    print("Publication validation passed" + (" (source only)" if args.source_only else ""))


if __name__ == "__main__":
    main()
