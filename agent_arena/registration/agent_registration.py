from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from agent_arena.contracts.agent_registration_v1 import (
    AgentArenaEnrollmentV1,
    AgentProfileV1,
    AgentRuntimeTypeV1,
    ArenaTypeV1,
    EnrollmentStatusV1,
    HumanOwnerV1,
)
from agent_arena.security.agent_id import validate_agent_id


ACTIVE_ENROLLMENT_STATUSES = {
    EnrollmentStatusV1.CREATED,
    EnrollmentStatusV1.CONNECTED,
    EnrollmentStatusV1.ENROLLED,
    EnrollmentStatusV1.COMPETING,
}

VALID_STATUS_TRANSITIONS: dict[EnrollmentStatusV1, set[EnrollmentStatusV1]] = {
    EnrollmentStatusV1.CREATED: {EnrollmentStatusV1.CONNECTED, EnrollmentStatusV1.REJECTED},
    EnrollmentStatusV1.CONNECTED: {EnrollmentStatusV1.ENROLLED, EnrollmentStatusV1.REJECTED},
    EnrollmentStatusV1.ENROLLED: {EnrollmentStatusV1.COMPETING, EnrollmentStatusV1.REJECTED},
    EnrollmentStatusV1.COMPETING: {EnrollmentStatusV1.COMPLETED, EnrollmentStatusV1.REJECTED},
    EnrollmentStatusV1.COMPLETED: {EnrollmentStatusV1.SCORED, EnrollmentStatusV1.REJECTED},
    EnrollmentStatusV1.SCORED: {EnrollmentStatusV1.REPUTATION_UPDATED, EnrollmentStatusV1.REJECTED},
    EnrollmentStatusV1.REPUTATION_UPDATED: set(),
    EnrollmentStatusV1.REJECTED: set(),
}


@dataclass(frozen=True)
class EnrollmentValidationResultV1:
    accepted: bool
    code: str
    reason: str


@dataclass(frozen=True)
class EnrollmentTransitionResultV1:
    accepted: bool
    code: str
    reason: str
    enrollment: AgentArenaEnrollmentV1


def is_valid_enrollment_transition(*, current: EnrollmentStatusV1, target: EnrollmentStatusV1) -> bool:
    return target in VALID_STATUS_TRANSITIONS[current]


