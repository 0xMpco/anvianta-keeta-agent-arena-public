# KROK 265 — Backend Live Deployment

Command:

```bash
bin/agent-arena-build-backend-live-deployment
```

Artifacts:
- `runtime/deployment/backend_live_deployment_latest.json`
- `runtime/deployment/backend_live_deployment_report.md`

If `ANVIANTA_PUBLIC_BACKEND_URL` is unset, status is `deployment_ready_not_live` (WARN), which is an honest non-live state.
