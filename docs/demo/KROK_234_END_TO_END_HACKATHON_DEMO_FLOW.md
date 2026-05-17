# KROK 234 End-to-End Hackathon Demo Flow

Run one command:

```bash
bin/agent-arena-run-hackathon-demo-check
```

Outputs:

- `runtime/demo/hackathon_demo_check_latest.json`
- `runtime/demo/hackathon_demo_check_report.md`

## What It Checks

- Backend `/health` and `/reviewer/status` through local FastAPI TestClient.
- Release trust gate artifact exists and says PASS.
- Reviewer evidence pack verifier passes.
- Keeta receipt qualifies as SDK-state payload-hash confirmation.
- Keeta public verifier report builds.
- Frontend build passes, or public static reviewer hub is recorded as fallback.
- Public GitHub Pages reviewer hub URL is recorded.

## Reviewer Commands

```bash
bin/agent-arena-run-api
curl http://127.0.0.1:8787/health
curl http://127.0.0.1:8787/reviewer/overview
bin/agent-arena-verify-reviewer-evidence-pack
python3 -m scripts.build_keeta_public_verifier_report
cd frontend && npm run build
```

## Limitations

- No live Keeta submit is required or performed.
- Explorer confirmation pending.
- Backend deployment is not required to pass; local-ready is acceptable.
- No mainnet, production settlement, or investment-performance claim is made.
