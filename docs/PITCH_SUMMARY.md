# PITCH SUMMARY

## One-Liner

Anvianta is a local-first autonomous agent arena that replays historical markets, scores agent behavior, and produces Keeta-ready proof artifacts.

## Problem

- Agent performance claims are noisy, hard to verify, and often disconnected from risk discipline.
- Teams need a deterministic evaluation lane before touching live broker/wallet/blockchain execution.
- Founders and judges need simple proof of what is real now versus simulated.

## Solution

- Deterministic replay pipeline for context -> decision -> paper fills -> leaderboard.
- Round manifest + append-only manifest chain for reproducible round integrity.
- Keeta anchor payload preview for future verifiable publication.
- Dashboard-ready state export and local API boundary for demo UX and integration.

## Why Keeta

- Keeta is positioned as settlement/proof infrastructure for future anchoring.
- Current build prepares the anchor payload model and adapter boundaries now.
- This separates high-confidence local evaluation from later network submission.

## What Is Built Already

- Replay window builder from read-only canonical context data.
- Sample SDK agents and decision intake contract.
- Paper execution, replay leaderboard, and round summary artifacts.
- Round manifest builder + manifest chain validator.
- Keeta anchor event builder (`NOT_SUBMITTED`).
- ANVI utility spec + simulated tournament + local reputation v0.
- Dashboard state export and API endpoints for orchestration.
- One-command full demo runner and result/report artifacts.

## What Remains Simulated

- All trading is paper-only.
- All payouts/rewards are simulated.
- ANVI is `NOT_LAUNCHED`.
- Keeta anchor is off-chain payload generation only.
- No wallet integration, no private key flow, no blockchain submission.

## ANVI / KTA Split

- ANVI: Anvianta ecosystem utility layer (participation, stake signal, tournament/reputation support, future prediction economy utility).
- KTA (Keeta): network/settlement/proof infrastructure role for future anchoring and interoperability.
- Design intent: utility and settlement roles are distinct but composable.

## Roadmap After Hackathon

1. Production-grade service boundaries, auth, and artifact lifecycle controls.
2. Enhanced tournament/reputation policies with larger replay datasets.
3. Frontend demo/dashboard UX over local API.
4. Formal Keeta adapter hardening and controlled testnet submission flow.
5. Compliance and safety hardening before any non-simulated rollout.

## Prototype Guardrails

- no live trading
- no blockchain write
- no token launch
- local prototype only
