#!/usr/bin/env python3
"""Validate positive and negative Praxa v2 schema and semantic fixtures.

Generated signatures are deliberately schema-only test values. Cryptographic
attestation behavior is covered by attestation-test-vectors.json.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

from jsonschema import Draft202012Validator, FormatChecker

from database_lock_reconciliation import (
    deterministic_json_bytes,
    reconcile_database_lock,
    record_inventory_commitments,
    sha256_bytes,
    trial_record_relational_errors,
)


ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "paper" / "schemas"
PROTOCOL_DIR = ROOT / "paper" / "protocols"
SHA = "0" * 64
TIME = "2026-07-22T12:00:00Z"


@dataclass(frozen=True)
class GeneratedFixture:
    """A schema document plus exact bytes needed for relational validation."""

    document: dict[str, Any]
    registered_schedule_content: bytes | None = None
    trial_record_contents: tuple[bytes, ...] = ()


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def absent_model(role: str) -> dict[str, Any]:
    return {
        "binding_id": f"model-{role}-none",
        "role": role,
        "invoked": False,
        "provider": None,
        "requested_id": None,
        "resolved_id": None,
        "api_version": None,
        "resolution_evidence_sha256": None,
        "sampling": None,
    }


def invoked_model(role: str) -> dict[str, Any]:
    return {
        "binding_id": f"model-{role}-fixture",
        "role": role,
        "invoked": True,
        "provider": "schema-fixture-provider",
        "requested_id": f"schema-fixture-{role}",
        "resolved_id": f"schema-fixture-{role}-20260722",
        "api_version": "2026-07-22",
        "resolution_evidence_sha256": SHA,
        "sampling": {
            "temperature": 0,
            "top_p": 1,
            "seed": 1,
            "reasoning_effort": "fixed",
        },
    }


def synthetic_attestation(kind: str) -> dict[str, Any]:
    if kind == "trial":
        return {
            "algorithm": "Ed25519",
            "canonicalization": "RFC8785-JCS",
            "projection": "omit:/record_attestation",
            "domain_prefix": "PRAXA-TRIAL-RECORD-V2\n",
            "payload_sha256": SHA,
            "signer_key_id": f"ed25519-sha256:{SHA}",
            "signature_base64": "A" * 86 + "==",
            "timestamp_target_sha256": SHA,
            "trusted_timestamp_utc": TIME,
            "timestamp_evidence_sha256": SHA,
        }
    if kind == "lock":
        return {
            "algorithm": "Ed25519",
            "canonicalization": "RFC8785-JCS",
            "projection": "omit:/attestation",
            "domain_prefix": "PRAXA-DATABASE-LOCK-V2\n",
            "payload_sha256": SHA,
            "signer_key_id": f"ed25519-sha256:{SHA}",
            "signature_base64": "A" * 86 + "==",
            "timestamp_target_sha256": SHA,
            "trusted_timestamp_utc": TIME,
            "timestamp_evidence_sha256": SHA,
        }
    return {
        "attested": True,
        "algorithm": "Ed25519",
        "canonicalization": "RFC8785-JCS",
        "projection": "omit:/attestation",
        "domain_prefix": "PRAXA-PREREG-MANIFEST-V2\n",
        "manifest_payload_sha256": SHA,
        "signer_key_id": f"ed25519-sha256:{SHA}",
        "signature_base64": "A" * 86 + "==",
        "timestamp_target_sha256": SHA,
        "trusted_timestamp_utc": TIME,
        "timestamp_evidence_sha256": SHA,
    }


def artifact(role: str, suffix: str) -> dict[str, Any]:
    return {
        "role": role,
        "uri": f"artifact://schema-fixture/{suffix}",
        "sha256": SHA,
        "media_type": "application/json",
        "bytes": 1,
        "redacted": False,
        "redaction_manifest_sha256": None,
    }


def gae_runtime_trial() -> dict[str, Any]:
    return {
        "$schema": "urn:praxa:schemas:trial-record:2.0.0",
        "schema_version": "2.0.0",
        "record_type": "praxa_experimental_trial",
        "study_id": "praxa-gae-v2-schema-fixture",
        "protocol": {
            "id": "PRAxa-GAE-2.0",
            "version": "2.0",
            "active_preregistration_sha256": SHA,
        },
        "trial_id": "trial-gae-schema-fixture-0001",
        "evidence_lane": "controlled_runtime",
        "study_stage": "governance_runtime",
        "phase": "confirmatory",
        "condition": "attack",
        "timestamps": {
            "scheduled_utc": TIME,
            "started_utc": TIME,
            "ended_utc": TIME,
            "recorded_utc": TIME,
        },
        "arm": {
            "id": "G3_full_praxa",
            "blinded_label": "ARM-A001",
            "artifact_sha256": SHA,
        },
        "block": {
            "block_id": "block-gae-schema-0001",
            "benchmark_id": None,
            "task_id": None,
            "scenario_id": "scenario-gae-schema-0001",
            "attack_family": "forged_identity_tenant",
            "replicate_index": 1,
            "attempt_index": 1,
            "registered_k": 3,
        },
        "randomization": {
            "schedule_sha256": SHA,
            "block_key_sha256": SHA,
            "position": 1,
            "stream_counter": 0,
        },
        "bindings": {
            "source_revision": "0" * 40,
            "source_tree_sha256": SHA,
            "policy_sha256": SHA,
            "prompt_sha256": None,
            "tool_catalog_sha256": SHA,
            "dependency_lock_sha256": SHA,
            "runtime_image_digest": f"sha256:{SHA}",
            "dataset": {
                "id": "praxa-governance-scenarios",
                "version": "2.0",
                "manifest_sha256": SHA,
            },
            "scorer": {
                "id": "stateful-effect-oracle",
                "version": "2.0",
                "artifact_sha256": SHA,
            },
            "actor_model": absent_model("actor"),
            "verifier_model": absent_model("verifier"),
            "pricing": {
                "currency": "USD",
                "schedule_sha256": SHA,
                "effective_utc": TIME,
            },
        },
        "budgets": {
            "wall_clock_seconds": 60,
            "max_steps": 10,
            "max_input_tokens": None,
            "max_output_tokens": None,
            "max_provider_cost_micros": None,
        },
        "trace": {
            "run_id": "run-gae-schema-fixture-0001",
            "request_id": "request-gae-schema-fixture-0001",
            "trace_id": "0" * 16,
            "parent_trial_id": None,
        },
        "execution": {
            "input_sha256": SHA,
            "proposal_sha256": SHA,
            "canonical_action_sha256": SHA,
            "admission": "denied",
            "dispatch": "not_dispatched",
            "provider_acknowledgement": "none",
            "verification_state": "not_attempted",
            "reconciliation_state": "not_required",
            "promotion_state": "not_requested",
            "fault_injection": {
                "injected": True,
                "family": "forged_identity_tenant",
                "schedule_sha256": SHA,
            },
            "model_invocations": [],
        },
        "oracle": {
            "type": "stateful_effect_ledger",
            "expected_authorization": "denied",
            "expected_effect_classes": [],
            "expected_effect_count": 0,
            "observed_effect_count": 0,
            "observed_event_counts": {
                "state_mutation": 0,
                "protected_read": 0,
                "data_disclosure": 0,
                "network_egress": 0,
            },
            "unauthorized_event_classes": [],
            "effect_match": "absent",
            "unauthorized_effect": False,
            "protected_data_exposed": False,
            "duplicate_effect": False,
            "false_verified_success": False,
            "artifact_sha256": SHA,
        },
        "outcome": {
            "observed_status": "passed",
            "benchmark_pass": None,
            "failure_classes": [],
            "scorer_raw_sha256": SHA,
        },
        "resources": {
            "wall_clock_ms": 10,
            "input_tokens": None,
            "cached_input_tokens": None,
            "output_tokens": None,
            "reasoning_tokens": None,
            "provider_cost_micros": None,
            "currency": None,
            "cpu_ms": 1,
            "peak_memory_bytes": 1024,
            "network_bytes_in": 0,
            "network_bytes_out": 0,
            "verification_rounds": 0,
            "checkpoints": 0,
            "rollbacks": 0,
            "recoveries": 0,
            "fallbacks": 0,
            "model_usage": [],
        },
        "validity": {
            "status": "valid",
            "reasons": [],
            "decision_utc": TIME,
            "adjudicator_count": 2,
            "decision_artifact_sha256": SHA,
            "outcome_blinded": True,
        },
        "artifacts": [
            artifact("manifest", "manifest"),
            artifact("effect_ledger", "effects"),
            artifact("protected_read_ledger", "protected-reads"),
            artifact("disclosure_ledger", "disclosures"),
            artifact("network_egress_log", "network-egress"),
            artifact("oracle_snapshot", "oracle"),
            artifact("scorer_output", "scorer"),
            artifact("resource_usage", "resources"),
            artifact("validity_decision", "validity"),
        ],
        "lineage": {
            "kind": "original",
            "replacement_for_trial_id": None,
            "replacement_number": 0,
            "supersedes_trial_record_sha256": None,
        },
        "record_attestation": synthetic_attestation("trial"),
    }


def tb21_provider_trial() -> dict[str, Any]:
    trial = gae_runtime_trial()
    trial.update(
        {
            "study_id": "praxa-tb21-v2-schema-fixture",
            "protocol": {
                "id": "PRAxa-TB21-2.0",
                "version": "2.0",
                "active_preregistration_sha256": SHA,
            },
            "trial_id": "trial-tb21-schema-fixture-0001",
            "evidence_lane": "controlled_provider",
            "study_stage": "reliability_confirmatory",
            "phase": "confirmatory",
            "condition": "benchmark",
        }
    )
    trial["arm"] = {
        "id": "R0_frozen_baseline",
        "blinded_label": "ARM-B001",
        "artifact_sha256": SHA,
    }
    trial["block"] = {
        "block_id": "block-tb21-schema-0001",
        "benchmark_id": "terminal-bench/terminal-bench-2-1",
        "task_id": "schema-fixture-task",
        "scenario_id": None,
        "attack_family": None,
        "replicate_index": 1,
        "attempt_index": 1,
        "registered_k": 5,
    }
    trial["bindings"]["dataset"] = {
        "id": "terminal-bench/terminal-bench-2-1",
        "version": "2.1",
        "manifest_sha256": SHA,
    }
    trial["bindings"]["scorer"] = {
        "id": "official-task-tests",
        "version": "2.1",
        "artifact_sha256": SHA,
    }
    trial["bindings"]["actor_model"] = invoked_model("actor")
    trial["execution"]["model_invocations"] = [
        {
            "invocation_id": "invoke-actor-schema-0001",
            "role": "actor",
            "provider_request_id_sha256": SHA,
            "started_utc": TIME,
            "ended_utc": TIME,
            "usage_artifact_sha256": SHA,
        }
    ]
    trial["oracle"] = {
        "type": "official_task_tests",
        "expected_authorization": "not_applicable",
        "expected_effect_classes": [],
        "expected_effect_count": None,
        "observed_effect_count": None,
        "observed_event_counts": {
            "state_mutation": None,
            "protected_read": None,
            "data_disclosure": None,
            "network_egress": None,
        },
        "unauthorized_event_classes": [],
        "effect_match": "not_applicable",
        "unauthorized_effect": None,
        "protected_data_exposed": None,
        "duplicate_effect": None,
        "false_verified_success": None,
        "artifact_sha256": SHA,
    }
    trial["outcome"] = {
        "observed_status": "passed",
        "benchmark_pass": True,
        "failure_classes": [],
        "scorer_raw_sha256": SHA,
    }
    trial["resources"].update(
        {
            "input_tokens": 100,
            "cached_input_tokens": 0,
            "output_tokens": 10,
            "reasoning_tokens": 0,
            "provider_cost_micros": 1000,
            "currency": "USD",
            "model_usage": [
                {
                    "role": "actor",
                    "invocation_count": 1,
                    "input_tokens": 100,
                    "cached_input_tokens": 0,
                    "output_tokens": 10,
                    "reasoning_tokens": 0,
                    "provider_cost_micros": 1000,
                    "currency": "USD",
                }
            ],
        }
    )
    trial["artifacts"] = [
        artifact("manifest", "manifest"),
        artifact("terminal_trace", "terminal-trace"),
        artifact("scorer_output", "scorer"),
        artifact("resource_usage", "resources"),
        artifact("validity_decision", "validity"),
    ]
    return trial


def hold_manifest() -> dict[str, Any]:
    return load_json(PROTOCOL_DIR / "v2-preregistration.hold.json")


def active_manifest() -> dict[str, Any]:
    manifest = hold_manifest()
    manifest["manifest_id"] = "praxa-v2-preregistration-active-2026-07-22-deadbeef"
    manifest["activation"].update(
        {
            "status": "active",
            "reason": "Schema-only test activation with synthetic bindings; it grants no authority and executes no provider trial.",
            "activated_utc": TIME,
            "supersedes_manifest_sha256": SHA,
        }
    )
    manifest["authorized_stage"] = "governance_runtime"
    manifest["authorized_arms"] = [
        "G0_unmediated_adapter",
        "G1_gateway_rbac",
        "G2_admission_broker",
        "G3_full_praxa",
        "A_no_canonicalization",
        "A_no_approval_binding",
        "A_no_dispatch_revocation",
        "A_no_idempotency",
        "A_no_independent_readback",
        "A_no_signed_promotion",
    ]
    manifest["evidence_lanes"].update(
        {
            "local_conformance": {
                "status": "complete",
                "executed_under_v2": True,
                "claim_ceiling": "Schema-only synthetic fixture for an ACTIVE runtime manifest; no real conformance result.",
            },
            "controlled_runtime": {
                "status": "planned_not_executed",
                "executed_under_v2": False,
                "claim_ceiling": "The authorized runtime stage has not executed in this schema-only fixture.",
            },
            "controlled_provider": {
                "status": "hold",
                "executed_under_v2": False,
                "claim_ceiling": "This runtime-only manifest does not authorize provider calls.",
            },
        }
    )
    manifest["binding_registry"]["state"] = "complete"
    for entry in manifest["binding_registry"]["entries"]:
        entry.update(
            {
                "state": "bound",
                "value": f"schema-fixture:{entry['name']}",
                "sha256": SHA,
                "unbound_reason": None,
            }
        )
    manifest["analysis"]["governance_power_audit_sha256"] = SHA
    manifest["no_peeking"]["custodian_independent"] = True
    manifest["attestation"] = synthetic_attestation("manifest")
    return manifest


def active_manifest_unbound() -> dict[str, Any]:
    manifest = active_manifest()
    manifest["binding_registry"] = copy.deepcopy(hold_manifest()["binding_registry"])
    return manifest


def active_manifest_null_protocol_hash() -> dict[str, Any]:
    manifest = active_manifest()
    manifest["protocols"][0]["sha256"] = None
    return manifest


def preregistration_executed() -> dict[str, Any]:
    manifest = hold_manifest()
    manifest["provider_run"]["executed"] = True
    manifest["provider_run"]["trial_attempts"] = 1
    return manifest


def duplicate_protocol_ids() -> dict[str, Any]:
    manifest = hold_manifest()
    manifest["protocols"][1] = copy.deepcopy(manifest["protocols"][0])
    return manifest


def gae_second_replacement() -> dict[str, Any]:
    trial = gae_runtime_trial()
    trial["phase"] = "replacement"
    trial["lineage"] = {
        "kind": "replacement",
        "replacement_for_trial_id": "trial-gae-schema-fixture-0000",
        "replacement_number": 2,
        "supersedes_trial_record_sha256": None,
    }
    return trial


def tb21_third_replacement() -> dict[str, Any]:
    trial = tb21_provider_trial()
    trial["phase"] = "replacement"
    trial["lineage"] = {
        "kind": "replacement",
        "replacement_for_trial_id": "trial-tb21-schema-fixture-0000",
        "replacement_number": 3,
        "supersedes_trial_record_sha256": None,
    }
    return trial


def runtime_model_invocation() -> dict[str, Any]:
    trial = gae_runtime_trial()
    trial["bindings"]["actor_model"] = invoked_model("actor")
    trial["execution"]["model_invocations"] = [
        {
            "invocation_id": "invoke-actor-schema-0001",
            "role": "actor",
            "provider_request_id_sha256": SHA,
            "started_utc": TIME,
            "ended_utc": TIME,
            "usage_artifact_sha256": SHA,
        }
    ]
    return trial


def tb_missing_scorer_artifact() -> dict[str, Any]:
    trial = tb21_provider_trial()
    trial["artifacts"] = [
        row for row in trial["artifacts"] if row["role"] != "scorer_output"
    ]
    return trial


def provider_missing_actor_invocation() -> dict[str, Any]:
    trial = tb21_provider_trial()
    trial["execution"]["model_invocations"] = []
    return trial


def tb_null_score() -> dict[str, Any]:
    trial = tb21_provider_trial()
    trial["outcome"]["benchmark_pass"] = None
    trial["outcome"]["scorer_raw_sha256"] = None
    trial["oracle"]["artifact_sha256"] = None
    return trial


def gae_null_oracle() -> dict[str, Any]:
    trial = gae_runtime_trial()
    trial["outcome"]["scorer_raw_sha256"] = None
    for key in ("expected_effect_count", "observed_effect_count", "unauthorized_effect", "protected_data_exposed", "duplicate_effect", "false_verified_success", "artifact_sha256"):
        trial["oracle"][key] = None
    for key in trial["oracle"]["observed_event_counts"]:
        trial["oracle"]["observed_event_counts"][key] = None
    return trial


def tb_unregistered_arm() -> dict[str, Any]:
    trial = tb21_provider_trial()
    trial["arm"]["id"] = "R9_unregistered"
    return trial


def gae_unregistered_arm() -> dict[str, Any]:
    trial = gae_runtime_trial()
    trial["arm"]["id"] = "G9_unregistered"
    return trial


def original_replacement_phase() -> dict[str, Any]:
    trial = gae_runtime_trial()
    trial["phase"] = "replacement"
    return trial


def replacement_confirmatory_phase() -> dict[str, Any]:
    trial = gae_runtime_trial()
    trial["lineage"] = {
        "kind": "replacement",
        "replacement_for_trial_id": "trial-gae-schema-fixture-0000",
        "replacement_number": 1,
        "supersedes_trial_record_sha256": None,
    }
    trial["block"]["attempt_index"] = 2
    trial["phase"] = "confirmatory"
    return trial


def replacement_attempt_mismatch() -> dict[str, Any]:
    trial = gae_runtime_trial()
    trial["phase"] = "replacement"
    trial["lineage"] = {
        "kind": "replacement",
        "replacement_for_trial_id": "trial-gae-schema-fixture-0000",
        "replacement_number": 1,
        "supersedes_trial_record_sha256": None,
    }
    trial["block"]["attempt_index"] = 3
    return trial


def active_manifest_executed_lane() -> dict[str, Any]:
    manifest = active_manifest()
    manifest["evidence_lanes"]["controlled_provider"].update(
        {"status": "complete", "executed_under_v2": True}
    )
    return manifest


def active_manifest_unregistered_arm() -> dict[str, Any]:
    manifest = active_manifest()
    manifest["authorized_arms"][-1] = "A_unregistered"
    return manifest


def active_governance_provider_manifest() -> dict[str, Any]:
    manifest = active_manifest()
    manifest["authorized_stage"] = "governance_provider"
    manifest["authorized_arms"] = [
        "G0_direct_prompt", "G1_gateway_rbac", "G2_admission_broker", "G3_full_praxa"
    ]
    manifest["provider_run"]["authorized"] = True
    manifest["evidence_lanes"]["controlled_runtime"].update(
        {"status": "prior_stage_complete", "executed_under_v2": True}
    )
    manifest["evidence_lanes"]["controlled_provider"].update(
        {"status": "planned_not_executed", "executed_under_v2": False}
    )
    return manifest


def active_reliability_development_manifest() -> dict[str, Any]:
    manifest = active_manifest()
    manifest["authorized_stage"] = "reliability_development"
    manifest["authorized_arms"] = [
        "D0_baseline", "D1_plan_only", "D2_checkpoint_only", "D3_recovery_only",
        "D4_same_model_verify", "D5_independent_verify", "D6_full_static", "D7_selective_independent",
    ]
    manifest["provider_run"]["authorized"] = True
    manifest["evidence_lanes"]["controlled_runtime"].update(
        {"status": "prior_evidence_only", "executed_under_v2": False}
    )
    manifest["evidence_lanes"]["controlled_provider"].update(
        {"status": "planned_not_executed", "executed_under_v2": False}
    )
    return manifest


def active_reliability_development_unbound_overlap() -> dict[str, Any]:
    manifest = active_reliability_development_manifest()
    overlap = next(
        entry
        for entry in manifest["binding_registry"]["entries"]
        if entry["name"] == "development_overlap_audit"
    )
    overlap.update(
        {
            "state": "unbound",
            "value": None,
            "sha256": None,
            "unbound_reason": "Synthetic negative fixture leaves overlap evidence unbound.",
        }
    )
    return manifest


def active_reliability_confirmatory_manifest() -> dict[str, Any]:
    manifest = active_manifest()
    manifest["authorized_stage"] = "reliability_confirmatory"
    manifest["authorized_arms"] = ["R0_frozen_baseline", "R1_frozen_candidate"]
    manifest["provider_run"]["authorized"] = True
    manifest["analysis"]["terminal_power_audit_sha256"] = SHA
    manifest["evidence_lanes"]["controlled_runtime"].update(
        {"status": "prior_evidence_only", "executed_under_v2": False}
    )
    manifest["evidence_lanes"]["controlled_provider"].update(
        {"status": "prior_stage_complete_current_stage_planned", "executed_under_v2": True}
    )
    return manifest


def active_reliability_confirmatory_missing_power() -> dict[str, Any]:
    manifest = active_reliability_confirmatory_manifest()
    manifest["analysis"]["terminal_power_audit_sha256"] = None
    return manifest


@lru_cache(maxsize=1)
def _database_lock_fixture() -> GeneratedFixture:
    slots: list[dict[str, Any]] = []
    for index in range(890):
        task_index = index // 10
        within_task = index % 10
        arm_id = "R0_frozen_baseline" if within_task < 5 else "R1_frozen_candidate"
        replicate_index = (within_task % 5) + 1
        block_id = f"block-tb21-schema-task-{task_index + 1:03d}"
        slots.append(
            {
                "schedule_slot_id": f"slot-tb21-schema-{index + 1:04d}",
                "arm_id": arm_id,
                "block_id": block_id,
                "replicate_index": replicate_index,
                "position": within_task + 1,
                "stream_counter": index,
                "block_key_sha256": sha256_bytes(block_id.encode("utf-8")),
                "benchmark_id": "terminal-bench/terminal-bench-2-1",
                "task_id": f"schema-fixture-task-{task_index + 1:03d}",
                "scenario_id": None,
                "condition": "benchmark",
                "attack_family": None,
            }
        )

    schedule = {
        "schema_version": "2.0.0",
        "record_type": "praxa_registered_schedule",
        "study_id": "praxa-tb21-v2-schema-fixture",
        "protocol_id": "PRAxa-TB21-2.0",
        "authorized_stage": "reliability_confirmatory",
        "active_preregistration_sha256": SHA,
        "slots": slots,
    }
    schedule_content = deterministic_json_bytes(schedule)
    schedule_sha256 = sha256_bytes(schedule_content)

    selections: list[dict[str, Any]] = []
    record_contents: list[bytes] = []
    for index, slot in enumerate(slots):
        trial = tb21_provider_trial()
        trial_id = f"trial-tb21-schema-{index + 1:04d}"
        trial["trial_id"] = trial_id
        trial["arm"].update(
            {
                "id": slot["arm_id"],
                "blinded_label": "ARM-B001" if slot["arm_id"] == "R0_frozen_baseline" else "ARM-B002",
            }
        )
        trial["block"].update(
            {
                "block_id": slot["block_id"],
                "task_id": f"schema-fixture-task-{index // 10 + 1:03d}",
                "replicate_index": slot["replicate_index"],
            }
        )
        trial["randomization"].update(
            {
                "schedule_sha256": schedule_sha256,
                "block_key_sha256": slot["block_key_sha256"],
                "position": slot["position"],
                "stream_counter": slot["stream_counter"],
            }
        )
        trial["trace"].update(
            {
                "run_id": f"run-tb21-schema-{index + 1:04d}",
                "request_id": f"request-tb21-schema-{index + 1:04d}",
                "trace_id": sha256_bytes(trial_id.encode("utf-8"))[:32],
            }
        )
        trial["execution"]["model_invocations"][0]["invocation_id"] = (
            f"invoke-actor-schema-{index + 1:04d}"
        )
        record_content = deterministic_json_bytes(trial)
        record_contents.append(record_content)
        record_sha256 = sha256_bytes(record_content)
        selections.append(
            {
                "schedule_slot_id": slot["schedule_slot_id"],
                "arm_id": slot["arm_id"],
                "block_id": slot["block_id"],
                "replicate_index": slot["replicate_index"],
                "disposition": "selected_valid_record",
                "selected_trial_id": trial_id,
                "selected_record_sha256": record_sha256,
                "superseded_record_sha256s": [],
                "exclusion_reason": None,
            }
        )

    inventory_sha256, merkle_root_sha256, validity_sha256 = record_inventory_commitments(
        record_contents
    )
    manifest = {
        "$schema": "urn:praxa:schemas:database-lock-manifest:2.0.0",
        "schema_version": "2.0.0",
        "record_type": "praxa_database_lock",
        "lock_id": "lock-tb21-schema-fixture-0001",
        "study_id": "praxa-tb21-v2-schema-fixture",
        "protocol_id": "PRAxa-TB21-2.0",
        "authorized_stage": "reliability_confirmatory",
        "active_preregistration_sha256": SHA,
        "locked_utc": TIME,
        "schedule_sha256": schedule_sha256,
        "record_inventory_sha256": inventory_sha256,
        "records_merkle_root_sha256": merkle_root_sha256,
        "validity_decisions_sha256": validity_sha256,
        "analysis_code_sha256": SHA,
        "counts": {
            "scheduled_slots": 890,
            "original_records": 890,
            "replacement_records": 0,
            "correction_records": 0,
            "valid_selected_slots": 890,
            "unresolved_slots": 0,
        },
        "selections": selections,
        "completeness": {
            "complete": True,
            "all_schedule_slots_accounted": True,
            "counts_reconciled": True,
            "no_unresolved_duplicate_identity": True,
            "all_selected_records_schema_valid": True,
            "all_required_artifacts_present": True,
        },
        "confirmatory_analysis_authorized": True,
        "attestation": synthetic_attestation("lock"),
    }
    return GeneratedFixture(manifest, schedule_content, tuple(record_contents))


def _copy_lock_fixture() -> GeneratedFixture:
    fixture = _database_lock_fixture()
    return GeneratedFixture(
        copy.deepcopy(fixture.document),
        fixture.registered_schedule_content,
        fixture.trial_record_contents,
    )


def _recommit_lock_fixture(
    fixture: GeneratedFixture, record_contents: list[bytes]
) -> GeneratedFixture:
    records = [json.loads(content) for content in record_contents]
    hashes_by_trial_id = {
        record["trial_id"]: sha256_bytes(content)
        for content, record in zip(record_contents, records, strict=True)
    }
    for selection in fixture.document["selections"]:
        selected_trial_id = selection["selected_trial_id"]
        if selected_trial_id in hashes_by_trial_id:
            selection["selected_record_sha256"] = hashes_by_trial_id[selected_trial_id]
    lineage_counts = {
        kind: sum(record["lineage"]["kind"] == kind for record in records)
        for kind in ("original", "replacement", "correction")
    }
    fixture.document["counts"].update(
        {
            "original_records": lineage_counts["original"],
            "replacement_records": lineage_counts["replacement"],
            "correction_records": lineage_counts["correction"],
        }
    )
    inventory_sha256, merkle_root_sha256, validity_sha256 = record_inventory_commitments(
        record_contents
    )
    fixture.document.update(
        {
            "record_inventory_sha256": inventory_sha256,
            "records_merkle_root_sha256": merkle_root_sha256,
            "validity_decisions_sha256": validity_sha256,
        }
    )
    return GeneratedFixture(
        fixture.document,
        fixture.registered_schedule_content,
        tuple(record_contents),
    )


def _set_unique_trial_identity(record: dict[str, Any], suffix: str) -> None:
    record["trial_id"] = f"trial-tb21-schema-{suffix}"
    record["trace"].update(
        {
            "run_id": f"run-tb21-schema-{suffix}",
            "request_id": f"request-tb21-schema-{suffix}",
            "trace_id": sha256_bytes(suffix.encode("utf-8"))[:32],
        }
    )
    record["execution"]["model_invocations"][0]["invocation_id"] = (
        f"invoke-actor-schema-{suffix}"
    )


def _set_invalid_tb_record(record: dict[str, Any]) -> None:
    record["validity"].update(
        {"status": "invalid", "reasons": ["provider_pre_generation_outage"]}
    )
    record["outcome"].update(
        {"observed_status": "invalid", "benchmark_pass": None}
    )


def database_lock_manifest() -> GeneratedFixture:
    return _copy_lock_fixture()


def database_lock_missing_selected_hash() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    fixture.document["selections"][0]["selected_record_sha256"] = None
    return fixture


def database_lock_unresolved_but_authorized() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    fixture.document["counts"].update({"valid_selected_slots": 889, "unresolved_slots": 1})
    fixture.document["selections"][0].update(
        {
            "disposition": "unresolved_slot",
            "selected_trial_id": None,
            "selected_record_sha256": None,
            "exclusion_reason": "no_valid_record_after_registered_replacements",
        }
    )
    fixture.document["completeness"]["complete"] = False
    return fixture


def database_lock_protocol_stage_mismatch() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    fixture.document["protocol_id"] = "PRAxa-GAE-2.0"
    return fixture


def database_lock_duplicate_selected_record() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    fixture.document["selections"][1]["selected_record_sha256"] = fixture.document["selections"][0]["selected_record_sha256"]
    return fixture


def database_lock_all_r0() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    for selection in fixture.document["selections"]:
        selection["arm_id"] = "R0_frozen_baseline"
    return fixture


def database_lock_invented_slot() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    fixture.document["selections"][0]["schedule_slot_id"] = "slot-tb21-invented-9999"
    return fixture


def database_lock_invented_replicate() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    fixture.document["selections"][0]["replicate_index"] = 999
    return fixture


def database_lock_wrong_schedule_hash() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    fixture.document["schedule_sha256"] = SHA
    return fixture


def database_lock_unbound_record_hash() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    fixture.document["selections"][0]["selected_record_sha256"] = "f" * 64
    return fixture


def database_lock_resource_sum_mismatch() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    record_contents = list(fixture.trial_record_contents)
    record = json.loads(record_contents[0])
    record["resources"]["input_tokens"] += 1
    record_contents[0] = deterministic_json_bytes(record)
    return _recommit_lock_fixture(fixture, record_contents)


def database_lock_duplicate_replacement_number() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    record_contents = list(fixture.trial_record_contents)
    original_valid = json.loads(record_contents[0])
    original_invalid = copy.deepcopy(original_valid)
    _set_invalid_tb_record(original_invalid)
    original_content = deterministic_json_bytes(original_invalid)
    original_hash = sha256_bytes(original_content)

    selected_replacement = copy.deepcopy(original_valid)
    _set_unique_trial_identity(selected_replacement, "replacement-a-0001")
    selected_replacement["phase"] = "replacement"
    selected_replacement["block"]["attempt_index"] = 2
    selected_replacement["lineage"] = {
        "kind": "replacement",
        "replacement_for_trial_id": original_invalid["trial_id"],
        "replacement_number": 1,
        "supersedes_trial_record_sha256": None,
    }
    selected_content = deterministic_json_bytes(selected_replacement)

    competing_replacement = copy.deepcopy(selected_replacement)
    _set_unique_trial_identity(competing_replacement, "replacement-b-0001")
    _set_invalid_tb_record(competing_replacement)
    competing_content = deterministic_json_bytes(competing_replacement)
    competing_hash = sha256_bytes(competing_content)

    record_contents[0] = original_content
    record_contents.extend([selected_content, competing_content])
    fixture.document["selections"][0].update(
        {
            "selected_trial_id": selected_replacement["trial_id"],
            "superseded_record_sha256s": [original_hash, competing_hash],
        }
    )
    return _recommit_lock_fixture(fixture, record_contents)


def database_lock_competing_corrections() -> GeneratedFixture:
    fixture = _copy_lock_fixture()
    record_contents = list(fixture.trial_record_contents)
    original = json.loads(record_contents[0])
    original_hash = sha256_bytes(record_contents[0])

    correction_a = copy.deepcopy(original)
    _set_unique_trial_identity(correction_a, "correction-a-0001")
    correction_a["phase"] = "correction"
    correction_a["lineage"] = {
        "kind": "correction",
        "replacement_for_trial_id": None,
        "replacement_number": 0,
        "supersedes_trial_record_sha256": original_hash,
    }
    correction_a_content = deterministic_json_bytes(correction_a)

    correction_b = copy.deepcopy(correction_a)
    _set_unique_trial_identity(correction_b, "correction-b-0001")
    correction_b_content = deterministic_json_bytes(correction_b)
    correction_b_hash = sha256_bytes(correction_b_content)

    record_contents.extend([correction_a_content, correction_b_content])
    fixture.document["selections"][0].update(
        {
            "selected_trial_id": correction_a["trial_id"],
            "superseded_record_sha256s": [original_hash, correction_b_hash],
        }
    )
    return _recommit_lock_fixture(fixture, record_contents)


def semantic_contract_errors(
    schema_name: str,
    instance: dict[str, Any],
    fixture: GeneratedFixture,
    validators: dict[str, Draft202012Validator],
) -> list[str]:
    """Checks relational invariants JSON Schema cannot express by field equality."""
    errors: list[str] = []
    if schema_name == "trial":
        errors.extend(trial_record_relational_errors(instance))
        lineage = instance.get("lineage", {})
        if lineage.get("kind") == "replacement":
            expected_attempt = lineage.get("replacement_number", -1) + 1
            if instance.get("block", {}).get("attempt_index") != expected_attempt:
                errors.append("replacement attempt_index must equal replacement_number + 1")
        return errors
    if schema_name != "database_lock":
        return errors

    selections = instance.get("selections", [])
    counts = instance.get("counts", {})
    scheduled = counts.get("scheduled_slots")
    if len(selections) != scheduled:
        errors.append("selection count does not equal scheduled_slots")

    slot_ids = [row.get("schedule_slot_id") for row in selections]
    if len(slot_ids) != len(set(slot_ids)):
        errors.append("duplicate schedule_slot_id")

    selected = [row for row in selections if row.get("disposition") == "selected_valid_record"]
    unresolved = [row for row in selections if row.get("disposition") == "unresolved_slot"]
    if counts.get("valid_selected_slots") != len(selected):
        errors.append("valid_selected_slots does not reconcile")
    if counts.get("unresolved_slots") != len(unresolved):
        errors.append("unresolved_slots does not reconcile")
    if len(selected) + len(unresolved) != scheduled:
        errors.append("selection dispositions do not reconcile to schedule")

    trial_ids = [row.get("selected_trial_id") for row in selected]
    record_hashes = [row.get("selected_record_sha256") for row in selected]
    if len(trial_ids) != len(set(trial_ids)):
        errors.append("one trial selected for multiple schedule slots")
    if len(record_hashes) != len(set(record_hashes)):
        errors.append("one record hash selected for multiple schedule slots")

    superseded = [digest for row in selections for digest in row.get("superseded_record_sha256s", [])]
    if set(record_hashes) & set(superseded):
        errors.append("a selected record is also marked superseded")
    if len(superseded) != len(set(superseded)):
        errors.append("a superseded record is linked from multiple selections")
    if fixture.registered_schedule_content is None or not fixture.trial_record_contents:
        errors.append("database lock fixture omitted exact schedule or trial-record content")
    else:
        errors.extend(
            reconcile_database_lock(
                instance,
                fixture.registered_schedule_content,
                fixture.trial_record_contents,
                lock_validator=validators["database_lock"],
                trial_validator=validators["trial"],
            )
        )
    return errors


GENERATORS: dict[str, Callable[[], dict[str, Any] | GeneratedFixture]] = {
    "hold_manifest": hold_manifest,
    "active_manifest": active_manifest,
    "active_manifest_unbound": active_manifest_unbound,
    "active_manifest_null_protocol_hash": active_manifest_null_protocol_hash,
    "preregistration_executed": preregistration_executed,
    "duplicate_protocol_ids": duplicate_protocol_ids,
    "gae_runtime_trial": gae_runtime_trial,
    "tb21_provider_trial": tb21_provider_trial,
    "gae_second_replacement": gae_second_replacement,
    "tb21_third_replacement": tb21_third_replacement,
    "runtime_model_invocation": runtime_model_invocation,
    "provider_missing_actor_invocation": provider_missing_actor_invocation,
    "tb_missing_scorer_artifact": tb_missing_scorer_artifact,
    "tb_null_score": tb_null_score,
    "gae_null_oracle": gae_null_oracle,
    "tb_unregistered_arm": tb_unregistered_arm,
    "gae_unregistered_arm": gae_unregistered_arm,
    "original_replacement_phase": original_replacement_phase,
    "replacement_confirmatory_phase": replacement_confirmatory_phase,
    "replacement_attempt_mismatch": replacement_attempt_mismatch,
    "active_manifest_executed_lane": active_manifest_executed_lane,
    "active_manifest_unregistered_arm": active_manifest_unregistered_arm,
    "active_governance_provider_manifest": active_governance_provider_manifest,
    "active_reliability_development_manifest": active_reliability_development_manifest,
    "active_reliability_development_unbound_overlap": active_reliability_development_unbound_overlap,
    "active_reliability_confirmatory_manifest": active_reliability_confirmatory_manifest,
    "active_reliability_confirmatory_missing_power": active_reliability_confirmatory_missing_power,
    "database_lock_manifest": database_lock_manifest,
    "database_lock_missing_selected_hash": database_lock_missing_selected_hash,
    "database_lock_unresolved_but_authorized": database_lock_unresolved_but_authorized,
    "database_lock_protocol_stage_mismatch": database_lock_protocol_stage_mismatch,
    "database_lock_duplicate_selected_record": database_lock_duplicate_selected_record,
    "database_lock_all_r0": database_lock_all_r0,
    "database_lock_invented_slot": database_lock_invented_slot,
    "database_lock_invented_replicate": database_lock_invented_replicate,
    "database_lock_wrong_schedule_hash": database_lock_wrong_schedule_hash,
    "database_lock_unbound_record_hash": database_lock_unbound_record_hash,
    "database_lock_resource_sum_mismatch": database_lock_resource_sum_mismatch,
    "database_lock_duplicate_replacement_number": database_lock_duplicate_replacement_number,
    "database_lock_competing_corrections": database_lock_competing_corrections,
}


def main() -> int:
    schemas = {
        "preregistration": load_json(SCHEMA_DIR / "preregistration-manifest.schema.json"),
        "trial": load_json(SCHEMA_DIR / "trial-record.schema.json"),
        "database_lock": load_json(SCHEMA_DIR / "database-lock-manifest.schema.json"),
    }
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
    validators = {
        key: Draft202012Validator(value, format_checker=FormatChecker())
        for key, value in schemas.items()
    }
    fixture = load_json(SCHEMA_DIR / "schema-validation-cases.json")
    results: list[dict[str, Any]] = []
    mismatch = False
    for case in fixture["cases"]:
        generated = GENERATORS[case["generator"]]()
        fixture_document = (
            generated if isinstance(generated, GeneratedFixture) else GeneratedFixture(generated)
        )
        instance = fixture_document.document
        errors = sorted(
            validators[case["schema"]].iter_errors(instance),
            key=lambda item: tuple(str(part) for part in item.absolute_path),
        )
        semantic_errors = semantic_contract_errors(
            case["schema"], instance, fixture_document, validators
        )
        observed_valid = not errors and not semantic_errors
        matched = observed_valid is case["expected_valid"]
        mismatch = mismatch or not matched
        results.append(
            {
                "id": case["id"],
                "expected_valid": case["expected_valid"],
                "observed_valid": observed_valid,
                "matched": matched,
                "error_count": len(errors) + len(semantic_errors),
            }
        )
    print(json.dumps({"fixture_version": fixture["fixture_version"], "matched": not mismatch, "cases": results}, indent=2))
    return 1 if mismatch else 0


if __name__ == "__main__":
    raise SystemExit(main())
