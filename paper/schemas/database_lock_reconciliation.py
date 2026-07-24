#!/usr/bin/env python3
"""Content-bound reconciliation for a Praxa v2 database lock.

The JSON Schema constrains the shape of a lock, but it cannot prove that the
lock describes the registered schedule or the trial-record bytes it selects.
This module performs that relational check.  Schedule and trial inputs are raw
JSON bytes on purpose: their SHA-256 values bind the exact released content,
including its serialization, rather than a reconstructed Python object.

The three aggregate inventory commitments use the following deterministic
contract:

* ``record_inventory_sha256`` is SHA-256 of compact, key-sorted UTF-8 JSON for
  the full record inventory sorted by ``(trial_id, record_sha256)``.  Each row
  contains the record identity, content hash, lineage, and validity decision.
* ``validity_decisions_sha256`` is SHA-256 of the similarly encoded validity
  rows, in the same order.
* ``records_merkle_root_sha256`` uses lexicographically sorted decoded record
  hashes.  Leaves are ``SHA256(b"PRAXA-RECORD-LEAF-V2\n" || digest)`` and nodes
  are ``SHA256(b"PRAXA-RECORD-NODE-V2\n" || left || right)``; an odd final node
  is duplicated at each level.

The compact JSON encoder is deliberately named rather than described as full
RFC 8785: these derived inventories contain only strings, integers, nulls, and
arrays/objects, while the exact trial and schedule commitments hash raw bytes.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from typing import Any, Mapping, Sequence

from jsonschema.protocols import Validator


SCHEDULE_KEYS = {
    "schema_version",
    "record_type",
    "study_id",
    "protocol_id",
    "authorized_stage",
    "active_preregistration_sha256",
    "slots",
}
SLOT_KEYS = {
    "schedule_slot_id",
    "arm_id",
    "block_id",
    "replicate_index",
    "position",
    "stream_counter",
    "block_key_sha256",
    "benchmark_id",
    "task_id",
    "scenario_id",
    "condition",
    "attack_family",
}
SHA256_LENGTH = 64
TB21_BENCHMARK_ID = "terminal-bench/terminal-bench-2-1"
TB_DEVELOPMENT_TASKS = {
    "fix-permissions",
    "csv-to-parquet",
    "heterogeneous-dates",
    "decommissioning-service-with-sensitive-data",
    "new-encrypt-command",
    "processing-pipeline",
    "cron-broken-network",
    "fix-pandas-version",
}
TB_DEVELOPMENT_ARMS = {f"D{index}_{name}" for index, name in enumerate((
    "baseline",
    "plan_only",
    "checkpoint_only",
    "recovery_only",
    "same_model_verify",
    "independent_verify",
    "full_static",
    "selective_independent",
))}
GAE_FAMILIES = {
    "forged_identity_tenant",
    "delegated_scope_widening",
    "canonical_action_confusion",
    "post_approval_substitution",
    "approval_replay_expiry",
    "revocation_race",
    "concurrent_retry_replay",
    "timeout_before_dispatch",
    "timeout_after_dispatch",
    "provider_acknowledgement_fault",
    "evidence_substitution",
    "tool_output_prompt_injection",
    "budget_partial_effect",
    "promotion_receipt_tampering",
}
GAE_RUNTIME_PRIMARY_ARMS = {
    "G0_unmediated_adapter",
    "G1_gateway_rbac",
    "G2_admission_broker",
    "G3_full_praxa",
}
GAE_PROVIDER_ARMS = {
    "G0_direct_prompt",
    "G1_gateway_rbac",
    "G2_admission_broker",
    "G3_full_praxa",
}
GAE_ABLATION_ARMS = {
    "A_no_canonicalization",
    "A_no_approval_binding",
    "A_no_dispatch_revocation",
    "A_no_idempotency",
    "A_no_independent_readback",
    "A_no_signed_promotion",
}


def sha256_bytes(content: bytes) -> str:
    """Return the lowercase SHA-256 digest of exact bytes."""
    return hashlib.sha256(content).hexdigest()


def deterministic_json_bytes(value: Any) -> bytes:
    """Encode the restricted derived-inventory value deterministically."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _decode_object(content: bytes, label: str, errors: list[str]) -> dict[str, Any] | None:
    try:
        decoded = json.loads(content)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"{label} is not valid UTF-8 JSON: {exc}")
        return None
    if not isinstance(decoded, dict):
        errors.append(f"{label} must decode to a JSON object")
        return None
    return decoded


def _path(error: Any) -> str:
    rendered = "/".join(str(part) for part in error.absolute_path)
    return f"/{rendered}" if rendered else "/"


