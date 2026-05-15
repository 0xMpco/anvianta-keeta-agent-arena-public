from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AnviTokenUtilitySpecV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.token_utility.v1"] = "agent_arena.token_utility.v1"
    token_symbol: Literal["ANVI"] = "ANVI"
    token_name: Literal["Anvianta"] = "Anvianta"
    status: Literal["NOT_LAUNCHED"] = "NOT_LAUNCHED"
    network: Literal["KEETA_NATIVE_FUTURE"] = "KEETA_NATIVE_FUTURE"
    kta_role: str
    anvi_role: str
    utility_categories: list[str]
    staking_policy: dict
    reputation_policy: dict
    tournament_policy: dict
    prediction_policy: dict
    reward_policy: dict
    token_sinks: list[str]
    token_sources: list[str]
    compliance_notes: list[str]
    disclaimers: list[str]
    generated_at: datetime

