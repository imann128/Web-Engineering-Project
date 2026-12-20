def register_model(client, owner):
    r = client.post(
        "/api/models",
        json={"name": "Fraud Model", "purpose": "x", "methodology": "x"},
        headers=owner["headers"],
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_challenge_creates_a_finding_assigned_to_owner(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner)

    client.post(f"/api/models/{model['id']}/workflow/submit-to-review", json={"note": ""}, headers=validator["headers"])
    client.post(
        f"/api/models/{model['id']}/workflow/challenge",
        json={"reason": "Backtest window too short"},
        headers=validator["headers"],
    )

    r = client.get(f"/api/models/{model['id']}/findings", headers=owner["headers"])
    assert r.status_code == 200
    findings = r.json()
    assert len(findings) == 1
    assert findings[0]["status"] == "open"
    assert findings[0]["assigned_to"] == owner["id"]
    assert findings[0]["created_by"] == validator["id"]


def test_manual_finding_requires_validator_or_committee_role(client, make_user):
    owner = make_user(["model_owner"])
    other_owner = make_user(["model_owner"])
    model = register_model(client, owner)

    r = client.post(
        f"/api/models/{model['id']}/findings",
        json={"description": "x", "assigned_to": other_owner["id"]},
        headers=owner["headers"],
    )
    assert r.status_code == 403


def test_finding_status_update_restricted_to_assignee_or_creator(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    bystander = make_user(["model_owner"])
    model = register_model(client, owner)

    client.post(f"/api/models/{model['id']}/workflow/submit-to-review", json={"note": ""}, headers=validator["headers"])
    client.post(
        f"/api/models/{model['id']}/workflow/challenge",
        json={"reason": "x"}, headers=validator["headers"],
    )
    findings = client.get(f"/api/models/{model['id']}/findings", headers=owner["headers"]).json()
    finding_id = findings[0]["id"]

    r = client.patch(
        f"/api/findings/{finding_id}/status",
        json={"status": "resolved"},
        headers=bystander["headers"],
    )
    assert r.status_code == 403

    r = client.patch(
        f"/api/findings/{finding_id}/status",
        json={"status": "resolved"},
        headers=owner["headers"],
    )
    assert r.status_code == 403  # the assignee cannot close their own finding

    r = client.patch(
        f"/api/findings/{finding_id}/status",
        json={"status": "in_remediation"},
        headers=owner["headers"],
    )
    assert r.status_code == 200

    r = client.patch(
        f"/api/findings/{finding_id}/status",
        json={"status": "resolved"},
        headers=validator["headers"],
    )
    assert r.status_code == 200
    assert r.json()["status"] == "resolved"
    assert r.json()["resolved_at"] is not None


def test_document_upload_and_append_only_history(client, make_user):
    owner = make_user(["model_owner"])
    model = register_model(client, owner)

    r = client.post(
        f"/api/models/{model['id']}/documents",
        files={"file": ("model_card.md", b"# Model Card v1", "text/markdown")},
        data={"version_note": "initial version"},
        headers=owner["headers"],
    )
    assert r.status_code == 201, r.text
    doc_v1 = r.json()

    r = client.post(
        f"/api/models/{model['id']}/documents",
        files={"file": ("model_card.md", b"# Model Card v2", "text/markdown")},
        data={"version_note": "updated after review", "document_group_id": doc_v1["document_group_id"]},
        headers=owner["headers"],
    )
    assert r.status_code == 201, r.text
    doc_v2 = r.json()
    assert doc_v2["document_group_id"] == doc_v1["document_group_id"]
    assert doc_v2["id"] != doc_v1["id"]  # a NEW row, not an update of v1

    r = client.get(f"/api/models/{model['id']}/documents", headers=owner["headers"])
    assert r.status_code == 200
    docs = r.json()
    assert len(docs) == 2


def test_auditor_cannot_upload_documents(client, make_user):
    """FR11's own regulatory mapping claims a 'Read-only Auditor role' --
    that was false until this endpoint got a role check (previously any
    authenticated user, including an auditor-only account, could write a
    new document version). Locks the fix in so it can't silently regress."""
    owner = make_user(["model_owner"])
    auditor = make_user(["auditor"])
    model = register_model(client, owner)

    r = client.post(
        f"/api/models/{model['id']}/documents",
        files={"file": ("model_card.md", b"# Model Card", "text/markdown")},
        data={"version_note": "should be rejected"},
        headers=auditor["headers"],
    )
    assert r.status_code == 403