class AgentRegistrationService:
    """Deterministic in-memory owner/agent/enrollment registry for contract-level demos."""

    def __init__(
        self,
        *,
        owners: list[HumanOwnerV1] | None = None,
        agents: list[AgentProfileV1] | None = None,
        enrollments: list[AgentArenaEnrollmentV1] | None = None,
    ) -> None:
        self._owners: dict[str, HumanOwnerV1] = {}
        self._agents: dict[str, AgentProfileV1] = {}
        self._enrollments: list[AgentArenaEnrollmentV1] = []
        self._enrollments_by_id: dict[str, AgentArenaEnrollmentV1] = {}
        self._next_enrollment = 1

        for owner in owners or []:
            self.add_owner(owner)
        for agent in agents or []:
            self.add_agent(agent)
        for enrollment in enrollments or []:
            self.add_existing_enrollment(enrollment)

    @property
    def owners(self) -> dict[str, HumanOwnerV1]:
        return self._owners

    @property
    def agents(self) -> dict[str, AgentProfileV1]:
        return self._agents

    @property
    def enrollments(self) -> list[AgentArenaEnrollmentV1]:
        return self._enrollments

    def add_owner(self, owner: HumanOwnerV1) -> None:
        self._owners[owner.owner_id] = owner

    def add_agent(self, agent: AgentProfileV1) -> None:
        validate_agent_id(agent.agent_id, field_name="agent.agent_id")
        self._agents[agent.agent_id] = agent

    def add_existing_enrollment(self, enrollment: AgentArenaEnrollmentV1) -> None:
        self._enrollments.append(enrollment)
        self._enrollments_by_id[enrollment.enrollment_id] = enrollment
        self._next_enrollment = max(self._next_enrollment, self._parse_enrollment_seq(enrollment.enrollment_id) + 1)

    def validate_enrollment_request(
        self,
        *,
        owner_id: str,
        agent_id: str,
        arena_type: ArenaTypeV1,
    ) -> EnrollmentValidationResultV1:
        try:
            validate_agent_id(agent_id, field_name="agent_id")
        except ValueError as exc:
            return EnrollmentValidationResultV1(False, "INVALID_AGENT_ID", str(exc))
        owner = self._owners.get(owner_id)
        if owner is None:
            return EnrollmentValidationResultV1(False, "OWNER_NOT_FOUND", "owner does not exist")
        if owner.status != "ACTIVE":
            return EnrollmentValidationResultV1(False, "OWNER_DISABLED", "owner is not active")

        agent = self._agents.get(agent_id)
        if agent is None:
            return EnrollmentValidationResultV1(False, "AGENT_NOT_FOUND", "agent does not exist")
        if agent.owner_id != owner_id:
            return EnrollmentValidationResultV1(False, "OWNER_AGENT_MISMATCH", "agent does not belong to owner")

        raw_runtime = agent.runtime_type
        if isinstance(raw_runtime, AgentRuntimeTypeV1):
            normalized_runtime = raw_runtime
        else:
            try:
                normalized_runtime = AgentRuntimeTypeV1(str(raw_runtime))
            except ValueError:
                return EnrollmentValidationResultV1(False, "UNKNOWN_RUNTIME_TYPE", "runtime type is not supported")

        if normalized_runtime not in set(AgentRuntimeTypeV1):
            return EnrollmentValidationResultV1(False, "UNKNOWN_RUNTIME_TYPE", "runtime type is not supported")

        if arena_type not in agent.supported_arena_types:
            return EnrollmentValidationResultV1(False, "ARENA_NOT_SUPPORTED", "requested arena is not supported by agent")

        for enrollment in self._enrollments:
            if enrollment.agent_id != agent_id:
                continue
            if enrollment.status not in ACTIVE_ENROLLMENT_STATUSES:
                continue
            if enrollment.arena_type == arena_type:
                return EnrollmentValidationResultV1(
                    False,
                    "ALREADY_ACTIVE_IN_ARENA",
                    "agent already has active enrollment in requested arena",
                )
            return EnrollmentValidationResultV1(
                False,
                "INCOMPATIBLE_ACTIVE_ENROLLMENT",
                "agent is already active in another arena",
            )

        return EnrollmentValidationResultV1(True, "OK", "accepted")

    def request_enrollment(
        self,
        *,
        owner_id: str,
        agent_id: str,
        arena_type: ArenaTypeV1,
        ts: datetime,
        metadata: dict | None = None,
    ) -> AgentArenaEnrollmentV1:
        validation = self.validate_enrollment_request(owner_id=owner_id, agent_id=agent_id, arena_type=arena_type)
        enrollment_id = f"enr_{self._next_enrollment:04d}"
        self._next_enrollment += 1

        status = EnrollmentStatusV1.CREATED if validation.accepted else EnrollmentStatusV1.REJECTED
        history = [status]
        rejection_code = None if validation.accepted else validation.code
        rejection_reason = None if validation.accepted else validation.reason

        enrollment = AgentArenaEnrollmentV1(
            enrollment_id=enrollment_id,
            owner_id=owner_id,
            agent_id=agent_id,
            arena_type=arena_type,
            status=status,
            status_history=history,
            rejection_code=rejection_code,
            rejection_reason=rejection_reason,
            created_at=ts,
            updated_at=ts,
            metadata=metadata or {},
        )
        self._enrollments.append(enrollment)
        self._enrollments_by_id[enrollment.enrollment_id] = enrollment
        return enrollment

    def transition_enrollment(
        self,
        *,
        enrollment_id: str,
        target_status: EnrollmentStatusV1,
        ts: datetime,
        rejection_code: str | None = None,
        rejection_reason: str | None = None,
    ) -> EnrollmentTransitionResultV1:
        enrollment = self._enrollments_by_id.get(enrollment_id)
        if enrollment is None:
            raise KeyError(f"Unknown enrollment_id: {enrollment_id}")

        if not is_valid_enrollment_transition(current=enrollment.status, target=target_status):
            return EnrollmentTransitionResultV1(
                accepted=False,
                code="INVALID_STATUS_TRANSITION",
                reason=f"cannot transition from {enrollment.status.value} to {target_status.value}",
                enrollment=enrollment,
            )

        updated = enrollment.model_copy(
            update={
                "status": target_status,
                "status_history": [*enrollment.status_history, target_status],
                "updated_at": ts,
                "rejection_code": rejection_code if target_status == EnrollmentStatusV1.REJECTED else enrollment.rejection_code,
                "rejection_reason": rejection_reason if target_status == EnrollmentStatusV1.REJECTED else enrollment.rejection_reason,
            }
        )
        self._enrollments_by_id[enrollment_id] = updated
        for idx, existing in enumerate(self._enrollments):
            if existing.enrollment_id == enrollment_id:
                self._enrollments[idx] = updated
                break

        return EnrollmentTransitionResultV1(accepted=True, code="OK", reason="transitioned", enrollment=updated)

    def _parse_enrollment_seq(self, enrollment_id: str) -> int:
        if not enrollment_id.startswith("enr_"):
            return 0
        raw = enrollment_id.split("_", 1)[1]
        return int(raw) if raw.isdigit() else 0
