from __future__ import annotations

import ast
import importlib
import json
import socket
from pathlib import Path

from scripts.build_prediction_agent_public_profiles import build_agent_public_profiles
from scripts.build_prediction_tournament_proof_bundle import build_prediction_tournament_proof_bundle
from scripts.build_prediction_tournament_public_export import build_public_export
from scripts.run_prediction_tournament_demo import run_prediction_tournament_demo


BASE = Path('/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/agents')


def _setup_inputs() -> None:
    run_prediction_tournament_demo()
    build_prediction_tournament_proof_bundle()
    build_public_export()


def _load(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def test_all_agents_get_public_json_profile() -> None:
    _setup_inputs()
    payload = build_agent_public_profiles()
    aggregate = payload['aggregate']
    for profile in aggregate['profiles']:
        agent_id = profile['agent_id']
        p = BASE / f'{agent_id}_profile.json'
        assert p.exists()


def test_all_agents_get_public_markdown_profile() -> None:
    _setup_inputs()
    payload = build_agent_public_profiles()
    aggregate = payload['aggregate']
    for profile in aggregate['profiles']:
        agent_id = profile['agent_id']
        p = BASE / f'{agent_id}_profile.md'
        assert p.exists()
        assert agent_id in p.read_text(encoding='utf-8')


def test_aggregate_profiles_json_generated() -> None:
    _setup_inputs()
    payload = build_agent_public_profiles()
    p = Path(payload['paths']['aggregate_profiles_path'])
    assert p.exists()
    data = _load(p)
    assert data['schema_version'] == 'agent_arena.prediction_agent_public_profiles.v1'


def test_rank_score_accuracy_match_leaderboard_artifact() -> None:
    _setup_inputs()
    payload = build_agent_public_profiles()
    leaderboard = _load(Path('/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/prediction_tournament_leaderboard_demo.json'))
    by_agent = {row['agent_id']: row for row in leaderboard['cumulative_leaderboard']}
    for profile in payload['aggregate']['profiles']:
        src = by_agent[profile['agent_id']]
        assert profile['rank'] == src['rank']
        assert profile['cumulative_score'] == src['cumulative_score']
        assert profile['accuracy'] == src['cumulative_accuracy']


def test_proof_hashes_match_public_summary_proof_bundle() -> None:
    _setup_inputs()
    payload = build_agent_public_profiles()
    public_summary = _load(Path('/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/prediction_tournament_public_summary.json'))
    proof_bundle = _load(Path('/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/proofs/prediction_tournament_proof_bundle.json'))
    for profile in payload['aggregate']['profiles']:
        assert profile['proof_bundle_hash'] == proof_bundle['bundle_hash']
        assert profile['leaderboard_hash'] == public_summary['leaderboard_hash']


def test_no_internal_paths() -> None:
    _setup_inputs()
    payload = build_agent_public_profiles()
    texts = [json.dumps(payload['aggregate'])]
    for profile in payload['aggregate']['profiles']:
        texts.append((BASE / f"{profile['agent_id']}_profile.md").read_text(encoding='utf-8'))
    combined = '\n'.join(texts)
    assert '/Users/' not in combined
    assert 'artifacts/prediction_market/' not in combined


def test_no_private_secret_markers() -> None:
    _setup_inputs()
    payload = build_agent_public_profiles()
    combined = json.dumps(payload).lower()
    forbidden = ['anvianta_keeta_seed', 'private_key', 'secret_key', 'mnemonic', 'passphrase', 'wallet_seed']
    assert all(x not in combined for x in forbidden)


def test_deterministic_repeated_output() -> None:
    _setup_inputs()
    a = build_agent_public_profiles()
    ax = {
        'aggregate': json.dumps(a['aggregate'], sort_keys=True),
        'agent_files': {
            p.name: p.read_text(encoding='utf-8')
            for p in sorted(BASE.glob('*_profile.json'))
        },
        'md_files': {
            p.name: p.read_text(encoding='utf-8')
            for p in sorted(BASE.glob('*_profile.md'))
        },
    }
    b = build_agent_public_profiles()
    bx = {
        'aggregate': json.dumps(b['aggregate'], sort_keys=True),
        'agent_files': {
            p.name: p.read_text(encoding='utf-8')
            for p in sorted(BASE.glob('*_profile.json'))
        },
        'md_files': {
            p.name: p.read_text(encoding='utf-8')
            for p in sorted(BASE.glob('*_profile.md'))
        },
    }
    assert ax == bx


def test_no_keeta_imports_calls() -> None:
    targets = [
        Path('agent_arena/prediction_market/public_agent_profiles.py'),
        Path('scripts/build_prediction_agent_public_profiles.py'),
    ]
    imports = []
    for path in targets:
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
    assert not any('keeta' in name.lower() for name in imports)

    import agent_arena.prediction_market.public_agent_profiles as mod
    reloaded = importlib.reload(mod)
    assert callable(reloaded.build_prediction_agent_public_profiles)


def test_no_network_calls(monkeypatch) -> None:
    _setup_inputs()

    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError('network call attempted in agent public profile export')

    monkeypatch.setattr(socket, 'create_connection', _fail_network)
    payload = build_agent_public_profiles()
    assert payload['aggregate']['disclaimer'].startswith('Local deterministic simulation only')
