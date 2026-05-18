from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from agent_arena.contracts.agent_decision_submission_v1 import (
    AgentDecisionPayloadSummaryV1,
    AgentDecisionSubmissionRecordV1,
    AgentDecisionSubmissionRequestV1,
    AgentDecisionSubmissionResponseV1,
    AgentDecisionSubmissionStatusV1,
    AgentDecisionValidationErrorV1,
)
from agent_arena.contracts.agent_registration_v1 import AgentArenaEnrollmentV1, AgentProfileV1, ArenaTypeV1, EnrollmentStatusV1
from agent_arena.identity.exceptions import (
    AgentKeyOwnershipMismatchError,
    IdentityError,
    LegacyUnsignedExternalNotAllowedError,
    MalformedSignatureError,
    MissingSignatureError,
    RegistryKeyNotFoundError,
    SignatureVerificationError,
)
from agent_arena.identity.intake_verifier import verify_decision_intake_trust_boundary
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.security.agent_id import validate_agent_id
from agent_arena.sdk.signing import decision_payload_hash


SIGNAL_ARENA_V1_ALLOWED_ACTIONS = {"BUY", "SELL", "HOLD", "NO_TRADE"}
DEMO_ACCOUNT_ARENA_V2_ALLOWED_ACTIONS = {
    "OPEN_LONG",
    "OPEN_SHORT",
    "INCREASE",
    "REDUCE",
    "CLOSE",
    "HOLD",
    "SET_STOP_LOSS",
    "SET_TAKE_PROFIT",
}
SUPPORTED_PROTOCOL_VERSIONS = {"v1"}


@dataclass(frozen=True)
class AgentDecisionValidationResultV1:
    accepted: bool
    errors: list[AgentDecisionValidationErrorV1]
    payload_summary: AgentDecisionPayloadSummaryV1


def _allowed_actions(arena_type: ArenaTypeV1) -> set[str]:
    if arena_type == ArenaTypeV1.SIGNAL_ARENA_V1:
        return SIGNAL_ARENA_V1_ALLOWED_ACTIONS
    return DEMO_ACCOUNT_ARENA_V2_ALLOWED_ACTIONS


def _payload_summary(payload: dict[str, Any]) -> AgentDecisionPayloadSummaryV1:
    try:
        blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        size = len(blob.encode("utf-8"))
    except Exception:
        size = 0
    action = str(payload.get("action") or "")
    return AgentDecisionPayloadSummaryV1(
        action=action,
        payload_keys=sorted([str(k) for k in payload.keys()]),
        payload_size_bytes=size,
    )