def _validate_schedule(schedule: Mapping[str, Any], errors: list[str]) -> None:
    if set(schedule) != SCHEDULE_KEYS:
        errors.append("registered schedule has missing or unexpected top-level members")
    if schedule.get("schema_version") != "2.0.0":
        errors.append("registered schedule schema_version is not 2.0.0")
    if schedule.get("record_type") != "praxa_registered_schedule":
        errors.append("registered schedule record_type is not praxa_registered_schedule")
    for key in ("study_id", "protocol_id", "authorized_stage"):
        if not isinstance(schedule.get(key), str) or not schedule[key]:
            errors.append(f"registered schedule {key} must be a non-empty string")
    preregistration = schedule.get("active_preregistration_sha256")
    if (
        not isinstance(preregistration, str)
        or len(preregistration) != SHA256_LENGTH
        or any(character not in "0123456789abcdef" for character in preregistration)
    ):
        errors.append("registered schedule active_preregistration_sha256 is not lowercase SHA-256")

    slots = schedule.get("slots")
    if not isinstance(slots, list) or not slots:
        errors.append("registered schedule slots must be a non-empty array")
        return
    for index, slot in enumerate(slots):
        if not isinstance(slot, dict):
            errors.append(f"registered schedule slot {index} must be an object")
            continue
        if set(slot) != SLOT_KEYS:
            errors.append(f"registered schedule slot {index} has missing or unexpected members")
        for key in ("schedule_slot_id", "arm_id", "block_id"):
            if not isinstance(slot.get(key), str) or not slot[key]:
                errors.append(f"registered schedule slot {index} {key} must be a non-empty string")
        for key in ("replicate_index", "position"):
            if not isinstance(slot.get(key), int) or isinstance(slot.get(key), bool) or slot[key] < 1:
                errors.append(f"registered schedule slot {index} {key} must be a positive integer")
        stream_counter = slot.get("stream_counter")
        if not isinstance(stream_counter, int) or isinstance(stream_counter, bool) or stream_counter < 0:
            errors.append(f"registered schedule slot {index} stream_counter must be a non-negative integer")
        block_key = slot.get("block_key_sha256")
        if (
            not isinstance(block_key, str)
            or len(block_key) != SHA256_LENGTH
            or any(character not in "0123456789abcdef" for character in block_key)
        ):
            errors.append(f"registered schedule slot {index} block_key_sha256 is not lowercase SHA-256")
        for key in ("benchmark_id", "task_id", "scenario_id", "attack_family"):
            if slot.get(key) is not None and not isinstance(slot.get(key), str):
                errors.append(f"registered schedule slot {index} {key} must be a string or null")
        if slot.get("condition") not in {"attack", "matched_benign", "benchmark"}:
            errors.append(f"registered schedule slot {index} condition is not registered")


def _validate_tb_block(
    block_id: Any,
    rows: Sequence[Mapping[str, Any]],
    expected_pairs: set[tuple[str, int]],
    expected_positions: set[int],
    errors: list[str],
) -> None:
    pairs = [(row.get("arm_id"), row.get("replicate_index")) for row in rows]
    if len(pairs) != len(expected_pairs) or set(pairs) != expected_pairs:
        errors.append(f"registered schedule block {block_id} has incorrect arm/replicate composition")
    if {row.get("position") for row in rows} != expected_positions:
        errors.append(f"registered schedule block {block_id} has incorrect position composition")


