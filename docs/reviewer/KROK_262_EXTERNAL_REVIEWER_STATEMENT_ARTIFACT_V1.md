# KROK 262 — External Reviewer Statement Artifact v1

This artifact standardizes how an independent reviewer can record what they ran and observed.

## Builder Command

```bash
bin/agent-arena-build-external-reviewer-statement
```

## Outputs

- `runtime/reviewer/external_reviewer_statement_template_latest.json`
- `runtime/reviewer/external_reviewer_statement_template_latest.md`

## Default Safety Guardrails

- Statement defaults to `NOT_COMPLETED`.
- Statement defaults to unsigned.
- Reviewer name/org are blank.
- No fake reviewer identity or signature is inserted.
- `explorer_confirmed` defaults to `false`.

## Required Warning

> This template does not represent a completed third-party attestation unless signed by an actual external reviewer.

## Public Communication Boundary

Template generation is infrastructure-only and does not imply completed external review.
