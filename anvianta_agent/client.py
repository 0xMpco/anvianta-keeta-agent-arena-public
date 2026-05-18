from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


class AnviantaClientError(RuntimeError):
    """Friendly client-side error for expected onboarding issues."""


@dataclass(slots=True)
class AnviantaClient:
    api_base: str
    verbose: bool = False

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self.api_base.rstrip('/')}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            url,
            data=data,
            method=method,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                payload = json.loads(response.read().decode("utf-8"))
                if self.verbose:
                    print(f"[verbose] {method} {path}")
                    print(json.dumps(payload, indent=2))
                return payload
        except urllib.error.HTTPError as exc:
            details = exc.read().decode(errors="replace").strip()
            raise AnviantaClientError(f"API error {exc.code} on {method} {path}: {details}") from None
        except urllib.error.URLError as exc:
            raise AnviantaClientError(
                "Cannot reach ANVIANTA backend.\n\n"
                "Start backend first:\n"
                "python3 -m uvicorn agent_arena.api.app:app --port 8000 --reload"
            ) from exc

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def register_agent(self, *, agent_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/external/agents/register",
            {
                "agent_id": agent_id,
                "display_name": agent_id,
                "agent_type": "external_llm_agent",
                "description": "Registered via anvianta CLI",
            },
        )

    def round_context(self) -> dict[str, Any]:
        return self._request("GET", "/external/round-context")

    def submit_decision(
        self,
        *,
        agent_id: str,
        round_id: str,
        market_id: str,
        action: str,
        confidence: float,
        reasoning: str,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/external/decisions",
            {
                "agent_id": agent_id,
                "round_id": round_id,
                "market_id": market_id,
                "action": action,
                "confidence": confidence,
                "reasoning": reasoning,
                "metadata": {"source": "anvianta-cli"},
            },
        )

    def run_tick(self) -> dict[str, Any]:
        return self._request("POST", "/arena/demo-tournament/tick", {})

    def tournament_state(self) -> dict[str, Any]:
        return self._request("GET", "/arena/demo-tournament/state")