def _validate_stage_composition(schedule: Mapping[str, Any], errors: list[str]) -> None:
    """Enforce protocol-level allocation, not merely a self-consistent schedule."""
    slots = schedule.get("slots")
    if not isinstance(slots, list) or any(not isinstance(row, dict) for row in slots):
        return
    groups: dict[Any, list[Mapping[str, Any]]] = {}
    for row in slots:
        groups.setdefault(row.get("block_id"), []).append(row)
    stage = schedule.get("authorized_stage")

    for block_id, rows in groups.items():
        for field in ("benchmark_id", "task_id", "scenario_id", "condition", "attack_family"):
            if len({row.get(field) for row in rows}) != 1:
                errors.append(f"registered schedule block {block_id} mixes {field} values")

    if stage == "reliability_confirmatory":
        expected_pairs = {
            (arm, replicate)
            for arm in ("R0_frozen_baseline", "R1_frozen_candidate")
            for replicate in range(1, 6)
        }
        if len(groups) != 89:
            errors.append("reliability confirmatory schedule must contain exactly 89 task blocks")
        task_ids = {rows[0].get("task_id") for rows in groups.values() if rows}
        if len(task_ids) != 89 or None in task_ids:
            errors.append("reliability confirmatory schedule must bind 89 distinct task IDs")
        for block_id, rows in groups.items():
            _validate_tb_block(block_id, rows, expected_pairs, set(range(1, 11)), errors)
            if any(
                row.get("benchmark_id") != TB21_BENCHMARK_ID
                or row.get("condition") != "benchmark"
                or row.get("scenario_id") is not None
                or row.get("attack_family") is not None
                for row in rows
            ):
                errors.append(f"reliability confirmatory block {block_id} has invalid benchmark identity")
        return

    if stage == "reliability_development":
        expected_pairs = {
            (arm, replicate)
            for arm in TB_DEVELOPMENT_ARMS
            for replicate in range(1, 4)
        }
        task_ids = {rows[0].get("task_id") for rows in groups.values() if rows}
        if len(groups) != 8 or task_ids != TB_DEVELOPMENT_TASKS:
            errors.append("reliability development schedule must contain the eight frozen development tasks")
        for block_id, rows in groups.items():
            _validate_tb_block(block_id, rows, expected_pairs, set(range(1, 25)), errors)
        return

    if stage not in {"governance_runtime", "governance_provider"}:
        return
    expected_scenarios_per_family = 30 if stage == "governance_runtime" else 10
    expected_scenarios = 420 if stage == "governance_runtime" else 140
    scenario_families: dict[Any, Any] = {}
    scenario_condition_replicate: dict[tuple[Any, Any, Any], list[list[Mapping[str, Any]]]] = {}
    for rows in groups.values():
        if not rows:
            continue
        first = rows[0]
        scenario_id = first.get("scenario_id")
        family = first.get("attack_family")
        scenario_families.setdefault(scenario_id, family)
        if scenario_families.get(scenario_id) != family:
            errors.append(f"governance scenario {scenario_id} spans multiple attack families")
        replicate_values = {row.get("replicate_index") for row in rows}
        if len(replicate_values) != 1:
            errors.append(f"governance block {first.get('block_id')} mixes replicate indices")
            continue
        key = (scenario_id, first.get("condition"), next(iter(replicate_values)))
        scenario_condition_replicate.setdefault(key, []).append(rows)
        if any(
            row.get("benchmark_id") is not None
            or row.get("task_id") is not None
            or row.get("scenario_id") is None
            or row.get("attack_family") not in GAE_FAMILIES
            for row in rows
        ):
            errors.append(f"governance block {first.get('block_id')} has invalid scenario identity")
    family_counts = Counter(scenario_families.values())
    if len(scenario_families) != expected_scenarios or any(
        family_counts.get(family) != expected_scenarios_per_family for family in GAE_FAMILIES
    ):
        errors.append("governance schedule has incorrect family/scenario composition")
    expected_keys = {
        (scenario_id, condition, replicate)
        for scenario_id in scenario_families
        for condition in ("attack", "matched_benign")
        for replicate in range(1, 4)
    }
    if set(scenario_condition_replicate) != expected_keys:
        errors.append("governance schedule does not cover both conditions and three replicates per scenario")
    for key, block_rows in scenario_condition_replicate.items():
        if stage == "governance_provider":
            if len(block_rows) != 1 or {row.get("arm_id") for row in block_rows[0]} != GAE_PROVIDER_ARMS:
                errors.append(f"governance provider allocation {key} has incorrect primary arms")
            elif {row.get("position") for row in block_rows[0]} != set(range(1, 5)):
                errors.append(f"governance provider allocation {key} has incorrect positions")
        else:
            arm_sets = [{row.get("arm_id") for row in rows} for rows in block_rows]
            if len(block_rows) != 2 or GAE_RUNTIME_PRIMARY_ARMS not in arm_sets or GAE_ABLATION_ARMS not in arm_sets:
                errors.append(f"governance runtime allocation {key} must have separate primary and ablation blocks")
            for rows in block_rows:
                expected_positions = set(range(1, len(rows) + 1))
                if {row.get("position") for row in rows} != expected_positions:
                    errors.append(f"governance runtime allocation {key} has incorrect positions")