def validate_agent_decision_submission(
    *,
    request: AgentDecisionSubmissionRequestV1,
    agents_by_id: dict[str, AgentProfileV1],
    enrollments_by_id: dict[str, AgentArenaEnrollmentV1],
) -> AgentDecisionValidationResultV1:
    errors: list[AgentDecisionValidationErrorV1] = []
    summary = _payload_summary(request.decision_payload)
    try:
        validate_agent_id(request.agent_id, field_name="agent_id")
    except ValueError as exc:
        errors.append(AgentDecisionValidationErrorV1(code="INVALID_AGENT_ID", message=str(exc), field="agent_id"))

    agent = agents_by_id.get(request.agent_id)
    if agent is None:
        errors.append(AgentDecisionValidationErrorV1(code="UNKNOWN_AGENT", message="agent_id is not registered", field="agent_id"))

    enrollment = enrollments_by_id.get(request.enrollment_id)
    if enrollment is None:
        errors.append(
            AgentDecisionValidationErrorV1(code="UNKNOWN_ENROLLMENT", message="enrollment_id is not found", field="enrollment_id")
        )
    else:
        if enrollment.agent_id != request.agent_id:
            errors.append(
                AgentDecisionValidationErrorV1(
                    code="ENROLLMENT_AGENT_MISMATCH",
                    message="enrollment does not belong to agent_id",
                    field="enrollment_id",
                )
            )
        if enrollment.arena_type != request.arena_type:
            errors.append(
                AgentDecisionValidationErrorV1(
                    code="ARENA_TYPE_MISMATCH",
                    message="arena_type does not match enrollment",
                    field="arena_type",
                )
            )
        if enrollment.status == EnrollmentStatusV1.REJECTED:
            errors.append(
                AgentDecisionValidationErrorV1(
                    code="ENROLLMENT_REJECTED",
                    message="cannot submit decisions to rejected enrollment",
                    field="enrollment_id",
                )
            )

    protocol = request.protocol_version.strip().lower()
    if protocol not in SUPPORTED_PROTOCOL_VERSIONS:
        errors.append(
            AgentDecisionValidationErrorV1(
                code="UNSUPPORTED_PROTOCOL_VERSION",
                message=f"unsupported protocol version: {request.protocol_version}",
                field="protocol_version",
            )
        )

    payload = request.decision_payload
    try:
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    except Exception as exc:
        errors.append(
            AgentDecisionValidationErrorV1(
                code="MALFORMED_PAYLOAD",
                message=f"decision_payload is not JSON-serializable: {exc}",
                field="decision_payload",
            )
        )

    action = str(payload.get("action") or "")
    if not action:
        errors.append(
            AgentDecisionValidationErrorV1(code="MISSING_ACTION", message="decision_payload.action is required", field="decision_payload.action")
        )
    elif action not in _allowed_actions(request.arena_type):
        errors.append(
            AgentDecisionValidationErrorV1(
                code="UNSUPPORTED_ACTION",
                message=f"unsupported action for {request.arena_type.value}: {action}",
                field="decision_payload.action",
            )
        )

    return AgentDecisionValidationResultV1(accepted=(len(errors) == 0), errors=errors, payload_summary=summary)


def _map_identity_error(exc: IdentityError) -> AgentDecisionValidationErrorV1:
    if isinstance(exc, LegacyUnsignedExternalNotAllowedError):
        return AgentDecisionValidationErrorV1(code="UNSIGNED_EXTERNAL_DECISION", message=str(exc), field="decision_payload.signing_algorithm")
    if isinstance(exc, RegistryKeyNotFoundError):
        return AgentDecisionValidationErrorV1(code="UNKNOWN_PUBLIC_KEY", message=str(exc), field="decision_payload.public_key_id")
    if isinstance(exc, MalformedSignatureError):
        return AgentDecisionValidationErrorV1(code="MALFORMED_SIGNATURE", message=str(exc), field="decision_payload.signature")
    if isinstance(exc, MissingSignatureError):
        return AgentDecisionValidationErrorV1(code="MISSING_SIGNATURE", message=str(exc), field="decision_payload.signature")
    if isinstance(exc, SignatureVerificationError):
        return AgentDecisionValidationErrorV1(code="INVALID_SIGNATURE", message=str(exc), field="decision_payload.signature")
    if isinstance(exc, AgentKeyOwnershipMismatchError):
        return AgentDecisionValidationErrorV1(code="PUBLIC_KEY_AGENT_MISMATCH", message=str(exc), field="decision_payload.public_key_id")
    return AgentDecisionValidationErrorV1(code="TRUST_BOUNDARY_REJECTED", message=str(exc), field="decision_payload")


def _verify_trust_boundary(
    *,
    request: AgentDecisionSubmissionRequestV1,
    registry: PublicKeyRegistry,
    allow_legacy_unsigned_demo_only: bool,
    external_mode: bool,
) -> list[AgentDecisionValidationErrorV1]:
    try:
        verification = verify_decision_intake_trust_boundary(
            decision_payload=request.decision_payload,
            registry=registry,
            allow_legacy_unsigned_demo_only=allow_legacy_unsigned_demo_only,
            external_mode=external_mode,
        )
    except IdentityError as exc:
        return [_map_identity_error(exc)]
    public_key_id = request.decision_payload.get("public_key_id")
    if isinstance(public_key_id, str) and public_key_id:
        key = registry.lookup(public_key_id)
        if key is not None and key.status != "active":
            return [
                AgentDecisionValidationErrorV1(
                    code="KEY_STATUS_REVOKED",
                    message=f"public_key_id status is not active: {public_key_id} ({key.status})",
                    field="decision_payload.public_key_id",
                )
            ]
    if external_mode and verification.verification_mode != "ed25519":
        return [
            AgentDecisionValidationErrorV1(
                code="UNSIGNED_EXTERNAL_DECISION",
                message="External intake requires ED25519 signed decisions.",
                field="decision_payload.signing_algorithm",
            )
        ]
    return []


