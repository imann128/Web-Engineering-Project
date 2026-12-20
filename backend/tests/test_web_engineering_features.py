"""
Tests for the features added for the CS344 implementation stage:
server-side validation on model registration, database-driven search /
filter / sort on the inventory, the global findings tracker, the audit-log
read API, the user directory, and the public Request-a-demo form.
"""
import uuid


def _register(client, owner, name="Credit Risk Scorecard", purpose="PD estimation"):
    r = client.post(
        "/api/models",
        json={"name": name, "purpose": purpose, "methodology": "Logistic regression"},
        headers=owner["headers"],
    )
    assert r.status_code == 201, r.text
    return r.json()


# --- Server-side validation -------------------------------------------------

def test_register_model_rejects_blank_and_too_short_fields(client, make_user):
    owner = make_user(["model_owner"])
    r = client.post(
        "/api/models",
        json={"name": "   ", "purpose": "x", "methodology": "y"},
        headers=owner["headers"],
    )
    assert r.status_code == 422
    r = client.post(
        "/api/models",
        json={"name": "Valid name", "purpose": "   ", "methodology": "y"},
        headers=owner["headers"],
    )
    assert r.status_code == 422
    r = client.post("/api/models", json={"name": "Valid name"}, headers=owner["headers"])
    assert r.status_code == 422


def test_register_model_strips_whitespace(client, make_user):
    owner = make_user(["model_owner"])
    model = _register(client, owner, name="  Padded Name  ")
    assert model["name"] == "Padded Name"


def test_create_user_rejects_short_password(client, admin_token):
    r = client.post("/api/auth/login", json=admin_token)
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.post(
        "/api/auth/users",
        json={"name": "Short Pw", "email": f"s-{uuid.uuid4().hex[:6]}@example.com", "password": "123", "roles": []},
        headers=headers,
    )
    assert r.status_code == 422


# --- Inventory search / filter / sort ---------------------------------------

def test_model_search_filter_and_sort_run_in_the_database(client, make_user):
    owner = make_user(["model_owner"])
    tag = uuid.uuid4().hex[:6]
    a = _register(client, owner, name=f"Alpha fraud {tag}")
    b = _register(client, owner, name=f"Beta credit {tag}")

    r = client.get(f"/api/models?q=fraud {tag}", headers=owner["headers"])
    assert r.status_code == 200
    assert [m["id"] for m in r.json()] == [a["id"]]

    r = client.get(f"/api/models?q={tag}&sort=name&order=desc", headers=owner["headers"])
    assert [m["id"] for m in r.json()] == [b["id"], a["id"]]

    r = client.get(f"/api/models?q={tag}&status=under_review", headers=owner["headers"])
    assert r.json() == []
    r = client.get(f"/api/models?q={tag}&status=submitted", headers=owner["headers"])
    assert len(r.json()) == 2


def test_model_list_rejects_invalid_filter_values(client, make_user):
    owner = make_user(["model_owner"])
    assert client.get("/api/models?status=bogus", headers=owner["headers"]).status_code == 422
    assert client.get("/api/models?sort=password", headers=owner["headers"]).status_code == 422


def test_search_input_is_a_bound_parameter_not_sql(client, make_user):
    owner = make_user(["model_owner"])
    _register(client, owner)
    r = client.get("/api/models?q=' OR 1=1 --", headers=owner["headers"])
    assert r.status_code == 200
    assert r.json() == []


# --- Global findings tracker ------------------------------------------------

