# KROK 266 — Frontend Live API Deployment Update

Command:

```bash
bin/agent-arena-build-frontend-live-api-update
```

Artifacts:
- `runtime/frontend/frontend_live_api_update_latest.json`
- `runtime/frontend/frontend_live_api_update_report.md`

Frontend must only show `Live API` when backend is truly live; otherwise `Deployment-ready, backend not live` or static fallback.
