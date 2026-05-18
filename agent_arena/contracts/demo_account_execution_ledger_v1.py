from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


DemoAccountExecutionLedgerSourceV1 = Literal["local_demo", "api", "demo_script"]


class DemoAccountExecutionLedgerEntryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_execution_ledger_entry.v1"] = (
        "agent_arena.demo_account_execution_ledger_entry.v1"
    )
    ledger_entry_id: str = Field(min_length=3, max_length=128)
    sequence_number: int = Field(ge=1)
    created_at: datetime
    agent_id: str = Field(min_length=3, max_length=128)
    enrollment_id: str = Field(min_length=3, max_length=128)
    arena_type: str = Field(min_length=3, max_length=128)
    decision_id: str = Field(min_length=3, max_length=128)
    execution_status: str = Field(min_length=3, max_length=128)
    execution_result_hash: str = Field(min_length=8, max_length=200)
    route_result_hash: str | None = Field(default=None, max_length=200)
    before_snapshot_hash: str | None = Field(default=None, max_length=200)
    after_snapshot_hash: str | None = Field(default=None, max_length=200)
    previous_entry_hash: str | None = Field(default=None, max_length=200)
    entry_hash: str = Field(min_length=8, max_length=200)
    source: DemoAccountExecutionLedgerSourceV1
    rejection_reason: str | None = Field(default=None, max_length=1000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DemoAccountExecutionLedgerManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_execution_ledger_manifest.v1"] = (
        "agent_arena.demo_account_execution_ledger_manifest.v1"
    )
    generated_at: datetime
    ledger_path: str
    entry_count: int = Field(ge=0)
    first_entry_hash: str | None = Field(default=None, max_length=200)
    last_entry_hash: str | None = Field(default=None, max_length=200)
    chain_hash: str | None = Field(default=None, max_length=200)
    ledger_file_hash: str | None = Field(default=None, max_length=200)
    status_counts: dict[str, int] = Field(default_factory=dict)
    source_counts: dict[str, int] = Field(default_factory=dict)
    chain_ok: bool
    validation_errors: list[str] = Field(default_factory=list)
    manifest_hash: str = Field(min_length=8, max_length=200)


class DemoAccountExecutionLedgerWriteResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_execution_ledger_write_result.v1"] = (
        "agent_arena.demo_account_execution_ledger_write_result.v1"
    )
    appended: bool = True
    ledger_path: str
    ledger_entry: DemoAccountExecutionLedgerEntryV1
    entry_count: int = Field(ge=1)
    ledger_file_hash: str = Field(min_length=8, max_length=200)


class DemoAccountExecutionLedgerValidationResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_execution_ledger_validation_result.v1"] = (
        "agent_arena.demo_account_execution_ledger_validation_result.v1"
    )
    ledger_path: str
    entry_count: int = Field(ge=0)
    first_entry_hash: str | None = Field(default=None, max_length=200)
    last_entry_hash: str | None = Field(default=None, max_length=200)
    chain_ok: bool
    errors: list[str] = Field(default_factory=list)
    ledger_file_hash: str | None = Field(default=None, max_length=200)
    chain_hash: str | None = Field(default=None, max_length=200)
