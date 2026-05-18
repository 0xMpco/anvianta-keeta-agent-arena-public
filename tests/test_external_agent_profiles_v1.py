from __future__ import annotations

from datetime import UTC, datetime

import pytest

from agent_arena.contracts.external_runner_v1 import ExternalAgentProfile


def _make_profile(**overrides) -> dict:
    base = {
        "schema_version": "agent_arena.external_agent_profile.v1",
        "agent_id": "my_agent_v1",
        "agent_name": "My Agent",
        "author_name": "Alice",
        "strategy_type": "momentum",
        "version": "v1",
        "website": None,
        "github": None,
        "x_handle": None,
        "description": "A momentum-based prediction agent.",
        "registered_at": datetime(2026, 5, 11, 9, 0, 0, tzinfo=UTC),
    }
    base.update(overrides)
    return base


def test_valid_profile():
    profile = ExternalAgentProfile.model_validate(_make_profile())
    assert profile.agent_id == "my_agent_v1"
    assert profile.strategy_type == "momentum"


def test_optional_links_none():
    profile = ExternalAgentProfile.model_validate(_make_profile())
    assert profile.website is None
    assert profile.github is None
    assert profile.x_handle is None


def test_optional_links_set():
    profile = ExternalAgentProfile.model_validate(
        _make_profile(
            website="https://example.com",
            github="https://github.com/alice/agent",
            x_handle="@alice_agent",
        )
    )
    assert profile.website == "https://example.com"
    assert profile.x_handle == "@alice_agent"


def test_missing_required_field_raises():
    data = _make_profile()
    del data["agent_id"]
    with pytest.raises(Exception):
        ExternalAgentProfile.model_validate(data)


def test_extra_field_forbidden():
    data = _make_profile()
    data["secret"] = "leaked"
    with pytest.raises(Exception):
        ExternalAgentProfile.model_validate(data)


def test_agent_id_min_length():
    data = _make_profile(agent_id="ab")  # too short
    with pytest.raises(Exception):
        ExternalAgentProfile.model_validate(data)


def test_agent_id_max_length():
    data = _make_profile(agent_id="x" * 129)
    with pytest.raises(Exception):
        ExternalAgentProfile.model_validate(data)


def test_description_min_length():
    data = _make_profile(description="")
    with pytest.raises(Exception):
        ExternalAgentProfile.model_validate(data)


def test_schema_version_correct():
    profile = ExternalAgentProfile.model_validate(_make_profile())
    assert profile.schema_version == "agent_arena.external_agent_profile.v1"
