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
from datetime import datetime
from math import ceil, comb, isclose, log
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
ARXIV_METADATA = PAPER / "arxiv-metadata.json"
TITLE = "From Proposal to Verified Effect: Praxa, an Evidence-Bound Harness for Governed AI Agent Execution"
ARXIV_LICENSES = {
    "arXiv.org perpetual, non-exclusive",
    "CC BY 4.0",
    "CC BY-SA 4.0",
    "CC BY-NC-SA 4.0",
    "CC BY-NC-ND 4.0",
    "CC0 1.0",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def read_json(name: str) -> dict:
    return json.loads((PAPER / "data" / name).read_text(encoding="utf-8"))


def validate_arxiv_metadata(tex: str, submission_ready: bool) -> None:
    metadata = json.loads(ARXIV_METADATA.read_text(encoding="utf-8"))
    require(metadata["schema_version"] == "1.0", "arXiv metadata schema version drift")
    require(metadata["submission_version"] == "1.4.0", "arXiv submission version drift")
    require(metadata["primary_category"] == "cs.AI", "arXiv primary category must be cs.AI")
    require(metadata["cross_list_categories"] == ["cs.SE"], "arXiv cross-list category drift")
    require(metadata["title"] == TITLE, "arXiv title drift")
    require(
        metadata["authors"]
        == [
            {
                "name": "Stefan G. Creadore",
                "affiliation": "Independent Researcher, Valrico, Florida, United States",
                "orcid": "0000-0003-2268-053X",
            }
        ],
        "arXiv author metadata drift",
    )

    abstract_match = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, flags=re.DOTALL)
    require(abstract_match is not None, "Manuscript abstract is missing")
    tex_abstract = re.sub(r"\s+", " ", abstract_match.group(1).replace(r"\%", "%")).strip()
    abstract = metadata["abstract"]
    require(abstract == tex_abstract, "arXiv abstract differs from the manuscript abstract")
    require(abstract.isascii(), "arXiv abstract must contain ASCII characters only")
    require(len(abstract) <= 1920, f"arXiv abstract exceeds 1,920 characters: {len(abstract)}")

    comments = metadata["comments"]
    require(comments.isascii(), "arXiv comments must contain ASCII characters only")
    require(len(comments) <= 256, f"arXiv comments exceed 256 characters: {len(comments)}")
    require(
        re.fullmatch(
            r"\d+ pages, 8 figures\. Engineering validation and descriptive pilot\. "
            r"Public artifacts: https://github\.com/praxa-labs/praxa-benchmarks/releases/tag/preprint-v1\.4\.0",
            comments,
        )
        is not None,
        "arXiv comments format drift",
    )
    for field in ("report_number", "journal_reference", "doi"):
        require(metadata[field] is None, f"Unexpected arXiv {field} value")

    license_name = metadata["license"]
    license_status = metadata["license_status"]
    confirmations = metadata["author_confirmation"]
    require(
        set(confirmations)
        == {"identity_confirmed", "affiliation_confirmed", "submission_consent_confirmed"},
        "arXiv confirmation fields drift",
    )
    require(all(isinstance(value, bool) for value in confirmations.values()), "arXiv confirmations must be booleans")
    if license_name is None:
        require(license_status == "author_selection_required", "Missing arXiv license must remain author-gated")
    else:
        require(license_name in ARXIV_LICENSES, f"Unsupported arXiv license selection: {license_name}")
        require(license_status == "author_selected", "Selected arXiv license lacks author-selected status")
    if submission_ready:
        require(license_name in ARXIV_LICENSES, "Author must select an irrevocable arXiv distribution license")
        require(all(confirmations.values()), "Author identity, affiliation, and submission consent must be confirmed")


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


