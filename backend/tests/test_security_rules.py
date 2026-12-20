"""Regression tests for access-control, input-handling and report-safety rules."""

import io

from openpyxl import load_workbook



def register_model(client, owner, name="Security Rules Model"):
    r = client.post(
        "/api/models",
        json={
            "name": name,
            "purpose": "test",
            "methodology": "test",
            "type": "Statistical",
            "business_line": "Retail",
            "risk_tier": "medium",
        },
        headers=owner["headers"],
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_read_only_roles_cannot_ingest_metrics(client, make_user):
    owner = make_user(["model_owner"])
    other = make_user(["model_owner"])
    model = register_model(client, owner)
    url = f"/api/models/{model['id']}/metrics/psi"
    bins = [float(i) for i in range(20)]
    body = {"expected": bins, "actual": bins}

    for user in (make_user(["auditor"]), make_user(["admin"]), make_user([]), other):
        assert client.post(url, json=body, headers=user["headers"]).status_code == 403
    assert client.post(url, json=body, headers=owner["headers"]).status_code == 201


def test_owner_cannot_upload_to_someone_elses_model(client, make_user):
    owner = make_user(["model_owner"])
    other = make_user(["model_owner"])
    model = register_model(client, owner)
    r = client.post(
        f"/api/models/{model['id']}/documents",
        files={"file": ("a.md", b"x", "text/markdown")},
        headers=other["headers"],
    )
    assert r.status_code == 403


def test_document_version_cannot_point_at_another_model(client, make_user):
    owner = make_user(["model_owner"])
    first = register_model(client, owner, name="First")
    second = register_model(client, owner, name="Second")
    doc = client.post(
        f"/api/models/{first['id']}/documents",
        files={"file": ("a.md", b"x", "text/markdown")},
        headers=owner["headers"],
    ).json()
    r = client.post(
        f"/api/models/{second['id']}/documents",
        files={"file": ("a.md", b"y", "text/markdown")},
        data={"document_group_id": doc["document_group_id"]},
        headers=owner["headers"],
    )
    assert r.status_code == 404


def test_admin_cannot_remove_own_admin_role(client, make_user):
    admin = make_user(["admin"])
    r = client.put(f"/api/admin/users/{admin['id']}/roles", json={"roles": []}, headers=admin["headers"])
    assert r.status_code == 409


def test_enabled_mfa_cannot_be_re_enrolled(client, make_user):
    import pyotp

    user = make_user(["model_owner"])
    secret = client.post("/api/auth/mfa/enroll", headers=user["headers"]).json()["secret"]
    client.post("/api/auth/mfa/confirm", json={"code": pyotp.TOTP(secret).now()}, headers=user["headers"])
    assert client.post("/api/auth/mfa/enroll", headers=user["headers"]).status_code == 409


def test_report_text_is_never_run_as_markup_or_formula(client, make_user):
    owner = make_user(["model_owner"])
    model = register_model(client, owner, name='=HYPERLINK("http://x") <img src="http://x/y"/> & co')

    r = client.get("/api/reports/portfolio-summary", headers=owner["headers"])
    assert r.status_code == 200
    cells = [c for row in load_workbook(io.BytesIO(r.content)).active.iter_rows() for c in row]
    named = [c for c in cells if str(c.value).startswith("=HYPERLINK")]
    assert named and all(c.data_type == "s" for c in named)

    r = client.get(f"/api/models/{model['id']}/reports/audit-package", headers=owner["headers"])
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")