def test_global_findings_list_includes_names_and_filters(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = _register(client, owner, name=f"Findings model {uuid.uuid4().hex[:6]}")
    r = client.post(
        f"/api/models/{model['id']}/findings",
        json={"description": "Missing out-of-time sample", "assigned_to": owner["id"], "due_date": "2027-01-15"},
        headers=validator["headers"],
    )
    assert r.status_code == 201, r.text

    r = client.get(f"/api/findings?model_id={model['id']}", headers=owner["headers"])
    assert r.status_code == 200
    rows = r.json()
    assert len(rows) == 1
    assert rows[0]["model_name"] == model["name"]
    assert rows[0]["assignee_name"] == "Test User"

    r = client.get(f"/api/findings?model_id={model['id']}&status=resolved", headers=owner["headers"])
    assert r.json() == []


def test_finding_with_unknown_assignee_is_rejected(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = _register(client, owner)
    r = client.post(
        f"/api/models/{model['id']}/findings",
        json={"description": "Something", "assigned_to": str(uuid.uuid4())},
        headers=validator["headers"],
    )
    assert r.status_code == 422


# --- Audit log read API -----------------------------------------------------

def test_audit_log_lists_model_history_with_actor_names(client, make_user):
    owner = make_user(["model_owner"])
    model = _register(client, owner)
    r = client.get(f"/api/audit-log?model_id={model['id']}", headers=owner["headers"])
    assert r.status_code == 200
    actions = [e["action"] for e in r.json()]
    assert "register_model" in actions
    assert r.json()[0]["actor_name"] == "Test User"

    r = client.get(f"/api/audit-log?model_id={model['id']}&category=workflow", headers=owner["headers"])
    assert all(e["action"].startswith("workflow_transition") for e in r.json())


def test_audit_log_requires_authentication(client):
    assert client.get("/api/audit-log").status_code == 401


def test_report_export_is_audit_logged(client, make_user):
    owner = make_user(["model_owner"])
    model = _register(client, owner, name='Quote"Name')
    r = client.get(f"/api/models/{model['id']}/reports/audit-package", headers=owner["headers"])
    assert r.status_code == 200
    assert '"' not in r.headers["content-disposition"].split('filename="')[1].rstrip('"')
    r = client.get(f"/api/audit-log?model_id={model['id']}&category=report", headers=owner["headers"])
    assert [e["action"] for e in r.json()] == ["export_audit_package"]


# --- User directory ---------------------------------------------------------

def test_user_directory_hides_emails(client, make_user):
    user = make_user(["auditor"])
    r = client.get("/api/users", headers=user["headers"])
    assert r.status_code == 200
    assert r.json(), "directory should not be empty"
    assert all(set(u) == {"id", "name", "roles"} for u in r.json())


# --- Public Request-a-demo form ---------------------------------------------

def _contact_payload(**overrides):
    payload = {
        "name": "Sara Khan",
        "email": "Sara@Bank.example",
        "organisation": "Example Bank",
        "role": "Model validator",
        "message": "We govern about 40 models.",
        "acknowledged": True,
    }
    payload.update(overrides)
    return payload


def test_contact_request_is_stored_and_admin_can_read_it(client, admin_token):
    r = client.post("/api/contact-requests", json=_contact_payload())
    assert r.status_code == 201, r.text
    created = r.json()
    assert created["email"] == "sara@bank.example"

    login = client.post("/api/auth/login", json=admin_token)
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    r = client.get("/api/contact-requests", headers=headers)
    assert r.status_code == 200
    assert created["id"] in [c["id"] for c in r.json()]

    r = client.patch(f"/api/contact-requests/{created['id']}", json={"handled": True}, headers=headers)
    assert r.status_code == 200 and r.json()["handled"] is True


# Invalid submissions also count toward the per-IP rate limit (spam is
# spam), and the limit resets between tests, so each test sends at most 5.
def test_contact_request_validation_identity_fields(client):
    for bad in (
        _contact_payload(email="not-an-email"),
        _contact_payload(name=" "),
        _contact_payload(organisation=""),
    ):
        assert client.post("/api/contact-requests", json=bad).status_code == 422


def test_contact_request_validation_other_fields(client):
    for bad in (
        _contact_payload(acknowledged=False),
        _contact_payload(role="Hacker"),
        _contact_payload(message="x" * 2001),
    ):
        assert client.post("/api/contact-requests", json=bad).status_code == 422


def test_contact_requests_are_admin_only(client, make_user):
    auditor = make_user(["auditor"])
    assert client.get("/api/contact-requests", headers=auditor["headers"]).status_code == 403
    assert client.get("/api/contact-requests").status_code == 401


def test_contact_form_is_rate_limited(client):
    statuses = [client.post("/api/contact-requests", json=_contact_payload()).status_code for _ in range(7)]
    assert statuses[:5] == [201] * 5
    assert statuses[5:] == [429, 429]


# --- Upload hardening -------------------------------------------------------

def test_document_upload_rejects_disallowed_type_and_sanitises_name(client, make_user):
    owner = make_user(["model_owner"])
    model = _register(client, owner)
    r = client.post(
        f"/api/models/{model['id']}/documents",
        files={"file": ("payload.exe", b"MZ...", "application/octet-stream")},
        headers=owner["headers"],
    )
    assert r.status_code == 415

    r = client.post(
        f"/api/models/{model['id']}/documents",
        files={"file": ("../../evil name.md", b"# hi", "text/markdown")},
        headers=owner["headers"],
    )
    assert r.status_code == 201, r.text
    assert ".." not in r.json()["file_ref"]
    assert r.json()["file_ref"].endswith("_evil_name.md")


def test_document_upload_rejects_empty_file(client, make_user):
    owner = make_user(["model_owner"])
    model = _register(client, owner)
    r = client.post(
        f"/api/models/{model['id']}/documents",
        files={"file": ("empty.md", b"", "text/markdown")},
        headers=owner["headers"],
    )
    assert r.status_code == 422


def test_model_summary_reports_open_findings(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = _register(client, owner)
    client.post(
        f"/api/models/{model['id']}/findings",
        json={"description": "Gap", "assigned_to": owner["id"]},
        headers=validator["headers"],
    )
    r = client.get("/api/models/summary", headers=owner["headers"])
    assert r.status_code == 200
    row = next(s for s in r.json() if s["model_id"] == model["id"])
    assert row["open_findings"] == 1 and row["latest_psi"] is None


# --- FR2 edit ---------------------------------------------------------------

def test_owner_can_edit_model_and_change_is_audited(client, make_user):
    owner = make_user(["model_owner"])
    model = _register(client, owner)
    r = client.patch(
        f"/api/models/{model['id']}",
        json={"methodology": "Gradient boosting", "data_lineage": "Core banking 2020-2025"},
        headers=owner["headers"],
    )
    assert r.status_code == 200, r.text
    assert r.json()["methodology"] == "Gradient boosting"
    entries = client.get(f"/api/audit-log?model_id={model['id']}&category=model", headers=owner["headers"]).json()
    edit = next(e for e in entries if e["action"] == "update_model")
    assert edit["payload"]["changes"]["methodology"] == {"from": "Logistic regression", "to": "Gradient boosting"}


def test_edit_validation_and_permissions(client, make_user):
    owner = make_user(["model_owner"])
    other_owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = _register(client, owner)
    url = f"/api/models/{model['id']}"
    assert client.patch(url, json={"name": "  "}, headers=owner["headers"]).status_code == 422
    assert client.patch(url, json={"purpose": "x"}, headers=other_owner["headers"]).status_code == 403
    assert client.patch(url, json={"purpose": "x"}, headers=validator["headers"]).status_code == 403


def test_edit_is_blocked_during_review(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = _register(client, owner)
    client.post(f"/api/models/{model['id']}/workflow/submit-to-review", json={"note": ""}, headers=validator["headers"])
    r = client.patch(f"/api/models/{model['id']}", json={"purpose": "changed"}, headers=owner["headers"])
    assert r.status_code == 409