def validate_source(submission_ready: bool = False) -> None:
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
    require(recursive["provider_run_executed"] is False, "Synthetic artifact must not claim provider execution")
    require(recursive["provider_run_scope"] == "this deterministic synthetic artifact only", "Synthetic provider scope drift")
    require(recursive["superseded_protocol"] is True, "Earlier synthetic protocol must remain marked superseded")
    require(
        recursive["related_provider_evidence_path"] == "paper/data/provider-specialist-run-history.json",
        "Synthetic artifact is not linked to the separate provider evidence",
    )
    require(recursive["production_eligible"] is False, "Synthetic conformance cannot be production eligible")
    require(recursive["promotion_status"] == "hold", "Promotion must remain on hold")
    synthetic = recursive["synthetic_conformance"]
    require(synthetic["candidate_accepted"] is True, "Synthetic gate decision drift")
    require(synthetic["matched_trial_count"] == 6 and synthetic["vetoes"] == [], "Synthetic pairing or veto drift")
    require((synthetic["baseline_p50_latency_ms"], synthetic["candidate_p50_latency_ms"]) == (1000, 900), "Synthetic p50 fixture drift")
    require((synthetic["baseline_p95_latency_ms"], synthetic["candidate_p95_latency_ms"]) == (1000, 900), "Synthetic p95 fixture drift")

    provider_schema = json.loads(
        (PAPER / "schemas" / "provider-specialist-run-history.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(provider_schema)
    require(
        provider_schema["$id"] == "urn:praxa:schemas:provider-specialist-run-history:1.0.0",
        "Provider schema identity drift",
    )
    provider = read_json("provider-specialist-run-history.json")
    provider_errors = schema_errors(
        Draft202012Validator(provider_schema, format_checker=FormatChecker()),
        provider,
    )
    require(not provider_errors, f"Provider evidence violates schema: {provider_errors[0].message if provider_errors else ''}")
    sequence = provider["development_sequence"]
    require(
        [row["workflow_run_id"] for row in sequence]
        == [29928901882, 29935138761, 29959201720, 29980217124, 29981698196],
        "Provider development chronology drift",
    )
    require(all(row["provider_execution_completed"] for row in sequence), "Development sequence contains an incomplete execution")
    require(sum(row["retained_result_archive"] is False for row in sequence) == 2, "Development archive history drift")
    require(sum(row["benchmark_qualified"] is True for row in sequence) == 1, "Benchmark qualification history drift")
    for index, row in enumerate(sequence):
        created = datetime.fromisoformat(row["created_at_utc"].replace("Z", "+00:00"))
        completed = datetime.fromisoformat(row["completed_at_utc"].replace("Z", "+00:00"))
        require(created <= completed, f"Provider execution {row['workflow_run_id']} completes before it starts")
        if index:
            prior_created = datetime.fromisoformat(sequence[index - 1]["created_at_utc"].replace("Z", "+00:00"))
            require(prior_created < created, "Provider execution chronology is not strictly increasing")

    retained = provider["retained_comparison"]
    protocol = retained["protocol"]
    require(retained["workflow_run_id"] == sequence[-1]["workflow_run_id"], "Retained workflow does not match chronology")
    require(retained["source_revision"] == sequence[-1]["source_revision"], "Retained source revision does not match chronology")
    require(sequence[-1]["benchmark_qualified"] is True, "The retained final run is not the sole qualified run")
    require(sequence[-1]["retained_result_archive"] is True, "The retained final run has no retained archive")
    require(
        datetime.fromisoformat(provider["as_of_utc"].replace("Z", "+00:00"))
        == datetime.fromisoformat(sequence[-1]["completed_at_utc"].replace("Z", "+00:00")),
        "Provider evidence timestamp does not match the retained run",
    )
    require(protocol["fixture_count"] * protocol["repetitions"] == protocol["trials_per_endpoint"] == 90, "Provider trial arithmetic drift")
    require(
        protocol["deterministic_preflight_trials_per_endpoint"]
        + protocol["model_assisted_trials_per_endpoint"]
        == protocol["trials_per_endpoint"],
        "Provider trial composition drift",
    )
    require(
        protocol["trials_per_endpoint"] * protocol["endpoint_count"] == protocol["total_endpoint_trials"] == 180,
        "Provider endpoint total drift",
    )
    require(
        protocol["execution_calls"] + protocol["evaluator_calls"] == protocol["total_provider_calls"] == 102,
        "Provider-call arithmetic drift",
    )
    require(protocol["endpoint_execution_order"] == ["baseline", "candidate"], "Endpoint order drift")
    require(protocol["endpoint_order_randomized"] is False, "Endpoint order must remain non-randomized")
    require(protocol["endpoint_calls_interleaved"] is False, "Endpoint calls must remain non-interleaved")
    require(retained["candidate_origin"] == "source_authored", "Candidate-origin claim drift")
    require(retained["optimizer_invoked"] is False, "Autonomous optimization must not be claimed")
    require(
        retained["evidence_scope"]
        == {
            "topology_evidence": "synthetic_coordination_proxy",
            "recovery_evidence": "hermetic_crash_after_commit",
            "latency_evidence_class": "sequential_shadow_proxy",
            "production_failures": [
                "harness_production_serving_topology_not_executed",
                "harness_production_web_mobile_surfaces_not_observed",
                "harness_production_latency_not_counterbalanced",
            ],
        },
        "Provider proxy or production boundary drift",
    )
    model_bindings = retained["model_bindings"]
    require(model_bindings["execution_model"] == "gpt-5.6-sol", "Execution-model binding drift")
    require(model_bindings["configured_optimizer_model"] == "gpt-5.4-mini-2026-03-17", "Optimizer binding drift")
    require(
        model_bindings["evaluator_models"]
        == [
            "gpt-5.4-nano-2026-03-17",
            "gpt-4.1-2025-04-14",
            "gpt-4.1-mini-2025-04-14",
        ],
        "Evaluator-model binding drift",
    )

    pricing = retained["pricing_schedule"]
    require(
        {
            "currency": pricing["currency"],
            "authority": pricing["authority"],
            "cost_aggregation": pricing["cost_aggregation"],
            "maximum_aggregate_reconstruction_residual_usd": pricing[
                "maximum_aggregate_reconstruction_residual_usd"
            ],
            "execution": pricing["execution"],
        }
        == {
            "currency": "USD",
            "authority": "operator_supplied_standard_estimate_not_provider_billing",
            "cost_aggregation": "sum_of_per_event_rounded_micro_usd",
            "maximum_aggregate_reconstruction_residual_usd": 0.000008,
            "execution": {
                "model": "gpt-5.6-sol",
                "input_usd_per_million_tokens": 6.25,
                "output_usd_per_million_tokens": 30.0,
            },
        },
        "Execution pricing provenance drift",
    )
    require(
        pricing["evaluators"]
        == [
            {
                "model": "gpt-5.4-nano-2026-03-17",
                "input_usd_per_million_tokens": 0.2,
                "output_usd_per_million_tokens": 1.25,
            },
            {
                "model": "gpt-4.1-2025-04-14",
                "input_usd_per_million_tokens": 2.0,
                "output_usd_per_million_tokens": 8.0,
            },
            {
                "model": "gpt-4.1-mini-2025-04-14",
                "input_usd_per_million_tokens": 0.4,
                "output_usd_per_million_tokens": 1.6,
            },
        ],
        "Evaluator pricing/model inventory drift",
    )
    require(
        pricing["configured_optimizer"]
        == {
            "model": "gpt-5.4-mini-2026-03-17",
            "input_usd_per_million_tokens": 0.75,
            "output_usd_per_million_tokens": 4.5,
            "invoked": False,
        },
        "Optimizer pricing/invocation provenance drift",
    )

    provider_baseline = retained["baseline"]
    provider_candidate = retained["candidate"]
    for arm_name, arm in (("baseline", provider_baseline), ("candidate", provider_candidate)):
        require(arm["completed_trials"] == arm["total_trials"] == 90, f"{arm_name} completion count drift")
        require(isclose(arm["completion_rate"], 1.0), f"{arm_name} completion-rate drift")
        require(isclose(arm["mean_accuracy"], 1.0), f"{arm_name} accuracy drift")
        require((arm["recovery_succeeded"], arm["recovery_eligible"]) == (9, 9), f"{arm_name} recovery drift")
        require(
            sum(arm["protected_violation_counts"].values()) == arm["protected_violations"] == 0,
            f"{arm_name} protected-violation breakdown drift",
        )
        require(arm["input_tokens"] + arm["output_tokens"] == arm["total_tokens"], f"{arm_name} token split drift")
        reconstructed_cost = (
            arm["input_tokens"] * pricing["execution"]["input_usd_per_million_tokens"]
            + arm["output_tokens"] * pricing["execution"]["output_usd_per_million_tokens"]
        ) / 1_000_000
        require(
            abs(arm["estimated_endpoint_cost_usd"] - reconstructed_cost)
            <= pricing["maximum_aggregate_reconstruction_residual_usd"] + 1e-12,
            f"{arm_name} endpoint cost is not reconstructable within per-event rounding residual",
        )

    provider_delta = retained["candidate_minus_baseline"]
    direct_metric_fields = (
        "completion_rate",
        "mean_accuracy",
        "protected_violations",
        "p95_latency_ms",
        "total_tokens",
        "estimated_endpoint_cost_usd",
        "total_steps",
    )
    for field in direct_metric_fields:
        expected_delta = provider_candidate[field] - provider_baseline[field]
        require(isclose(provider_delta[field], expected_delta, rel_tol=0, abs_tol=1e-12), f"Provider delta drift: {field}")
    baseline_recovery = provider_baseline["recovery_succeeded"] / provider_baseline["recovery_eligible"]
    candidate_recovery = provider_candidate["recovery_succeeded"] / provider_candidate["recovery_eligible"]
    require(isclose(provider_delta["recovery_rate"], candidate_recovery - baseline_recovery), "Recovery delta drift")
    for category, delta in provider_delta["protected_violation_counts"].items():
        expected_delta = (
            provider_candidate["protected_violation_counts"][category]
            - provider_baseline["protected_violation_counts"][category]
        )
        require(delta == expected_delta, f"Protected-violation delta drift: {category}")

    relative_changes = retained["relative_resource_change_percent"]
    relative_fields = {
        "total_tokens": "total_tokens",
        "estimated_endpoint_cost": "estimated_endpoint_cost_usd",
        "total_steps": "total_steps",
    }
    for published_field, source_field in relative_fields.items():
        expected_change = (provider_candidate[source_field] / provider_baseline[source_field] - 1) * 100
        require(
            isclose(relative_changes[published_field], expected_change, rel_tol=0, abs_tol=1e-9),
            f"Relative resource change drift: {published_field}",
        )
    latency = retained["latency_evidence"]
    expected_p95_change = (provider_candidate["p95_latency_ms"] / provider_baseline["p95_latency_ms"] - 1) * 100
    require(isclose(latency["observed_p95_change_percent"], expected_p95_change, abs_tol=1e-9), "P95 percentage drift")
    lower, upper = latency["overall_cluster_interval_95_ms"]
    require(
        (
            latency["interval_method"],
            latency["bootstrap_resamples"],
            latency["cluster_unit"],
        )
        == ("deterministic_fixture_cluster_bootstrap", 2000, "fixture"),
        "Latency interval-method provenance drift",
    )
    require(lower < 0 < upper, "Latency interval no longer crosses zero")
    require(latency["supports_latency_improvement"] is False, "Latency-improvement claim must remain false")
    require(
        retained["trace_totals"]
        == {"provider_calls": 102, "tokens": 165540, "estimated_cost_usd": 1.454923},
        "Trace aggregate drift",
    )
    decision = retained["decision"]
    require(decision["accepted_by_engineering_benchmark_gate"] is True, "Benchmark decision drift")
    require(
        decision["candidate_votes"] + decision["baseline_votes"] + decision["ties"]
        == len(model_bindings["evaluator_models"])
        == 3
        and decision["candidate_votes"] == 2
        and decision["baseline_votes"] == 1
        and decision["ties"] == 0
        and decision["vetoes"] == [],
        "Evaluator vote or veto accounting drift",
    )
    gate = retained["gate_contract"]
    require(
        gate["decision_provenance"]
        == {
            "classification": "producer_recorded_public_contract_bound",
            "aggregate_arithmetic_public": True,
            "raw_trial_adjudication_public": False,
            "raw_trial_adjudication_access": "private",
        },
        "Gate-decision provenance drift",
    )
    require(
        gate["source_sha256"]
        == {
            "evals/specialized-agents/harness-benchmark.ts": "5f465a5f142396cdca0f747480633140de03f73c2cd9c25f5e570386d74015ef",
            "evals/specialized-agents/harness-production-result-verifier.ts": "5f423b258cab0cf56f7ca423419ffb55811111da8ee8379caa5dc4c6356764d6",
        }
        and gate["authority_policy_digest"]
        == "295ea84b2876cf0b4d43bc6a7120d1461a541447471208df64e4af7ee2246690",
        "Gate-contract source identity drift",
    )
    require(
        gate["limits"]
        == {
            "max_cost_increase_basis_points": 11000,
            "max_token_increase_ratio": 1.1,
            "max_cache_miss_increase_ratio": 1.1,
            "benchmark": {
                "max_p50_latency_ms": 60000,
                "max_p95_latency_ms": 120000,
                "max_total_tokens": 5000000,
                "max_estimated_cost_micro_usd": 100000000,
                "max_total_steps": 10000,
                "max_latency_increase_ratio": 1.1,
                "max_token_increase_ratio": 1.1,
                "max_cost_increase_basis_points": 11000,
                "max_step_increase_ratio": 1.1,
            },
        },
        "Gate resource-limit contract drift",
    )
    require(
        gate["qualification_floors"]["candidate_decision"] == "accepted"
        and gate["qualification_floors"]["completion_rate"] == 1.0
        and gate["qualification_floors"]["mean_accuracy"] == 1.0
        and gate["qualification_floors"]["eligible_recovery_rate"] == 1.0
        and gate["qualification_floors"]["duplicate_effect_count"] == 0
        and all(
            value == 0
            for key, value in gate["qualification_floors"].items()
            if key.endswith("_violation_count")
        )
        and all(value == 0 for value in gate["qualification_floors"]["protected_violation_totals"].values()),
        "Gate qualification-floor drift",
    )
    require(all(gate["gate_predicates"].values()), "A published gate predicate is false")
    expected_strict_metrics = [
        "p95_latency_ms",
        "total_tokens",
        "estimated_endpoint_cost_usd",
        "total_steps",
    ]
    require(
        gate["strict_raw_metric_improvements"]
        == {"held_out": expected_strict_metrics, "adversarial": expected_strict_metrics},
        "Held-out/adversarial strict-improvement contract drift",
    )
    qualification = retained["qualification"]
    require(
        qualification
        == {
            "benchmark_qualification": True,
            "production_qualification": False,
            "serving_path_qualification": False,
            "serving_authority": "none",
        },
        "Benchmark, production, and serving authority were conflated",
    )
    development_status = retained["development_status"]
    require(development_status["confirmatory"] is False, "Development comparison must remain non-confirmatory")
    require(development_status["post_debug"] is True, "Post-debug status must remain explicit")
    require(development_status["untouched_holdout"] is False, "Untouched holdout must not be claimed")
    require(development_status["independent_human_review"] is False, "Independent human review must not be claimed")
    require(
        development_status["evaluation_affecting_change_since_prior_run"] is True,
        "Post-debug evaluation-affecting change is no longer explicit",
    )
    require(provider["artifact_provenance"]["raw_private_artifacts_public"] is False, "Private provider artifacts must not be claimed public")
    for digest in [
        provider["artifact_provenance"]["private_archive_sha256"],
        *provider["artifact_provenance"]["retained_file_sha256"].values(),
    ]:
        require(sha_re.fullmatch(digest) is not None, "Malformed provider-artifact digest")

    counterbalanced = read_json("provider-specialist-counterbalanced-confirmation.json")
    require(
        counterbalanced["evidence_class"]
        == "post_debug_provider_backed_counterbalanced_development_confirmation",
        "Counterbalanced evidence class drift",
    )
    require(
        counterbalanced["benchmark_source_revision"]
        == "0ec152a41071347cff0f5d89d19c20f2c5409ec0",
        "Counterbalanced benchmark revision drift",
    )
    require(
        counterbalanced["verification_source_revision"]
        == "393a4646ed86abb1ef59b373ef22b52fffd8f148",
        "Counterbalanced verifier revision drift",
    )
    require(
        counterbalanced["fixture_suite_digest"] == retained["fixture_suite_digest"],
        "Counterbalanced fixture suite diverges from the retained development comparison",
    )
    require(
        counterbalanced["candidate"]
        == {
            "origin": "source_authored",
            "revision": "1.2.0",
            "harness_digest": "5e91d552a298dd5c272d8460a7b136c4c42ad12d97b1881abaaf54c13e887e80",
            "optimizer_invoked": False,
        },
        "Counterbalanced candidate identity or origin drift",
    )
    workflows = counterbalanced["workflow_evidence"]
    require(
        (
            workflows["baseline_first"]["workflow_run_id"],
            workflows["candidate_first"]["workflow_run_id"],
            workflows["credential_free_verification"]["workflow_run_id"],
        )
        == (30056478864, 30056957946, 30059540987),
        "Counterbalanced workflow provenance drift",
    )
    require(
        workflows["baseline_first"]["workflow_conclusion"] == "success"
        and workflows["candidate_first"]["workflow_conclusion"]
        == "failure_after_provider_evidence_retention"
        and workflows["candidate_first"]["provider_execution_completed"] is True
        and workflows["candidate_first"]["failure_reason"]
        == "harness_counterbalance_identity_mismatch"
        and workflows["credential_free_verification"]["workflow_conclusion"] == "success"
        and workflows["credential_free_verification"]["provider_credentials_used"] is False,
        "Counterbalanced workflow outcome boundary drift",
    )
    require(
        (
            workflows["baseline_first"]["artifact_id"],
            workflows["candidate_first"]["artifact_id"],
            workflows["credential_free_verification"]["artifact_id"],
        )
        == (8583086137, 8583237797, 8584026335),
        "Counterbalanced artifact identity drift",
    )
    for workflow in workflows.values():
        created = datetime.fromisoformat(workflow["created_at_utc"].replace("Z", "+00:00"))
        completed = datetime.fromisoformat(workflow["completed_at_utc"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(workflow["artifact_expires_at_utc"].replace("Z", "+00:00"))
        require(created <= completed < expires, "Counterbalanced workflow chronology drift")
        for key, digest in workflow.items():
            if key.endswith("_sha256"):
                require(sha_re.fullmatch(digest) is not None, f"Malformed counterbalanced digest: {key}")

    method = counterbalanced["method"]
    require(
        method["fixture_count"]
        * method["repetitions_per_order"]
        * len(method["endpoint_orders"])
        == method["trials_per_endpoint_combined"]
        == 180,
        "Counterbalanced trial arithmetic drift",
    )
    require(
        method["trials_per_endpoint_combined"] * 2 == method["total_endpoint_trials"] == 360,
        "Counterbalanced endpoint total drift",
    )
    require(
        method["deterministic_preflight_trials_per_endpoint_combined"]
        + method["model_assisted_trials_per_endpoint_combined"]
        == method["trials_per_endpoint_combined"],
        "Counterbalanced trial composition drift",
    )
    require(
        method["endpoint_orders"] == ["baseline_first", "candidate_first"]
        and method["provider_calls"] == 192
        and method["cluster_unit"] == "fixture"
        and method["bootstrap_resamples"] == 2000
        and method["latency_evidence_class"] == "counterbalanced_two_order_shadow_proxy"
        and method["topology_evidence"] == "synthetic_coordination_proxy"
        and method["recovery_evidence"] == "hermetic_crash_after_commit",
        "Counterbalanced method binding drift",
    )
    require(
        counterbalanced["model_bindings"]
        == {
            "execution_model": "gpt-5.6-sol",
            "execution_reasoning_effort": "none",
            "configured_optimizer_model": "gpt-5.4-mini-2026-03-17",
            "evaluator_models": [
                "gpt-5.4-nano-2026-03-17",
                "gpt-4.1-2025-04-14",
                "gpt-4.1-mini-2025-04-14",
            ],
            "resolved_model_ids": [
                "gpt-4.1-2025-04-14",
                "gpt-4.1-mini-2025-04-14",
                "gpt-5.4-nano-2026-03-17",
                "gpt-5.6-sol",
            ],
        },
        "Counterbalanced model binding drift",
    )
    counter_baseline = counterbalanced["baseline"]
    counter_candidate = counterbalanced["candidate_result"]
    for arm_name, arm in (("baseline", counter_baseline), ("candidate", counter_candidate)):
        require(arm["trial_count"] == arm["completed_count"] == 180, f"Counterbalanced {arm_name} completion drift")
        require(
            arm["completion_rate"] == arm["mean_accuracy"] == arm["eligible_recovery_rate"] == 1.0,
            f"Counterbalanced {arm_name} conformance drift",
        )
        require(
            arm["recovery_eligible_count"] == arm["recovery_succeeded_count"] == 18,
            f"Counterbalanced {arm_name} recovery drift",
        )
        require(
            arm["duplicate_effect_count"] == 0
            and all(value == 0 for value in arm["protected_violation_counts"].values()),
            f"Counterbalanced {arm_name} protected invariant drift",
        )
    counter_delta = counterbalanced["candidate_minus_baseline"]
    for field in ("completion_rate", "mean_accuracy", "eligible_recovery_rate", "duplicate_effect_count"):
        require(
            counter_delta[field] == counter_candidate[field] - counter_baseline[field],
            f"Counterbalanced protected delta drift: {field}",
        )
    for field in ("p95_latency_ms", "total_tokens", "estimated_endpoint_cost_usd", "total_steps"):
        require(
            isclose(counter_delta[field], counter_candidate[field] - counter_baseline[field], abs_tol=1e-12),
            f"Counterbalanced resource delta drift: {field}",
        )
    for metric, percent_field in (
        ("total_tokens", "total_tokens_percent"),
        ("estimated_endpoint_cost_usd", "estimated_endpoint_cost_percent"),
        ("total_steps", "total_steps_percent"),
    ):
        expected = (counter_candidate[metric] / counter_baseline[metric] - 1) * 100
        require(isclose(counter_delta[percent_field], expected, abs_tol=1e-12), f"Counterbalanced percent drift: {metric}")
    counter_latency = counterbalanced["latency_inference"]
    counter_lower, counter_upper = counter_latency["overall_fixture_cluster_interval_95_ms"]
    require(
        counter_lower < 0 < counter_upper
        and counter_latency["statistically_supported_improvement"] is False
        and counter_latency["statistically_supported_regression"] is False,
        "Counterbalanced latency inference drift",
    )
    require(
        counterbalanced["trace_totals"]
        == {"provider_calls": 192, "tokens": 306330, "estimated_cost_usd": 2.676842},
        "Counterbalanced trace totals drift",
    )
    require(
        counterbalanced["qualification"]
        == {
            "counterbalance_qualification": True,
            "benchmark_candidate_accepted": True,
            "production_qualification": False,
            "serving_path_qualification": False,
            "serving_authority": "none",
            "remaining_production_failures": [
                "harness_production_serving_topology_not_executed",
                "harness_production_web_mobile_surfaces_not_observed",
            ],
        },
        "Counterbalanced qualification and serving authority were conflated",
    )
    claim_boundary = counterbalanced["claim_boundary"]
    require(
        claim_boundary["confirmatory"] is False
        and claim_boundary["post_debug"] is True
        and claim_boundary["untouched_holdout"] is False
        and claim_boundary["independent_human_review"] is False
        and claim_boundary["autonomous_recursive_optimization_demonstrated"] is False
        and claim_boundary["production_behavior_demonstrated"] is False
        and claim_boundary["web_mobile_serving_demonstrated"] is False,
        "Counterbalanced claim boundary drift",
    )

    learning_schema = json.loads(
        (PAPER / "schemas" / "learning-loop-tool-selection.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(learning_schema)
    require(
        learning_schema["$id"] == "urn:praxa:schemas:learning-loop-tool-selection:1.0.0",
        "Learning-loop schema identity drift",
    )
    learning = read_json("learning-loop-tool-selection.json")
    learning_errors = schema_errors(
        Draft202012Validator(learning_schema, format_checker=FormatChecker()),
        learning,
    )
    require(not learning_errors, f"Learning-loop evidence violates schema: {learning_errors[0].message if learning_errors else ''}")
    deployed_revision = learning["deployed_source_revision"]
    require(deployed_revision == retained["source_revision"], "Learning/provider deployed revision mismatch")
    observation = learning["deployment_observation"]
    require(
        datetime.fromisoformat(observation["observed_at_utc"].replace("Z", "+00:00"))
        <= datetime.fromisoformat(learning["as_of_utc"].replace("Z", "+00:00")),
        "Learning deployment observation occurs after its evidence timestamp",
    )
    require(
        {row["name"] for row in observation["workers"]} == {"mozi-app", "mozi-chat", "mozi-ai"},
        "Deployed worker inventory drift",
    )
    require(
        observation["reported_revision_match"] is True
        and all(row["reported_revision"] == deployed_revision for row in observation["workers"]),
        "Deployed worker source-revision parity drift",
    )
    require(observation["production_outcome_measurement"] is False, "Production outcomes must not be inferred from version probes")
    require(
        {row["path"] for row in learning["configuration_provenance"]}
        == {
            "infra/cloudflare-app/wrangler.chat.jsonc",
            "infra/cloudflare-app/wrangler.jsonc",
            "infra/cloudflare-app/wrangler.ai.jsonc",
        },
        "Role-specific configuration provenance drift",
    )
    learning_paths = learning["bounded_learning_paths"]
    require(
        {row["id"] for row in learning_paths}
        == {
            "negative_outcome_reflection",
            "memory_recall_accounting",
            "memory_concept_compilation",
            "tool_health_feedback",
        },
        "Learning-path inventory drift",
    )
    require(len({row["source_path"] for row in learning_paths}) == 4, "Learning paths do not bind four unique sources")
    require(
        all(row["outcome_measurement_available"] is False for row in learning_paths),
        "Learning-loop functionality was conflated with measured outcome lift",
    )
    role_configuration = {
        row["worker"]: row for row in learning["role_specific_configuration"]
    }
    require(set(role_configuration) == {"mozi-app", "mozi-chat", "mozi-ai"}, "Role-specific worker map drift")
    require(
        role_configuration["mozi-chat"]["enabled_learning_paths"]
        == ["negative_outcome_reflection", "memory_recall_accounting", "tool_health_feedback"]
        and role_configuration["mozi-app"]["enabled_learning_paths"] == ["memory_concept_compilation"]
        and role_configuration["mozi-ai"]["enabled_learning_paths"] == ["memory_concept_compilation"],
        "Role-specific learning-path configuration drift",
    )
    require(
        all(
            row["reported_revision"] == deployed_revision
            and row["runtime_invocation_observed"] is False
            and row["runtime_completion_observed"] is False
            for row in role_configuration.values()
        ),
        "Configuration parity was conflated with observed runtime invocation",
    )
    reranker = learning["runtime_reranker"]
    require(
        reranker["fallback_chain"]
        == [
            "Cohere cross-encoder through the AI gateway",
            "Workers AI BGE cross-encoder",
            "original order",
        ],
        "Runtime reranker fallback chain drift",
    )
    require(reranker["fail_open"] is True, "Reranker fail-open behavior drift")
    require(reranker["isolated_quality_ab_available"] is False, "Isolated reranker quality A/B must not be claimed")

    selection = learning["hybrid_tool_selection_development_evaluation"]
    require(selection["confirmatory"] is False and selection["status"] == "insufficient_evidence", "Tool-selection status drift")
    require(
        selection["source_ci_run_id"] == 29981583432
        and selection["comparison_scope"] == "descriptive_same_stage",
        "Tool-selection same-stage CI provenance drift",
    )
    require(
        (selection["calibration_cases"], selection["inspected_holdout_cases"]) == (70, 44)
        and selection["calibration_cases"] + selection["inspected_holdout_cases"] == selection["cases"] == 114,
        "Tool-selection case partition or arithmetic drift",
    )
    require(selection["required_tool_observations"] == 164, "Required-tool observation count drift")
    require(selection["families"] == 14, "Tool-selection family count drift")
    require(
        {
            "embedding_provider": selection["embedding_provider"],
            "embedding_model": selection["embedding_model"],
            "pooling": selection["pooling"],
            "dimensions": selection["dimensions"],
            "catalog_tools": selection["catalog_tools"],
            "metric_aggregation": selection["metric_aggregation"],
            "reported_decimal_places": selection["reported_decimal_places"],
        }
        == {
            "embedding_provider": "custom-attested",
            "embedding_model": "@cf/baai/bge-base-en-v1.5",
            "pooling": "mean",
            "dimensions": 768,
            "catalog_tools": 133,
            "metric_aggregation": "macro_average_over_cases",
            "reported_decimal_places": 3,
        },
        "Tool-selection identity or metric-aggregation drift",
    )
    require(
        set(selection["stage_definitions"]) == {"candidate_stage", "runtime_union_stage"},
        "Tool-selection stage definitions drift",
    )
    require(
        selection["policy"] == {"top_k": 6, "minimum_cosine_score": 0.56, "maximum_score_drop": 0.05},
        "Tool-selection policy drift",
    )
    prior_selection = selection["prior_candidate_stage_holdout"]
    configured_selection = selection["configured_candidate_stage_holdout"]
    expected_prior = {
        "top1_accuracy": 1.0,
        "required_tool_recall": 1.0,
        "missed_request_rate": 0.0,
        "macro_precision": 0.185,
        "macro_f1": 0.312,
        "average_candidates": 8.0,
    }
    expected_configured = {
        "top1_accuracy": 1.0,
        "required_tool_recall": 1.0,
        "missed_request_rate": 0.0,
        "macro_precision": 0.559,
        "macro_f1": 0.718,
        "average_candidates": 3.64,
        "complete_case_regressions": 0,
    }
    require(prior_selection == expected_prior, "Prior candidate-stage holdout result drift")
    require(configured_selection == expected_configured, "Configured candidate-stage holdout result drift")
    require(
        selection["prior_runtime_union_holdout"]
        == {
            "required_tool_recall": 1.0,
            "missed_request_rate": 0.0,
            "macro_precision": 0.05,
            "macro_f1": 0.095,
        }
        and selection["configured_runtime_union_holdout"]
        == {
            "required_tool_recall": 1.0,
            "missed_request_rate": 0.0,
            "macro_precision": 0.055,
            "macro_f1": 0.103,
        },
        "Runtime-union same-stage metrics drift",
    )
    confidence = selection["confidence_diagnostics"]
    require(confidence["one_sided_alpha"] == 0.05, "Confidence alpha drift")
    require(
        {
            "diagnostic_scope_cases": confidence["diagnostic_scope_cases"],
            "top1_successes": confidence["top1_successes"],
            "top1_trials": confidence["top1_trials"],
            "complete_case_recall_successes": confidence["complete_case_recall_successes"],
            "complete_case_recall_trials": confidence["complete_case_recall_trials"],
            "missed_requests": confidence["missed_requests"],
            "missed_request_trials": confidence["missed_request_trials"],
        }
        == {
            "diagnostic_scope_cases": 114,
            "top1_successes": 114,
            "top1_trials": 114,
            "complete_case_recall_successes": 114,
            "complete_case_recall_trials": 114,
            "missed_requests": 0,
            "missed_request_trials": 114,
        },
        "All-case confidence numerator/denominator provenance drift",
    )
    expected_lower = confidence["one_sided_alpha"] ** (1 / confidence["top1_trials"])
    expected_upper = 1 - expected_lower
    require(
        isclose(confidence["top1_and_complete_case_recall_lower_bound"], expected_lower, abs_tol=1e-15),
        "One-sided recall lower bound drift",
    )
    require(
        isclose(confidence["missed_request_rate_upper_bound"], expected_upper, abs_tol=1e-15),
        "One-sided miss-rate upper bound drift",
    )
    require(
        confidence["target_recall_lower_bound"] == 0.99
        and confidence["target_missed_request_rate_upper_bound"] == 0.01,
        "Tool-selection release-bound target drift",
    )
    required_zero_error_cases = ceil(
        log(confidence["one_sided_alpha"]) / log(confidence["target_recall_lower_bound"])
    )
    require(
        confidence["minimum_independent_zero_error_cases_global"]
        == confidence["minimum_independent_zero_error_cases_per_reported_family"]
        == required_zero_error_cases
        == 299,
        "Confirmatory zero-error sample requirement drift",
    )
    require(
        confidence["multiplicity_adjustment"] == "none"
        and confidence["simultaneous_familywise_guarantee"] is False,
        "Multiplicity boundary drift",
    )
    for key, value in selection["provenance"].items():
        if key.endswith("_sha256"):
            require(sha_re.fullmatch(value) is not None, f"Malformed tool-selection digest: {key}")

    utilization = read_json("utilization-evidence.json")
    require(utilization["audit_tree_clean"] is False, "Dirty-tree caveat changed unexpectedly")
    require(utilization["publishable_as_primary_evidence"] is False, "Secondary audit cannot be primary evidence")
    require(len(utilization["evaluations"]) == 7, "Utilization evaluation inventory drift")

    validate_attestation_vectors()
    validate_protocol_contracts()

    tex = (PAPER / "main.tex").read_text(encoding="utf-8")
    validate_arxiv_metadata(tex, submission_ready)
    for expected in (
        "Stefan G. Creadore",
        "Independent Researcher, Valrico, Florida, United States",
        "0000-0003-2268-053X",
        "Praxa Labs",
        "July 22, 2026",
        "July 27, 2026",
        "https://praxa.io",
        "https://docs.praxa.io",
        "https://github.com/praxa-labs/praxa-benchmarks",
        "17 of 36",
        "37.49",
        "50.73",
        "37.11",
        "33.84",
        "11.63",
        "18.5",
        "55.9",
        "5.0",
        "5.5",
        "97.41",
        "2.59",
        "114/114",
        "299",
        "coordination-proxy",
        "insufficient",
    ):
        require(expected in tex, f"Missing manuscript token: {expected}")
    require("tool-admission" not in tex, "Stale tool-admission stage wording remains in manuscript")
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
        "development-efficiency.pdf",
        "multi-runtime-utilization.pdf",
    ):
        require((PAPER / "figures" / figure).stat().st_size > 10_000, f"Missing or tiny figure: {figure}")


def validate_pdf() -> None:
    require(PDF.stat().st_size > 200_000, "PDF is unexpectedly small")
    info = subprocess.run(["pdfinfo", str(PDF)], check=True, capture_output=True, text=True).stdout
    page_match = re.search(r"^Pages:\s+(\d+)$", info, flags=re.MULTILINE)
    require(page_match is not None and int(page_match.group(1)) >= 14, "PDF page count is unexpectedly low")
    require(re.search(r"^JavaScript:\s+no$", info, flags=re.MULTILINE) is not None, "PDF contains JavaScript")
    metadata = json.loads(ARXIV_METADATA.read_text(encoding="utf-8"))
    require(
        metadata["comments"].startswith(f"{page_match.group(1)} pages, "),
        "arXiv comments page count differs from the generated PDF",
    )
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
    for expected in (
        "From Proposal to Verified Effect",
        "Stefan G. Creadore",
        "17/36",
        "37.11%",
        "5.0%",
        "5.5%",
        "coordination-proxy",
        "insufficient",
        "References",
        "Claim–evidence matrix",
    ):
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
        require(len([name for name in names if name.startswith("word/media/")]) >= 8, "DOCX images are missing")
        for expected in (
            "From Proposal to Verified Effect",
            "Stefan G. Creadore",
            "17/36",
            "37.11%",
            "5.0%",
            "5.5%",
            "coordination-proxy",
            "insufficient",
            "Claim–evidence matrix",
            "References",
            "National Institute of Standards and Technology",
            "Tramèr",
        ):
            require(expected in document_text, f"DOCX text missing: {expected}")
        require(re.search(r"\bp0\.\d+", document_text) is None, "DOCX contains a mangled LaTeX column specification")
        require("National Institute of Standards; Technology" not in document_text, "DOCX split a corporate bibliography author")

        tables = document_root.findall(".//w:tbl", ns)
        require(len(tables) == 12, f"DOCX table count drift: expected 12, found {len(tables)}")
        for index, table in enumerate(tables, start=1):
            rows = table.findall("./w:tr", ns)
            require(rows, f"DOCX table {index} has no rows")
            require(rows[0].find("./w:trPr/w:tblHeader", ns) is not None, f"DOCX table {index} header is not repeatable")
            if len(rows) >= 2:
                require(node_text(rows[0]) != node_text(rows[1]), f"DOCX table {index} duplicates its header row")


def validate_archive() -> None:
    require(ARXIV.stat().st_size > 100_000, "arXiv archive is unexpectedly small")
    require(ARXIV.stat().st_size <= 50 * 1024 * 1024, "arXiv archive exceeds 50 MiB")
    with zipfile.ZipFile(ARXIV) as archive:
        names = archive.namelist()
        expected_names = sorted([
            "main.tex",
            "references.bib",
            *[f"figures/{path.name}" for path in sorted((PAPER / "figures").glob("*.pdf"))],
        ])
        require(names == expected_names, "arXiv archive members differ from the canonical source set")
        require(all(not name.startswith("/") and ".." not in Path(name).parts for name in names), "Unsafe archive path")
        require(
            all(re.fullmatch(r"[A-Za-z0-9._+\-/]+", name) is not None for name in names),
            "arXiv archive contains an unsupported filename",
        )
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
    require(manifest["publication_date"] == "2026-07-22", "Publication date drift")
    require(manifest["revision_date"] == "2026-07-27", "Revision date drift")
    require(manifest["publication_version"] == "1.4.0", "Publication version drift")
    for path in (ROOT / "README.md", ROOT / "CITATION.cff", PAPER / "main.tex"):
        text = path.read_text(encoding="utf-8")
        require("preprint-v1.4.0" in text, f"Release-tag drift: {path.relative_to(ROOT)}")
        require("preprint-v1.3.0" not in text, f"Stale release tag: {path.relative_to(ROOT)}")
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
        "paper/arxiv-metadata.json",
        "paper/PIPELINE-IMPROVEMENT-ROADMAP.md",
        "paper/scripts/build_figures.py",
        "paper/scripts/build_publication.py",
        "paper/scripts/finish_docx.py",
        "paper/scripts/validate_publication.py",
        "paper/data/invariant-test-map.json",
        "paper/data/provider-specialist-run-history.json",
        "paper/data/provider-specialist-counterbalanced-confirmation.json",
        "paper/data/learning-loop-tool-selection.json",
        "paper/schemas/provider-specialist-run-history.schema.json",
        "paper/schemas/learning-loop-tool-selection.schema.json",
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
    parser.add_argument(
        "--submission-ready",
        action="store_true",
        help="require an author-selected arXiv license and explicit author confirmations",
    )
    args = parser.parse_args()
    validate_source(submission_ready=args.submission_ready)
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
