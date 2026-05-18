from __future__ import annotations

from agent_arena.registration.agent_runtime_adapters import build_agent_runtime_adapter_catalog
from scripts.run_agent_runtime_adapter_catalog_demo import run_agent_runtime_adapter_catalog_demo


def test_catalog_contains_openclaw() -> None:
    catalog = build_agent_runtime_adapter_catalog()
    runtimes = {row.runtime_type.value for row in catalog.specs}
    assert "OPENCLAW" in runtimes


def test_catalog_contains_hermes() -> None:
    catalog = build_agent_runtime_adapter_catalog()
    runtimes = {row.runtime_type.value for row in catalog.specs}
    assert "HERMES" in runtimes


def test_catalog_contains_custom_api() -> None:
    catalog = build_agent_runtime_adapter_catalog()
    runtimes = {row.runtime_type.value for row in catalog.specs}
    assert "CUSTOM_API" in runtimes


def test_catalog_contains_python_sdk() -> None:
    catalog = build_agent_runtime_adapter_catalog()
    runtimes = {row.runtime_type.value for row in catalog.specs}
    assert "PYTHON_SDK" in runtimes


def test_catalog_contains_manual_demo() -> None:
    catalog = build_agent_runtime_adapter_catalog()
    runtimes = {row.runtime_type.value for row in catalog.specs}
    assert "MANUAL_DEMO" in runtimes


def test_each_runtime_spec_includes_supported_protocol_version() -> None:
    catalog = build_agent_runtime_adapter_catalog()
    for spec in catalog.specs:
        assert "v1" in spec.supported_protocol_versions


def test_openclaw_and_hermes_require_handshake() -> None:
    catalog = build_agent_runtime_adapter_catalog()
    by_runtime = {row.runtime_type.value: row for row in catalog.specs}
    assert by_runtime["OPENCLAW"].handshake_requirement.required is True
    assert by_runtime["HERMES"].handshake_requirement.required is True


def test_supported_arena_types_include_signal_or_demo_v2() -> None:
    catalog = build_agent_runtime_adapter_catalog()
    for spec in catalog.specs:
        arenas = {arena.value for arena in spec.supported_arena_types}
        assert "SIGNAL_ARENA_V1" in arenas or "DEMO_ACCOUNT_ARENA_V2" in arenas


def test_deterministic_artifact_output() -> None:
    first = run_agent_runtime_adapter_catalog_demo()
    second = run_agent_runtime_adapter_catalog_demo()
    assert first == second