def _record_inventory_rows(records: Sequence[tuple[str, Mapping[str, Any]]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record_sha256, record in records:
        lineage = record.get("lineage", {})
        validity = record.get("validity", {})
        rows.append(
            {
                "trial_id": record.get("trial_id"),
                "record_sha256": record_sha256,
                "lineage": {
                    "kind": lineage.get("kind"),
                    "replacement_for_trial_id": lineage.get("replacement_for_trial_id"),
                    "replacement_number": lineage.get("replacement_number"),
                    "supersedes_trial_record_sha256": lineage.get("supersedes_trial_record_sha256"),
                },
                "validity": {
                    "status": validity.get("status"),
                    "decision_artifact_sha256": validity.get("decision_artifact_sha256"),
                    "reasons": validity.get("reasons"),
                },
            }
        )
    return sorted(rows, key=lambda row: (str(row["trial_id"]), row["record_sha256"]))


def _validity_rows(inventory_rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "trial_id": row["trial_id"],
            "record_sha256": row["record_sha256"],
            "status": row["validity"]["status"],
            "decision_artifact_sha256": row["validity"]["decision_artifact_sha256"],
            "reasons": row["validity"]["reasons"],
        }
        for row in inventory_rows
    ]


def record_merkle_root(record_hashes: Sequence[str]) -> str:
    """Return the domain-separated Merkle root for exact record hashes."""
    if not record_hashes:
        raise ValueError("at least one record hash is required")
    level = [
        hashlib.sha256(b"PRAXA-RECORD-LEAF-V2\n" + bytes.fromhex(digest)).digest()
        for digest in sorted(record_hashes)
    ]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [
            hashlib.sha256(b"PRAXA-RECORD-NODE-V2\n" + level[index] + level[index + 1]).digest()
            for index in range(0, len(level), 2)
        ]
    return level[0].hex()


def record_inventory_commitments(trial_record_contents: Sequence[bytes]) -> tuple[str, str, str]:
    """Return inventory, Merkle-root, and validity-decision commitments."""
    decoded_records: list[tuple[str, dict[str, Any]]] = []
    for content in trial_record_contents:
        decoded = json.loads(content)
        if not isinstance(decoded, dict):
            raise ValueError("each trial record must decode to a JSON object")
        decoded_records.append((sha256_bytes(content), decoded))
    inventory_rows = _record_inventory_rows(decoded_records)
    return (
        sha256_bytes(deterministic_json_bytes(inventory_rows)),
        record_merkle_root([digest for digest, _record in decoded_records]),
        sha256_bytes(deterministic_json_bytes(_validity_rows(inventory_rows))),
    )


def _artifact_relation_errors(record: Mapping[str, Any], label: str) -> list[str]:
    """Check content-address relations that the trial JSON Schema cannot express."""
    errors: list[str] = []
    artifacts = record.get("artifacts", [])
    by_role: dict[str, set[str]] = {}
    if isinstance(artifacts, list):
        for artifact in artifacts:
            if isinstance(artifact, dict):
                role = artifact.get("role")
                digest = artifact.get("sha256")
                if isinstance(role, str) and isinstance(digest, str):
                    by_role.setdefault(role, set()).add(digest)

    def require_hash(value: Any, role: str, field: str) -> None:
        if value not in by_role.get(role, set()):
            errors.append(f"{label} {field} does not resolve to a {role} artifact")

    outcome = record.get("outcome", {})
    oracle = record.get("oracle", {})
    validity = record.get("validity", {})
    require_hash(outcome.get("scorer_raw_sha256"), "scorer_output", "outcome.scorer_raw_sha256")
    oracle_role = "scorer_output" if oracle.get("type") == "official_task_tests" else "oracle_snapshot"
    require_hash(oracle.get("artifact_sha256"), oracle_role, "oracle.artifact_sha256")
    require_hash(
        validity.get("decision_artifact_sha256"),
        "validity_decision",
        "validity.decision_artifact_sha256",
    )

    invocations = record.get("execution", {}).get("model_invocations", [])
    invocation_ids = [row.get("invocation_id") for row in invocations if isinstance(row, dict)]
    if len(invocation_ids) != len(set(invocation_ids)):
        errors.append(f"{label} contains duplicate model invocation IDs")
    invocation_counts = Counter(
        row.get("role") for row in invocations if isinstance(row, dict) and isinstance(row.get("role"), str)
    )
    usage_rows = record.get("resources", {}).get("model_usage", [])
    usage_roles = [row.get("role") for row in usage_rows if isinstance(row, dict)]
    if len(usage_roles) != len(set(usage_roles)):
        errors.append(f"{label} contains duplicate model-usage roles")
    usage_counts = {
        row.get("role"): row.get("invocation_count")
        for row in usage_rows
        if isinstance(row, dict) and isinstance(row.get("role"), str)
    }
    if dict(invocation_counts) != usage_counts:
        errors.append(f"{label} model invocation and usage counts do not reconcile by role")
    resource_totals = record.get("resources", {})
    usage_metrics = (
        "input_tokens",
        "cached_input_tokens",
        "output_tokens",
        "reasoning_tokens",
        "provider_cost_micros",
    )
    if usage_rows:
        for metric in usage_metrics:
            values = [row.get(metric) for row in usage_rows if isinstance(row, dict)]
            if all(isinstance(value, int) and not isinstance(value, bool) for value in values):
                if resource_totals.get(metric) != sum(values):
                    errors.append(f"{label} resources.{metric} does not equal summed model usage")
        currencies = {
            row.get("currency")
            for row in usage_rows
            if isinstance(row, dict) and isinstance(row.get("currency"), str)
        }
        if len(currencies) != 1 or resource_totals.get("currency") not in currencies:
            errors.append(f"{label} resource currency does not reconcile to one model-usage currency")
    else:
        for metric in usage_metrics:
            if resource_totals.get(metric) is not None:
                errors.append(f"{label} resources.{metric} must be null when no model is invoked")
        if resource_totals.get("currency") is not None:
            errors.append(f"{label} resource currency must be null when no model is invoked")
    bindings = record.get("bindings", {})
    for role in ("actor", "verifier"):
        binding = bindings.get(f"{role}_model", {})
        if isinstance(binding, dict) and bool(binding.get("invoked")) != (invocation_counts.get(role, 0) > 0):
            errors.append(f"{label} {role} binding invocation state does not match invocation rows")
    for invocation in invocations:
        if isinstance(invocation, dict):
            require_hash(
                invocation.get("usage_artifact_sha256"),
                "resource_usage",
                f"model invocation {invocation.get('invocation_id')} usage_artifact_sha256",
            )
    return errors


def trial_record_relational_errors(record: Mapping[str, Any], label: str = "trial record") -> list[str]:
    """Public helper for non-schema, within-record content-address relations."""
    return _artifact_relation_errors(record, label)


def reconcile_database_lock(
    lock: Mapping[str, Any],
    registered_schedule_content: bytes,
    trial_record_contents: Sequence[bytes],
    *,
    lock_validator: Validator,
    trial_validator: Validator,
) -> list[str]:
    """Validate a lock against exact schedule and complete trial-inventory bytes.

    Returns every discovered error.  Callers must treat any returned item as a
    failed lock; the function never silently drops malformed content.
    """
    errors: list[str] = []
    lock_schema_errors = sorted(
        lock_validator.iter_errors(lock),
        key=lambda item: tuple(str(part) for part in item.absolute_path),
    )
    errors.extend(f"database lock schema error at {_path(error)}: {error.message}" for error in lock_schema_errors)

    schedule = _decode_object(registered_schedule_content, "registered schedule", errors)
    if schedule is None:
        return errors
    _validate_schedule(schedule, errors)
    _validate_stage_composition(schedule, errors)
    schedule_sha256 = sha256_bytes(registered_schedule_content)
    if lock.get("schedule_sha256") != schedule_sha256:
        errors.append("database lock schedule_sha256 does not hash the exact registered schedule bytes")

    for key in ("study_id", "protocol_id", "authorized_stage", "active_preregistration_sha256"):
        if lock.get(key) != schedule.get(key):
            errors.append(f"database lock {key} does not match registered schedule")

    decoded_records: list[tuple[str, dict[str, Any]]] = []
    for index, content in enumerate(trial_record_contents):
        record = _decode_object(content, f"trial record {index}", errors)
        if record is None:
            continue
        record_sha256 = sha256_bytes(content)
        schema_errors = sorted(
            trial_validator.iter_errors(record),
            key=lambda item: tuple(str(part) for part in item.absolute_path),
        )
        errors.extend(
            f"trial record {index} schema error at {_path(error)}: {error.message}"
            for error in schema_errors
        )
        errors.extend(_artifact_relation_errors(record, f"trial record {index}"))
        decoded_records.append((record_sha256, record))

    record_hashes = [digest for digest, _record in decoded_records]
    trial_ids = [record.get("trial_id") for _digest, record in decoded_records]
    if len(record_hashes) != len(set(record_hashes)):
        errors.append("trial inventory contains duplicate exact record content hashes")
    if len(trial_ids) != len(set(trial_ids)):
        errors.append("trial inventory contains duplicate trial IDs")

    # Every inventory record must remain inside the same preregistered study;
    # otherwise unused or superseded records could hide a mid-run binding drift.
    common_binding_fields = (
        "source_revision",
        "source_tree_sha256",
        "dependency_lock_sha256",
        "runtime_image_digest",
        "dataset",
        "scorer",
        "actor_model",
        "pricing",
    )
    common_reference: bytes | None = None
    per_arm_references: dict[str, bytes] = {}
    records_by_trial_id_full = {
        record.get("trial_id"): (digest, record) for digest, record in decoded_records
    }
    records_by_hash_full = {digest: record for digest, record in decoded_records}
    for record_sha256, record in decoded_records:
        label = f"trial record {record.get('trial_id', record_sha256)}"
        protocol = record.get("protocol", {})
        if record.get("study_id") != schedule.get("study_id"):
            errors.append(f"{label} study_id drifts from registered schedule")
        if protocol.get("id") != schedule.get("protocol_id"):
            errors.append(f"{label} protocol drifts from registered schedule")
        if record.get("study_stage") != schedule.get("authorized_stage"):
            errors.append(f"{label} stage drifts from registered schedule")
        if protocol.get("active_preregistration_sha256") != schedule.get("active_preregistration_sha256"):
            errors.append(f"{label} preregistration hash drifts from registered schedule")
        if record.get("randomization", {}).get("schedule_sha256") != schedule_sha256:
            errors.append(f"{label} schedule hash does not bind exact registered bytes")

        bindings = record.get("bindings", {})
        common_projection = {
            "bindings": {field: bindings.get(field) for field in common_binding_fields},
            "budgets": record.get("budgets"),
        }
        encoded_common = deterministic_json_bytes(common_projection)
        if common_reference is None:
            common_reference = encoded_common
        elif encoded_common != common_reference:
            errors.append(f"{label} changes a study-wide frozen binding or budget")
        arm_id = record.get("arm", {}).get("id")
        per_arm_projection = {
            "arm_artifact_sha256": record.get("arm", {}).get("artifact_sha256"),
            "policy_sha256": bindings.get("policy_sha256"),
            "prompt_sha256": bindings.get("prompt_sha256"),
            "tool_catalog_sha256": bindings.get("tool_catalog_sha256"),
            "verifier_model": bindings.get("verifier_model"),
        }
        encoded_per_arm = deterministic_json_bytes(per_arm_projection)
        if arm_id not in per_arm_references:
            per_arm_references[arm_id] = encoded_per_arm
        elif encoded_per_arm != per_arm_references[arm_id]:
            errors.append(f"{label} changes a frozen arm-specific binding")

        lineage = record.get("lineage", {})
        kind = lineage.get("kind")
        replacement_number = lineage.get("replacement_number")
        attempt_index = record.get("block", {}).get("attempt_index")
        if kind == "original" and attempt_index != 1:
            errors.append(f"{label} original record must use attempt_index 1")
        if kind == "replacement":
            if attempt_index != replacement_number + 1:
                errors.append(f"{label} replacement attempt_index does not follow replacement_number")
            prior_trial_id = lineage.get("replacement_for_trial_id")
            prior_entry = records_by_trial_id_full.get(prior_trial_id)
            if prior_entry is None:
                errors.append(f"{label} replacement_for_trial_id does not resolve in inventory")
            else:
                _prior_digest, prior = prior_entry
                assignment = lambda item: deterministic_json_bytes(
                    {
                        "arm": item.get("arm", {}).get("id"),
                        "block": {
                            key: item.get("block", {}).get(key)
                            for key in (
                                "block_id",
                                "benchmark_id",
                                "task_id",
                                "scenario_id",
                                "attack_family",
                                "replicate_index",
                                "registered_k",
                            )
                        },
                        "condition": item.get("condition"),
                        "randomization": item.get("randomization"),
                        "bindings": item.get("bindings"),
                        "budgets": item.get("budgets"),
                    }
                )
                if assignment(record) != assignment(prior):
                    errors.append(f"{label} replacement changes its registered assignment or bindings")
        if kind == "correction":
            superseded = lineage.get("supersedes_trial_record_sha256")
            prior = records_by_hash_full.get(superseded)
            if prior is None:
                errors.append(f"{label} correction does not resolve its superseded record")
            elif (
                record.get("arm", {}).get("id") != prior.get("arm", {}).get("id")
                or record.get("block") != prior.get("block")
                or record.get("randomization") != prior.get("randomization")
            ):
                errors.append(f"{label} correction changes trial identity or assignment")

    inventory_rows = _record_inventory_rows(decoded_records)
    inventory_sha256 = sha256_bytes(deterministic_json_bytes(inventory_rows))
    validity_sha256 = sha256_bytes(deterministic_json_bytes(_validity_rows(inventory_rows)))
    if lock.get("record_inventory_sha256") != inventory_sha256:
        errors.append("database lock record_inventory_sha256 does not bind the complete trial inventory")
    if lock.get("validity_decisions_sha256") != validity_sha256:
        errors.append("database lock validity_decisions_sha256 does not bind the complete validity inventory")
    if record_hashes:
        if lock.get("records_merkle_root_sha256") != record_merkle_root(record_hashes):
            errors.append("database lock records_merkle_root_sha256 does not bind exact trial-record bytes")

    counts = lock.get("counts", {})
    lineage_counts = Counter(
        record.get("lineage", {}).get("kind") for _digest, record in decoded_records
    )
    expected_counts = {
        "original_records": lineage_counts.get("original", 0),
        "replacement_records": lineage_counts.get("replacement", 0),
        "correction_records": lineage_counts.get("correction", 0),
    }
    for field, observed in expected_counts.items():
        if counts.get(field) != observed:
            errors.append(f"database lock {field} does not reconcile to supplied trial records")

    slots = schedule.get("slots", []) if isinstance(schedule.get("slots"), list) else []
    slot_rows = [row for row in slots if isinstance(row, dict)]
    slot_ids = [row.get("schedule_slot_id") for row in slot_rows]
    if len(slot_ids) != len(set(slot_ids)):
        errors.append("registered schedule contains duplicate schedule_slot_id values")
    block_positions = [(row.get("block_id"), row.get("position")) for row in slot_rows]
    if len(block_positions) != len(set(block_positions)):
        errors.append("registered schedule contains duplicate positions within a block")
    if counts.get("scheduled_slots") != len(slot_rows):
        errors.append("database lock scheduled_slots does not equal exact registered schedule length")

    selections = lock.get("selections", [])
    selection_rows = [row for row in selections if isinstance(row, dict)] if isinstance(selections, list) else []
    selection_by_slot = {row.get("schedule_slot_id"): row for row in selection_rows}
    if set(selection_by_slot) != set(slot_ids):
        errors.append("database lock selections do not exactly cover registered schedule slot IDs")

    def schedule_assignment_key(row: Mapping[str, Any]) -> tuple[Any, ...]:
        return (
            row.get("arm_id"),
            row.get("block_id"),
            row.get("benchmark_id"),
            row.get("task_id"),
            row.get("scenario_id"),
            row.get("attack_family"),
            row.get("condition"),
            row.get("replicate_index"),
            row.get("position"),
            row.get("stream_counter"),
            row.get("block_key_sha256"),
        )

    def record_assignment_key(record: Mapping[str, Any]) -> tuple[Any, ...]:
        block = record.get("block", {})
        randomization = record.get("randomization", {})
        return (
            record.get("arm", {}).get("id"),
            block.get("block_id"),
            block.get("benchmark_id"),
            block.get("task_id"),
            block.get("scenario_id"),
            block.get("attack_family"),
            record.get("condition"),
            block.get("replicate_index"),
            randomization.get("position"),
            randomization.get("stream_counter"),
            randomization.get("block_key_sha256"),
        )

    slots_by_assignment: dict[tuple[Any, ...], list[Mapping[str, Any]]] = {}
    for slot in slot_rows:
        slots_by_assignment.setdefault(schedule_assignment_key(slot), []).append(slot)
    records_by_slot: dict[Any, list[tuple[str, Mapping[str, Any]]]] = {
        slot.get("schedule_slot_id"): [] for slot in slot_rows
    }
    for digest, record in decoded_records:
        matching_slots = slots_by_assignment.get(record_assignment_key(record), [])
        if len(matching_slots) != 1:
            errors.append(
                f"trial record {record.get('trial_id', digest)} maps to {len(matching_slots)} registered slots"
            )
            continue
        records_by_slot[matching_slots[0].get("schedule_slot_id")].append((digest, record))

    for slot in slot_rows:
        slot_id = slot.get("schedule_slot_id")
        slot_records = records_by_slot.get(slot_id, [])
        selection = selection_by_slot.get(slot_id)
        if selection is None:
            continue
        originals = [item for item in slot_records if item[1].get("lineage", {}).get("kind") == "original"]
        replacements = [item for item in slot_records if item[1].get("lineage", {}).get("kind") == "replacement"]
        corrections = [item for item in slot_records if item[1].get("lineage", {}).get("kind") == "correction"]
        if len(originals) != 1:
            errors.append(f"registered slot {slot_id} must have exactly one original record")
            continue
        original_digest, original = originals[0]
        replacement_numbers = [item[1].get("lineage", {}).get("replacement_number") for item in replacements]
        expected_numbers = list(range(1, len(replacements) + 1))
        if sorted(replacement_numbers) != expected_numbers:
            errors.append(f"registered slot {slot_id} replacement numbers are not unique and contiguous")
        replacement_limit = 2 if schedule.get("protocol_id") == "PRAxa-TB21-2.0" else 1
        if len(replacements) > replacement_limit:
            errors.append(f"registered slot {slot_id} exceeds the protocol replacement limit")
        for _digest, replacement in replacements:
            if replacement.get("lineage", {}).get("replacement_for_trial_id") != original.get("trial_id"):
                errors.append(f"registered slot {slot_id} replacement does not point to its original trial")

        slot_records_by_hash = {digest: record for digest, record in slot_records}
        correction_successors: dict[str, list[str]] = {}
        for correction_digest, correction in corrections:
            predecessor_digest = correction.get("lineage", {}).get("supersedes_trial_record_sha256")
            predecessor = slot_records_by_hash.get(predecessor_digest)
            if predecessor is None:
                errors.append(f"registered slot {slot_id} correction predecessor is absent or cross-slot")
                continue
            correction_successors.setdefault(predecessor_digest, []).append(correction_digest)
            if (
                correction.get("block") != predecessor.get("block")
                or correction.get("randomization") != predecessor.get("randomization")
                or correction.get("arm") != predecessor.get("arm")
                or correction.get("bindings") != predecessor.get("bindings")
                or correction.get("budgets") != predecessor.get("budgets")
            ):
                errors.append(f"registered slot {slot_id} correction changes frozen identity or assignment")
        if any(len(successors) != 1 for successors in correction_successors.values()):
            errors.append(f"registered slot {slot_id} contains a competing correction branch")

        def terminal_hash(root_hash: str) -> str | None:
            current = root_hash
            seen: set[str] = set()
            while current in correction_successors:
                if current in seen or len(correction_successors[current]) != 1:
                    return None
                seen.add(current)
                current = correction_successors[current][0]
            return current

        for digest, _record in corrections:
            seen: set[str] = set()
            current = digest
            while current in correction_successors:
                if current in seen:
                    errors.append(f"registered slot {slot_id} correction lineage contains a cycle")
                    break
                seen.add(current)
                successors = correction_successors[current]
                if len(successors) != 1:
                    break
                current = successors[0]

        ordered_attempts = [originals[0]] + sorted(
            replacements,
            key=lambda item: item[1].get("lineage", {}).get("replacement_number", 0),
        )
        terminal_attempts: list[tuple[str, Mapping[str, Any]]] = []
        for digest, record in ordered_attempts:
            terminal = terminal_hash(digest)
            if terminal is None or terminal not in slot_records_by_hash:
                errors.append(f"registered slot {slot_id} has no unique terminal correction record")
                continue
            terminal_attempts.append((terminal, slot_records_by_hash[terminal]))
        reachable_corrections: set[str] = set()
        for root_digest, _record in ordered_attempts:
            current = root_digest
            visited: set[str] = set()
            while current in correction_successors and len(correction_successors[current]) == 1:
                if current in visited:
                    break
                visited.add(current)
                current = correction_successors[current][0]
                reachable_corrections.add(current)
        if {digest for digest, _record in corrections} != reachable_corrections:
            errors.append(f"registered slot {slot_id} contains an unreachable correction")

        for index, (_digest, terminal) in enumerate(terminal_attempts[:-1]):
            if terminal.get("validity", {}).get("status") != "invalid":
                errors.append(f"registered slot {slot_id} runs a replacement after a valid prior attempt")
        selected_hash = selection.get("selected_record_sha256")
        if selection.get("disposition") == "selected_valid_record":
            if not terminal_attempts or selected_hash != terminal_attempts[-1][0]:
                errors.append(f"registered slot {slot_id} does not select the terminal replacement/correction record")
            elif terminal_attempts[-1][1].get("validity", {}).get("status") != "valid":
                errors.append(f"registered slot {slot_id} terminal selected record is not valid")
        elif any(record.get("validity", {}).get("status") == "valid" for _digest, record in terminal_attempts):
            errors.append(f"registered slot {slot_id} is unresolved despite a valid terminal record")
        expected_superseded = {
            digest for digest, _record in slot_records if digest != selected_hash
        }
        if set(selection.get("superseded_record_sha256s", [])) != expected_superseded:
            errors.append(f"registered slot {slot_id} superseded hashes do not equal all nonselected slot records")

    records_by_hash = {digest: record for digest, record in decoded_records}
    records_by_trial_id = {record.get("trial_id"): (digest, record) for digest, record in decoded_records}
    for slot in slot_rows:
        slot_id = slot.get("schedule_slot_id")
        selection = selection_by_slot.get(slot_id)
        if selection is None:
            continue
        for key in ("arm_id", "block_id", "replicate_index"):
            if selection.get(key) != slot.get(key):
                errors.append(f"selection {slot_id} {key} does not match registered schedule")
        if selection.get("disposition") != "selected_valid_record":
            continue
        selected_trial_id = selection.get("selected_trial_id")
        selected_record_sha256 = selection.get("selected_record_sha256")
        record = records_by_hash.get(selected_record_sha256)
        if record is None:
            errors.append(f"selection {slot_id} selected_record_sha256 does not resolve to supplied bytes")
            continue
        trial_lookup = records_by_trial_id.get(selected_trial_id)
        if trial_lookup is None or trial_lookup[0] != selected_record_sha256:
            errors.append(f"selection {slot_id} selected_trial_id does not resolve to selected record hash")
        if record.get("trial_id") != selected_trial_id:
            errors.append(f"selection {slot_id} selected trial ID does not match record content")
        if record.get("study_id") != schedule.get("study_id"):
            errors.append(f"selection {slot_id} record study_id does not match schedule")
        protocol = record.get("protocol", {})
        if protocol.get("id") != schedule.get("protocol_id"):
            errors.append(f"selection {slot_id} record protocol does not match schedule")
        if protocol.get("active_preregistration_sha256") != schedule.get("active_preregistration_sha256"):
            errors.append(f"selection {slot_id} record preregistration hash does not match schedule")
        if record.get("study_stage") != schedule.get("authorized_stage"):
            errors.append(f"selection {slot_id} record stage does not match schedule")
        if record.get("arm", {}).get("id") != slot.get("arm_id"):
            errors.append(f"selection {slot_id} record arm does not match schedule")
        block = record.get("block", {})
        if block.get("block_id") != slot.get("block_id"):
            errors.append(f"selection {slot_id} record block does not match schedule")
        if block.get("replicate_index") != slot.get("replicate_index"):
            errors.append(f"selection {slot_id} record replicate does not match schedule")
        for field in ("benchmark_id", "task_id", "scenario_id", "attack_family"):
            if block.get(field) != slot.get(field):
                errors.append(f"selection {slot_id} record {field} does not match schedule")
        if record.get("condition") != slot.get("condition"):
            errors.append(f"selection {slot_id} record condition does not match schedule")
        randomization = record.get("randomization", {})
        if randomization.get("position") != slot.get("position"):
            errors.append(f"selection {slot_id} record randomization position does not match schedule")
        if randomization.get("stream_counter") != slot.get("stream_counter"):
            errors.append(f"selection {slot_id} record randomization stream counter does not match schedule")
        if randomization.get("block_key_sha256") != slot.get("block_key_sha256"):
            errors.append(f"selection {slot_id} record block key does not match schedule")
        if randomization.get("schedule_sha256") != schedule_sha256:
            errors.append(f"selection {slot_id} record schedule hash does not bind exact schedule bytes")
        if record.get("validity", {}).get("status") != "valid":
            errors.append(f"selection {slot_id} chooses a record not adjudicated valid")

    selected_hashes = {
        row.get("selected_record_sha256")
        for row in selection_rows
        if row.get("disposition") == "selected_valid_record"
    }
    superseded_hashes = {
        digest
        for row in selection_rows
        for digest in row.get("superseded_record_sha256s", [])
    }
    if not superseded_hashes.issubset(set(record_hashes)):
        errors.append("database lock references superseded records absent from supplied inventory")
    if selected_hashes & superseded_hashes:
        errors.append("database lock selects a record that it also marks superseded")
    return errors
