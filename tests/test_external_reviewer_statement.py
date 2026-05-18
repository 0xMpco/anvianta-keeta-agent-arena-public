from __future__ import annotations

from scripts.build_external_reviewer_statement import REQUIRED_WARNING, build_template


def test_template_defaults_are_honest() -> None:
    payload = build_template()
    assert payload["statement_status"] == "NOT_COMPLETED"
    assert payload["signed"] is False
    assert payload["reviewer"]["name"] == ""
    assert payload["optional_signature"]["reviewer_signature"] == ""
    assert payload["review_scope"]["explorer_confirmed"] is False
    assert payload["attestation_warning"] == REQUIRED_WARNING
