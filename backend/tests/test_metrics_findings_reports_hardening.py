"""
Regression tests for the input-validation and error-handling fixes in the
metrics, findings and reports API (feature/metrics-reports-api). Each test
pins one behaviour that used to be wrong:

- unknown model ids returned an empty list instead of a 404
- an unknown finding assignee surfaced as a 500 from the FK constraint
- reopening a resolved finding kept its old resolved_at
- NaN/Infinity metric inputs were accepted and stored
- a whitespace-only threshold rationale passed the "required" check
- model names with markup or non-ASCII text broke the audit-package PDF
"""
import io
import json
import math
import uuid

from pypdf import PdfReader


def post_raw_json(client, method, url, payload, headers):
    """httpx refuses to encode NaN/Infinity, but a Python scoring script
    using json.dumps() sends them as bare NaN / Infinity tokens, and the
    server's JSON parser accepts those. Send the body exactly that way."""
    return client.request(
        method, url, content=json.dumps(payload),
        headers={**headers, "Content-Type": "application/json"},
    )


def register_model(client, owner, name="Hardening Test Model"):
    r = client.post(
        "/api/models",
        json={"name": name, "purpose": "test purpose", "methodology": "test methodology"},
        headers=owner["headers"],
    )
    assert r.status_code == 201, r.text
    return r.json()


# --- 404s for unknown models -------------------------------------------------

def test_list_endpoints_return_404_for_unknown_model(client, make_user):
    owner = make_user(["model_owner"])
    missing = uuid.uuid4()
    for path in (
        f"/api/models/{missing}/findings",
        f"/api/models/{missing}/metrics",
        f"/api/models/{missing}/drift-thresholds",
    ):
        r = client.get(path, headers=owner["headers"])
        assert r.status_code == 404, path
        assert r.json()["detail"] == "Model not found"


def test_list_endpoints_still_return_empty_list_for_real_model(client, make_user):
    owner = make_user(["model_owner"])
    model = register_model(client, owner)
    for suffix in ("findings", "metrics", "drift-thresholds"):
        r = client.get(f"/api/models/{model['id']}/{suffix}", headers=owner["headers"])
        assert r.status_code == 200, suffix
        assert r.json() == []


# --- findings ----------------------------------------------------------------

def test_finding_with_unknown_assignee_is_422_not_500(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner)

    r = client.post(
        f"/api/models/{model['id']}/findings",
        json={"description": "Missing segment analysis", "assigned_to": str(uuid.uuid4())},
        headers=validator["headers"],
    )
    assert r.status_code == 422
    assert r.json()["detail"] == "Assigned user not found"


def test_finding_description_is_stripped_and_whitespace_rejected(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner)
    url = f"/api/models/{model['id']}/findings"

    r = client.post(url, json={"description": "   ", "assigned_to": owner["id"]}, headers=validator["headers"])
    assert r.status_code == 422

    r = client.post(
        url, json={"description": "  Check PSI bins  ", "assigned_to": owner["id"]},
        headers=validator["headers"],
    )
    assert r.status_code == 201, r.text
    assert r.json()["description"] == "Check PSI bins"


def test_finding_description_length_is_capped(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner)

    r = client.post(
        f"/api/models/{model['id']}/findings",
        json={"description": "x" * 5001, "assigned_to": owner["id"]},
        headers=validator["headers"],
    )
    assert r.status_code == 422


def test_findings_are_listed_oldest_first(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner)
    url = f"/api/models/{model['id']}/findings"

    for text in ("first", "second", "third"):
        r = client.post(url, json={"description": text, "assigned_to": owner["id"]}, headers=validator["headers"])
        assert r.status_code == 201, r.text

    listed = client.get(url, headers=owner["headers"]).json()
    assert [f["description"] for f in listed] == ["first", "second", "third"]


def test_reopening_a_finding_clears_resolved_at(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner)

    r = client.post(
        f"/api/models/{model['id']}/findings",
        json={"description": "Stale data lineage", "assigned_to": owner["id"]},
        headers=validator["headers"],
    )
    finding_id = r.json()["id"]
    status_url = f"/api/findings/{finding_id}/status"

    r = client.patch(status_url, json={"status": "resolved"}, headers=validator["headers"])
    assert r.status_code == 200
    assert r.json()["resolved_at"] is not None

    r = client.patch(status_url, json={"status": "open"}, headers=validator["headers"])
    assert r.status_code == 200
    assert r.json()["resolved_at"] is None


# --- metrics -----------------------------------------------------------------

def test_metric_inputs_reject_nan_and_infinity(client, make_user):
    owner = make_user(["model_owner"])
    model = register_model(client, owner)
    base = f"/api/models/{model['id']}/metrics"

    cases = [
        ("classifier", {"y_true": [0, 1, 0, 1], "y_score": [0.1, math.nan, 0.3, 0.9]}),
        ("backtest", {"y_true": [0, 1], "y_pred_proba": [0.2, math.inf]}),
        ("psi", {"expected": [0.1] * 9 + [math.nan], "actual": [0.1, 0.2]}),
    ]
    for kind, payload in cases:
        r = post_raw_json(client, "POST", f"{base}/{kind}", payload, owner["headers"])
        assert r.status_code == 422, kind

    # Nothing was stored by the rejected requests.
    assert client.get(base, headers=owner["headers"]).json() == []


