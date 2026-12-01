"""Health check, policy document, model card and API documentation."""
from __future__ import annotations

from app import risk_policy


def test_health_check(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["database"] is True and body["risk_model"] is True
    assert body["risk_model_version"].startswith("setora-pd-")
    assert body["audit_chain"] == "not_configured" and body["simulated"] is True


def test_policy_document_is_public_and_complete(client):
    body = client.get("/api/meta/policy").json()
    assert [g["grade"] for g in body["grades"]] == risk_policy.GRADE_ORDER
    assert body["pricing"]["base_rate_bps"] == risk_policy.BASE_RATE_BPS
    assert body["loan_limits"]["terms_months"] == [36, 60]
    assert len(body["matching_rule"]) >= 5 and "simulated" in body["disclaimer"]
    assert "debt_consolidation" in body["loan_purposes"]


def test_model_card_reports_real_evaluation_numbers(client):
    body = client.get("/api/meta/model").json()
    assert body["dataset"]["rows"] > 100_000
    for metrics in (body["test_metrics"], body["baseline_test_metrics"]):
        assert {"roc_auc", "precision", "recall", "f1", "confusion_matrix"} <= set(metrics)
    assert body["limitations"]


def test_openapi_documentation_is_served(client):
    spec = client.get("/api/openapi.json").json()
    paths = spec["paths"]
    for path in ("/api/auth/register", "/api/borrower/applications", "/api/investor/marketplace",
                 "/api/matching/loans/{loan_id}/run", "/api/audit/events/{event_id}/verify", "/api/health"):
        assert path in paths
    assert client.get("/api/docs").status_code == 200


def test_unknown_route_uses_the_standard_error_shape(client):
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