def build_decision_submission_record(
    *,
    request: AgentDecisionSubmissionRequestV1,
    status: AgentDecisionSubmissionStatusV1,
    payload_summary: AgentDecisionPayloadSummaryV1,
    created_at: datetime,
) -> AgentDecisionSubmissionRecordV1:
    canonical = {
        "agent_id": request.agent_id,
        "arena_type": request.arena_type.value,
        "enrollment_id": request.enrollment_id,
        "decision_id": request.decision_id,
        "decision_timestamp": request.decision_timestamp.isoformat().replace("+00:00", "Z"),
        "decision_payload": request.decision_payload,
        "protocol_version": request.protocol_version.strip().lower(),
        "demo_session_ref": request.demo_session_ref,
        "status": status.value,
    }
    submission_hash = decision_payload_hash(canonical)
    digest = submission_hash.split(":", 1)[1]
    submission_record_id = f"decision_subm_{digest[:16]}"

    return AgentDecisionSubmissionRecordV1(
        submission_record_id=submission_record_id,
        submission_hash=submission_hash,
        status=status,
        agent_id=request.agent_id,
        arena_type=request.arena_type,
        enrollment_id=request.enrollment_id,
        decision_id=request.decision_id,
        decision_timestamp=request.decision_timestamp,
        protocol_version=request.protocol_version.strip().lower(),
        demo_session_ref=request.demo_session_ref,
        payload_summary=payload_summary,
        created_at=created_at,
    )


def submit_agent_decision(
    *,
    request: AgentDecisionSubmissionRequestV1,
    agents_by_id: dict[str, AgentProfileV1],
    enrollments_by_id: dict[str, AgentArenaEnrollmentV1],
    created_at: datetime | None = None,
    public_key_registry: PublicKeyRegistry | None = None,
    trust_boundary_external_mode: bool = False,
    allow_legacy_unsigned_demo_only: bool = True,
) -> AgentDecisionSubmissionResponseV1:
    ts = created_at or datetime.now(UTC).replace(microsecond=0)
    validation = validate_agent_decision_submission(
        request=request,
        agents_by_id=agents_by_id,
        enrollments_by_id=enrollments_by_id,
    )
    if public_key_registry is not None:
        validation.errors.extend(
            _verify_trust_boundary(
                request=request,
                registry=public_key_registry,
                allow_legacy_unsigned_demo_only=allow_legacy_unsigned_demo_only,
                external_mode=trust_boundary_external_mode,
            )
        )
        validation = AgentDecisionValidationResultV1(
            accepted=(len(validation.errors) == 0),
            errors=validation.errors,
            payload_summary=validation.payload_summary,
        )
    status = AgentDecisionSubmissionStatusV1.ACCEPTED if validation.accepted else AgentDecisionSubmissionStatusV1.REJECTED
    record = build_decision_submission_record(
        request=request,
        status=status,
        payload_summary=validation.payload_summary,
        created_at=ts,
    )
    next_action = (
        "Decision accepted for local intake only. Await future execution wiring."
        if validation.accepted
        else "Fix validation errors and resubmit decision payload."
    )
    return AgentDecisionSubmissionResponseV1(
        accepted=validation.accepted,
        status=status,
        record=record,
        validation_errors=validation.errors,
        next_recommended_action=next_action,
    )