def test_drift_threshold_rejects_whitespace_rationale_and_nan(client, make_user):
    owner = make_user(["model_owner"])
    committee = make_user(["mrm_committee"])
    model = register_model(client, owner)
    url = f"/api/models/{model['id']}/drift-thresholds"

    r = client.put(url, json={"metric_type": "psi", "threshold": 0.2, "rationale": "   "}, headers=committee["headers"])
    assert r.status_code == 422

    r = post_raw_json(
        client, "PUT", url, {"metric_type": "psi", "threshold": math.nan, "rationale": "x"}, committee["headers"]
    )
    assert r.status_code == 422

    r = client.put(
        url, json={"metric_type": "psi", "threshold": 0.25, "rationale": "  Industry rule of thumb  "},
        headers=committee["headers"],
    )
    assert r.status_code == 200, r.text
    assert r.json()["rationale"] == "Industry rule of thumb"


# --- reports -----------------------------------------------------------------

def test_audit_package_handles_markup_in_model_name(client, make_user):
    owner = make_user(["model_owner"])
    model = register_model(client, owner, name="Credit <b>Score & Limits")

    r = client.get(f"/api/models/{model['id']}/reports/audit-package", headers=owner["headers"])
    assert r.status_code == 200, r.text
    text = "".join(page.extract_text() for page in PdfReader(io.BytesIO(r.content)).pages)
    assert "Credit <b>Score & Limits" in text


def test_audit_package_filename_is_header_safe(client, make_user):
    owner = make_user(["model_owner"])
    model = register_model(client, owner, name='Café "Risk"/Model ماڈل')

    r = client.get(f"/api/models/{model['id']}/reports/audit-package", headers=owner["headers"])
    assert r.status_code == 200, r.text
    disposition = r.headers["content-disposition"]
    assert disposition == 'attachment; filename="modelguard-audit-package-Caf_Risk_Model.pdf"'


# --- portfolio-wide findings tracker (GET /api/findings) ---------------------
# The Findings page and the Dashboard both call this endpoint; it was missing,
# so the tracker was always empty and the whole Dashboard failed to load.

def _finding(client, model, assignee, author, text):
    r = client.post(
        f"/api/models/{model['id']}/findings",
        json={"description": text, "assigned_to": assignee["id"]},
        headers=author["headers"],
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_findings_tracker_lists_findings_with_model_and_assignee_names(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner, name=f"Tracker Model {uuid.uuid4().hex[:6]}")
    created = _finding(client, model, owner, validator, "Segment drift not analysed")

    r = client.get("/api/findings", params={"model_id": model["id"]}, headers=owner["headers"])
    assert r.status_code == 200, r.text
    rows = r.json()
    assert [row["id"] for row in rows] == [created["id"]]
    assert rows[0]["model_name"] == model["name"]
    assert rows[0]["assignee_name"] == "Test User"


def test_findings_tracker_filters_by_status_and_mine(client, make_user):
    owner = make_user(["model_owner"])
    other = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner)
    mine = _finding(client, model, owner, validator, "Assigned to owner")
    theirs = _finding(client, model, other, validator, "Assigned to someone else")
    client.patch(f"/api/findings/{theirs['id']}/status", json={"status": "in_remediation"}, headers=validator["headers"])

    r = client.get("/api/findings", params={"model_id": model["id"], "status": "in_remediation"}, headers=owner["headers"])
    assert [row["id"] for row in r.json()] == [theirs["id"]]

    r = client.get("/api/findings", params={"model_id": model["id"], "mine": "true"}, headers=owner["headers"])
    assert [row["id"] for row in r.json()] == [mine["id"]]


def test_findings_tracker_lists_newest_first_and_paginates(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner)
    ids = [_finding(client, model, owner, validator, f"finding {i}")["id"] for i in range(3)]

    r = client.get("/api/findings", params={"model_id": model["id"]}, headers=owner["headers"])
    assert [row["id"] for row in r.json()] == list(reversed(ids))

    r = client.get("/api/findings", params={"model_id": model["id"], "limit": 1, "offset": 1}, headers=owner["headers"])
    assert [row["id"] for row in r.json()] == [ids[1]]


def test_findings_tracker_requires_sign_in_and_valid_filters(client, make_user):
    owner = make_user(["model_owner"])
    assert client.get("/api/findings").status_code == 401
    assert client.get("/api/findings", params={"status": "bogus"}, headers=owner["headers"]).status_code == 422


# --- report exports are written to the audit log -----------------------------
# The Reports page's "Recent exports" list reads export_* audit entries, but
# the export endpoints never wrote any.

def test_report_exports_are_audit_logged(client, make_user):
    owner = make_user(["model_owner"])
    model = register_model(client, owner)

    assert client.get(f"/api/models/{model['id']}/reports/audit-package", headers=owner["headers"]).status_code == 200
    assert client.get("/api/reports/portfolio-summary", headers=owner["headers"]).status_code == 200

    r = client.get("/api/audit-log", params={"category": "report", "limit": 50}, headers=owner["headers"])
    assert r.status_code == 200, r.text
    mine = [e for e in r.json() if e["actor_id"] == owner["id"]]
    actions = {(e["action"], e["target_id"]) for e in mine}
    assert ("export_audit_package", model["id"]) in actions
    assert ("export_portfolio_summary", None) in actions


# --- spreadsheet formula injection -------------------------------------------

def test_portfolio_summary_stores_formula_like_names_as_text(client, make_user):
    from openpyxl import load_workbook

    owner = make_user(["model_owner"])
    payload = '=HYPERLINK("http://evil.example","Click")'
    register_model(client, owner, name=payload)

    r = client.get("/api/reports/portfolio-summary", headers=owner["headers"])
    assert r.status_code == 200
    ws = load_workbook(io.BytesIO(r.content)).active
    cells = [row[0] for row in ws.iter_rows(min_row=2) if row[0].value == payload]
    assert len(cells) == 1
    assert cells[0].data_type == "s"  # a string, not "f" (formula)
