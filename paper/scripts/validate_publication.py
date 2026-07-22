#!/usr/bin/env python3
"""Validate source claims and generated publication artifacts."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from math import comb
from pathlib import Path
from xml.etree import ElementTree as ET

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "paper"
PDF = ROOT / "output" / "pdf" / "praxa-harness-preprint.pdf"
DOCX = ROOT / "output" / "doc" / "praxa-harness-preprint.docx"
ARXIV = ROOT / "output" / "arxiv" / "praxa-harness-arxiv-source.zip"
MANIFEST = ROOT / "output" / "publication-manifest.json"
TITLE = "From Proposal to Verified Effect: Praxa, an Evidence-Bound Harness for Governed AI Agent Execution"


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


def validate_attestation_vectors() -> None:
    vectors = json.loads((PAPER / "schemas" / "attestation-test-vectors.json").read_text(encoding="utf-8"))
    public_key_bytes = bytes.fromhex(vectors["test_public_key_hex"])
    require(
        vectors["test_signer_key_id"] == f"ed25519-sha256:{hashlib.sha256(public_key_bytes).hexdigest()}",
        "Attestation signer-key identity mismatch",
    )
    public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
    for vector in vectors["vectors"]:
        canonical = json.dumps(
            vector["projected_object"],
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        require(canonical == vector["canonical_json_utf8"], f"Canonical JSON drift: {vector['id']}")
        signing_bytes = vector["domain_prefix"].encode("utf-8") + canonical.encode("utf-8")
        require(signing_bytes.hex() == vector["signing_bytes_hex"], f"Signing-byte drift: {vector['id']}")
        require(hashlib.sha256(signing_bytes).hexdigest() == vector["payload_sha256"], f"Payload hash drift: {vector['id']}")
        signature = base64.b64decode(vector["signature_base64"], validate=True)
        require(
            hashlib.sha256(signature).hexdigest() == vector["timestamp_target_sha256"],
            f"Timestamp target drift: {vector['id']}",
        )
        public_key.verify(signature, signing_bytes)


def schema_errors(validator: Draft202012Validator, instance: dict) -> list:
    return sorted(validator.iter_errors(instance), key=lambda error: tuple(str(part) for part in error.absolute_path))


def validate_protocol_contracts() -> None:
    preregistration_schema = json.loads(
        (PAPER / "schemas" / "preregistration-manifest.schema.json").read_text(encoding="utf-8")
    )
    trial_schema = json.loads((PAPER / "schemas" / "trial-record.schema.json").read_text(encoding="utf-8"))
    database_lock_schema = json.loads(
        (PAPER / "schemas" / "database-lock-manifest.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(preregistration_schema)
    Draft202012Validator.check_schema(trial_schema)
    Draft202012Validator.check_schema(database_lock_schema)
    require(
        preregistration_schema["$id"] == "urn:praxa:schemas:preregistration-manifest:2.0.0",
        "Preregistration schema identity drift",
    )
    require(trial_schema["$id"] == "urn:praxa:schemas:trial-record:2.0.0", "Trial schema identity drift")
    require(
        database_lock_schema["$id"] == "urn:praxa:schemas:database-lock-manifest:2.0.0",
        "Database-lock schema identity drift",
    )

    preregistration_validator = Draft202012Validator(preregistration_schema, format_checker=FormatChecker())
    hold = json.loads((PAPER / "protocols" / "v2-preregistration.hold.json").read_text(encoding="utf-8"))
    errors = schema_errors(preregistration_validator, hold)
    require(not errors, f"HOLD manifest violates schema: {errors[0].message if errors else ''}")
    require(hold["activation"]["status"] == "hold", "Prospective manifest must remain HOLD")
    require(
        hold["provider_run"]
        == {
            "authorized": False,
            "executed": False,
            "trial_attempts": 0,
            "first_call_utc": None,
            "last_call_utc": None,
            "artifact_root_sha256": None,
        },
        "HOLD manifest records provider activity",
    )
    require(
        {protocol["id"] for protocol in hold["protocols"]}
        == {"PRAxa-GAE-2.0", "PRAxa-TB21-2.0", "PRAxa-SAP-2.0"},
        "Protocol inventory drift",
    )
    for protocol in hold["protocols"]:
        protocol_path = ROOT / protocol["path"]
        require(protocol_path.is_file(), f"Protocol path is missing: {protocol['path']}")
        require(sha256(protocol_path) == protocol["sha256"], f"Stale protocol digest: {protocol['id']}")
    require(
        hold["analysis"]["plan_sha256"]
        == next(item["sha256"] for item in hold["protocols"] if item["id"] == "PRAxa-SAP-2.0"),
        "Analysis-plan digest diverges from protocol inventory",
    )
    entries = hold["binding_registry"]["entries"]
    expected_binding_names = {
        "source_revision", "source_tree", "arm_registry", "model_role_registry",
        "development_overlap_audit",
        "policy_bundle", "prompt_bundle", "tool_catalog", "dependency_lock",
        "harbor_runtime", "terminal_bench_dataset", "task_images", "scorer_bundle",
        "database_lock_schema", "provider_capacity_isolation",
        "noninferiority_margin_rationale", "pricing_schedule", "fixture_manifest",
        "randomization_schedule", "analysis_environment", "spend_ceiling",
    }
    require(
        len(entries) == 21 and {entry["name"] for entry in entries} == expected_binding_names,
        "Binding registry is incomplete",
    )
    require(
        all(entry["state"] == "unbound" and entry["value"] is None and entry["sha256"] is None for entry in entries),
        "HOLD binding registry must remain explicitly unbound",
    )
    require(hold["governance_design"]["primary_runtime_trials"] == 10080, "Governance trial count drift")
    require(hold["governance_design"]["ablation_runtime_trials"] == 15120, "Governance ablation count drift")
    require(hold["governance_design"]["provider_trials"] == 3360, "Governance provider count drift")
    require(hold["reliability_design"]["development_trials"] == 192, "Development trial count drift")
    require(hold["reliability_design"]["confirmatory_trials"] == 890, "Confirmatory trial count drift")
    require(hold["authorized_stage"] is None and hold["authorized_arms"] == [], "HOLD manifest authorizes a stage")
    require(
        hold["artifact_policy"]["database_lock_schema"] == "paper/schemas/database-lock-manifest.schema.json",
        "Database-lock schema is not bound into artifact policy",
    )

    executed_preregistration = copy.deepcopy(hold)
    executed_preregistration["provider_run"]["executed"] = True
    executed_preregistration["provider_run"]["trial_attempts"] = 1
    require(
        schema_errors(preregistration_validator, executed_preregistration),
        "Preregistration schema incorrectly accepts post-run state",
    )

    duplicate_protocol = copy.deepcopy(hold)
    duplicate_protocol["protocols"][2] = copy.deepcopy(duplicate_protocol["protocols"][0])
    require(schema_errors(preregistration_validator, duplicate_protocol), "Duplicate protocol IDs must fail validation")

    fail_open_active = copy.deepcopy(hold)
    fail_open_active["activation"]["status"] = "active"
    fail_open_active["activation"]["activated_utc"] = "2026-07-22T12:00:00Z"
    fail_open_active["activation"]["supersedes_manifest_sha256"] = "a" * 64
    fail_open_active["provider_run"]["authorized"] = True
    fail_open_active["binding_registry"]["state"] = "complete"
    for entry in fail_open_active["binding_registry"]["entries"]:
        entry.update({"state": "bound", "value": "test-only", "sha256": None, "unbound_reason": None})
    require(
        schema_errors(preregistration_validator, fail_open_active),
        "ACTIVE manifest with null binding hashes must fail validation",
    )

    fixture_run = subprocess.run(
        [sys.executable, str(PAPER / "schemas" / "validate_schema_fixtures.py")],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    fixture_result = json.loads(fixture_run.stdout)
    require(fixture_result["matched"] is True, "Schema fixture suite contains a mismatch")
    require(len(fixture_result["cases"]) >= 28, "Schema fixture suite is missing fail-closed cases")


def validate_source() -> None:
    validation = read_json("validation-summary.json")
    require(validation["evidence_class"] == "repository_local_regression_baseline", "Wrong validation evidence class")
    require(validation["execution_custody"] == "author_run_project_environment", "Validation custody must remain explicit")
    require(validation["independently_reproduced"] is False, "Independent reproduction must not be claimed")
    require(validation["public_raw_test_reports"] is False, "Raw test reports must not be claimed public")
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
    require(len(validation["public_evidence_limitations"]) >= 3, "Public conformance limitations are incomplete")

    invariant_map = read_json("invariant-test-map.json")
    require(invariant_map["harness_revision"] == validation["source_revision"], "Invariant-map revision drift")
    require(invariant_map["aggregate_run"]["unit_tests"] == {"passed": 1027, "total": 1027}, "Invariant-map unit count drift")
    require(invariant_map["aggregate_run"]["workerd_tests"] == {"passed": 89, "total": 89}, "Invariant-map Workerd count drift")
    require(invariant_map["aggregate_run"]["raw_test_reports_public"] is False, "Invariant map overclaims public transcripts")
    require(invariant_map["aggregate_run"]["independently_reproduced"] is False, "Invariant map overclaims reproduction")
    invariant_ids = {item["id"] for item in invariant_map["invariants"]}
    require(
        invariant_ids
        == {
            "AUTHORITY_BINDING_IS_EXACT",
            "DISPATCH_FOLLOWS_ADMISSION",
            "ACKNOWLEDGEMENT_IS_NOT_VERIFICATION",
            "UNCERTAINTY_PRECEDES_REPLAY",
            "PROMOTION_IS_SEPARATE_AUTHORITY",
        },
        "Invariant-map inventory drift",
    )
    sha_re = re.compile(r"^[0-9a-f]{64}$")
    for invariant in invariant_map["invariants"]:
        require(invariant["source"] and invariant["tests"], f"Invariant lacks evidence mapping: {invariant['id']}")
        require(invariant["not_proven"], f"Invariant lacks claim limit: {invariant['id']}")
        for item in [*invariant["source"], *invariant["tests"]]:
            require(sha_re.fullmatch(item["sha256"]) is not None, f"Malformed evidence digest: {item['path']}")

    pilot = read_json("terminal-bench-pilot.json")
    baseline = pilot["arms"]["baseline"]
    reliable = pilot["arms"]["reliability_layer"]
    require(pilot["schema_version"] == "1.1", "Pilot schema version drift")
    require(pilot["design"]["baseline_no_rebuild"] is False, "Baseline rebuild-mode record drift")
    require(pilot["design"]["reliability_layer_no_rebuild"] is True, "Reliability rebuild-mode record drift")
    require(pilot["design"]["build_cache_parity"] is False, "Build/cache asymmetry must remain explicit")
    require((baseline["passed_trials"], reliable["passed_trials"]) == (17, 17), "Pilot result drift")
    require(sum(row["baseline"] for row in pilot["per_task_passes"]) == 17, "Baseline task sum mismatch")
    require(sum(row["reliability_layer"] for row in pilot["per_task_passes"]) == 17, "Reliability task sum mismatch")
    for arm_name, arm in (("baseline", baseline), ("reliability_layer", reliable)):
        classified = arm["passed_trials"] + arm["scored_unresolved_trials"] + arm["scorer_null_parse_error_trials"]
        require(classified == arm["total_trials"] == 36, f"{arm_name} outcome taxonomy mismatch")
        require(arm["scorer_null_parse_error_trials"] == 3, f"{arm_name} parser-null count drift")
        counts = [row[arm_name] for row in pilot["per_task_passes"]]
        for k in (1, 2, 3):
            estimate = 100 * sum(1 - (comb(3 - count, k) if 3 - count >= k else 0) / comb(3, k) for count in counts) / len(counts)
            require(abs(estimate - arm["pass_at_k_percent"][str(k)]) < 0.01, f"{arm_name} pass@{k} mismatch")
            require(abs(estimate - pilot["pass_at_k"][f"{arm_name}_percent"][str(k)]) < 0.01, f"Top-level {arm_name} pass@{k} mismatch")
    require((baseline["rollbacks"], reliable["rollbacks"]) == (0, 13), "Corrected rollback count drift")
    require((baseline["verification_rounds"], reliable["verification_rounds"]) == (0, 42), "Corrected verification count drift")
    sensitivity = pilot["sensitivity_excluding_scorer_null"]
    require(sensitivity["remaining_trials_per_arm"] == 33, "Pilot sensitivity denominator drift")
    require((sensitivity["baseline"]["resolved_trials"], sensitivity["reliability_layer"]["resolved_trials"]) == (17, 17), "Pilot sensitivity result drift")
    input_overhead = (reliable["input_tokens"] / baseline["input_tokens"] - 1) * 100
    output_overhead = (reliable["output_tokens"] / baseline["output_tokens"] - 1) * 100
    require(abs(input_overhead - pilot["token_overhead_percent"]["input"]) < 0.01, "Input overhead mismatch")
    require(abs(output_overhead - pilot["token_overhead_percent"]["output"]) < 0.01, "Output overhead mismatch")
    require(pilot["omitted_metric"]["name"] == "pass_at_k", "Metric-integrity caveat missing")
    require(pilot["omitted_metric"]["status"] == "reinstated_after_reconciliation", "Pass@k must remain explicitly reconciled")
    require(any("resolved immutable provider model snapshot" in item for item in pilot["limitations"]), "Model-alias limitation missing")

    audit = read_json("pilot-integrity-audit.json")
    require(audit["classification_counts"]["baseline"] == {"resolved": 17, "scored_unresolved": 16, "scorer_null_parse_error": 3, "unexpected_state": 0}, "Baseline audit classification drift")
    require(audit["classification_counts"]["reliability_layer"] == {"resolved": 17, "scored_unresolved": 16, "scorer_null_parse_error": 3, "unexpected_state": 0}, "Reliability audit classification drift")
    require(audit["trace_aggregate_recomputation"]["reliability_layer"]["rollbacks"] == 13, "Audit rollback correction drift")
    require(audit["trace_aggregate_recomputation"]["reliability_layer"]["verification_rounds"] == 42, "Audit verification correction drift")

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

    validate_attestation_vectors()
    validate_protocol_contracts()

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
    require("pass@$k$" in tex, "Reconciled pass@k explanation missing")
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
    # Poppler preserves the Latin Modern presentation-form ligatures emitted by
    # XeTeX.  Normalize them before checking semantic text so validation does not
    # depend on whether the extractor returns ``fi`` or U+FB01.
    text = text.translate(
        str.maketrans(
            {
                "ﬀ": "ff",
                "ﬁ": "fi",
                "ﬂ": "fl",
                "ﬃ": "ffi",
                "ﬄ": "ffl",
            }
        )
    )
    for expected in ("From Proposal to Verified Effect", "Stefan Creadore", "17/36", "References", "Claim–evidence matrix"):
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
            "From Proposal to Verified Effect",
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
        require(len(tables) == 11, f"DOCX table count drift: expected 11, found {len(tables)}")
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
    pandoc_match = re.fullmatch(r"pandoc (\d+)\.(\d+)(?:\.(\d+))?", manifest["tools"]["pandoc"])
    require(pandoc_match is not None, "Malformed Pandoc version metadata")
    pandoc_version = tuple(int(part or 0) for part in pandoc_match.groups())
    require(pandoc_version >= (3, 0, 0), "Pandoc version is below the documented minimum")
    figure_environment = manifest["tools"]["figure_and_validation_python"]
    require(figure_environment["implementation"] == "CPython", "Unexpected Python implementation")
    require(tuple(map(int, figure_environment["version"].split("."))) >= (3, 12, 0), "Python version is below the release floor")
    require(
        figure_environment["packages"]
        == {"matplotlib": "3.9.4", "jsonschema": "4.25.1", "cryptography": "49.0.0"},
        "Figure/validation dependency drift",
    )
    require(manifest["tools"]["docx_python"]["packages"] == {"python-docx": "1.2.0"}, "DOCX dependency drift")
    font = manifest["tools"]["figure_font"]
    require(font["family"] == "DejaVu Sans" and re.fullmatch(r"[0-9a-f]{64}", font["sha256"]), "Figure font identity missing")
    required_sources = {
        "paper/requirements-publication.lock.txt",
        "paper/PIPELINE-IMPROVEMENT-ROADMAP.md",
        "paper/scripts/build_figures.py",
        "paper/scripts/build_publication.py",
        "paper/scripts/finish_docx.py",
        "paper/scripts/validate_publication.py",
        "paper/data/invariant-test-map.json",
    }
    require(required_sources.issubset(manifest["sources"]), "Manifest omits reproducibility-critical sources")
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
