"""FR11 (regulatory mapping), FR12 (notifications), FR13 (admin panel)."""
import uuid


def register_model(client, owner, name="Notif Test Model"):
    r = client.post(
        "/api/models",
        json={"name": name, "purpose": "x", "methodology": "x"},
        headers=owner["headers"],
    )
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------------------
# FR11: regulatory mapping (read-only, seeded, never user-editable via API)
# ---------------------------------------------------------------------------

def test_regulatory_mappings_are_listed_and_labeled_illustrative(client, make_user):
    user = make_user(["model_owner"])
    r = client.get("/api/regulatory-mappings", headers=user["headers"])
    assert r.status_code == 200
    mappings = r.json()
    # Seeded via scripts/seed_regulatory_mappings.py against the dev DB, but
    # the test DB is fresh/empty unless seeded: this just checks the shape
    # and the illustrative labeling discipline, not a specific count.
    for m in mappings:
        assert m["is_illustrative"] is True

    # No write method exists for this resource at all: FastAPI returns 405
    # (method not allowed on an existing path), not 404, since the GET route
    # is registered at this same path.
    r = client.post("/api/regulatory-mappings", json={}, headers=user["headers"])
    assert r.status_code == 405


# ---------------------------------------------------------------------------
# FR12: notifications
# ---------------------------------------------------------------------------

def test_workflow_transition_notifies_the_right_person_not_the_actor(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner)

    # Validator moves it to review -> owner should be notified, validator should not.
    client.post(
        f"/api/models/{model['id']}/workflow/submit-to-review",
        json={"note": "kicking off review"}, headers=validator["headers"],
    )

    owner_notifs = client.get("/api/notifications", headers=owner["headers"]).json()
    validator_notifs = client.get("/api/notifications", headers=validator["headers"]).json()

    assert any(n["type"] == "workflow_state_change" for n in owner_notifs)
    assert not any(n["type"] == "workflow_state_change" for n in validator_notifs)


def test_mark_notification_read(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    model = register_model(client, owner)

    client.post(
        f"/api/models/{model['id']}/workflow/submit-to-review",
        json={"note": ""}, headers=validator["headers"],
    )
    notifs = client.get("/api/notifications?unread_only=true", headers=owner["headers"]).json()
    assert len(notifs) >= 1
    notif_id = notifs[0]["id"]

    r = client.patch(f"/api/notifications/{notif_id}/read", headers=owner["headers"])
    assert r.status_code == 200
    assert r.json()["read_at"] is not None

    unread_after = client.get("/api/notifications?unread_only=true", headers=owner["headers"]).json()
    assert notif_id not in [n["id"] for n in unread_after]


def test_cannot_mark_someone_elses_notification_read(client, make_user):
    owner = make_user(["model_owner"])
    validator = make_user(["validator"])
    other_owner = make_user(["model_owner"])
    model = register_model(client, owner)

    client.post(
        f"/api/models/{model['id']}/workflow/submit-to-review",
        json={"note": ""}, headers=validator["headers"],
    )
    owner_notifs = client.get("/api/notifications", headers=owner["headers"]).json()
    notif_id = owner_notifs[0]["id"]

    r = client.patch(f"/api/notifications/{notif_id}/read", headers=other_owner["headers"])
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# FR13: admin panel
# ---------------------------------------------------------------------------

def test_non_admin_cannot_list_users(client, make_user):
    owner = make_user(["model_owner"])
    r = client.get("/api/admin/users", headers=owner["headers"])
    assert r.status_code == 403


def test_admin_can_list_and_reassign_roles(client, make_user, admin_token):
    target = make_user(["model_owner"])

    r = client.post(
        "/api/auth/login", json={"email": admin_token["email"], "password": admin_token["password"]}
    )
    admin_headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    # The list is paginated oldest-first (default limit 100) and every test
    # in the session adds users, so ask for the largest page: with the
    # default, the newly made user fell off page one once the suite grew.
    r = client.get("/api/admin/users", params={"limit": 500}, headers=admin_headers)
    assert r.status_code == 200
    assert any(u["id"] == target["id"] for u in r.json())

    r = client.put(
        f"/api/admin/users/{target['id']}/roles",
        json={"roles": ["model_owner", "validator"]},
        headers=admin_headers,
    )
    assert r.status_code == 200
    assert set(r.json()["roles"]) == {"model_owner", "validator"}


def test_non_admin_cannot_change_roles_or_settings(client, make_user):
    owner = make_user(["model_owner"])
    other = make_user(["model_owner"])

    r = client.put(
        f"/api/admin/users/{other['id']}/roles",
        json={"roles": ["validator"]},
        headers=owner["headers"],
    )
    assert r.status_code == 403

    r = client.put(
        "/api/admin/settings/default-drift-threshold",
        json={"value": 0.3},
        headers=owner["headers"],
    )
    assert r.status_code == 403


def test_admin_can_update_default_psi_threshold_and_it_takes_effect(client, make_user, admin_token, test_engine):
    """The system default is what PSI alerting falls back to when no
    per-model threshold is set: verify the admin's change actually changes
    alerting behavior, not just that a settings row was written."""
    owner = make_user(["model_owner"])
    model = register_model(client, owner, name="Default Threshold Model")

    r = client.post(
        "/api/auth/login", json={"email": admin_token["email"], "password": admin_token["password"]}
    )
    admin_headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    # Raise the default to 2.0 (the field's max) so a PSI that would clearly
    # breach the stock 0.2 default no longer breaches.
    r = client.put(
        "/api/admin/settings/default-drift-threshold",
        json={"value": 2.0},
        headers=admin_headers,
    )
    assert r.status_code == 200
    assert r.json()["value"] == 2.0

    from sqlalchemy import text
    with test_engine.connect() as conn:
        before = conn.execute(
            text("SELECT count(*) FROM notifications WHERE user_id = :uid AND type = 'DRIFT_ALERT'"),
            {"uid": owner["id"]},
        ).scalar()

    # Shift chosen empirically (see tests/test_metrics.py's PSI cases for the
    # general shape): this produces PSI ~0.27, comfortably above the stock
    # 0.2 default but comfortably below the raised 2.0 default.
    expected = list(range(1, 1001))
    actual = list(range(91, 1091))
    r = client.post(
        f"/api/models/{model['id']}/metrics/psi",
        json={"expected": expected, "actual": actual, "bins": 10},
        headers=owner["headers"],
    )
    assert r.status_code == 201
    psi_value = r.json()["value"]
    assert 0.2 < psi_value < 2.0  # confirm it's genuinely between the two thresholds

    with test_engine.connect() as conn:
        after = conn.execute(
            text("SELECT count(*) FROM notifications WHERE user_id = :uid AND type = 'DRIFT_ALERT'"),
            {"uid": owner["id"]},
        ).scalar()
    assert after == before  # no alert fired under the raised default
