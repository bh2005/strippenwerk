"""Wartungsverträge: Laufzeit und Kündigungstermin, Status, Geräte zuordnen, Rechte, Verknüpfung mit Prüfplänen, Wochenmail."""
from datetime import date

import pytest

from conftest import login
from test_notify import fake_smtp  # noqa: F401  (Fixture)


@pytest.fixture()
def lab(client, admin):
    s1 = client.post("/api/sites", headers=admin, json={"code": "W1", "name": "Werk"}).json()["id"]
    s2 = client.post("/api/sites", headers=admin, json={"code": "W2", "name": "Lager"}).json()["id"]
    l1 = client.post("/api/locations", headers=admin, json={"site_id": s1, "kind": "room", "name": "Technik"}).json()["id"]
    l2 = client.post("/api/locations", headers=admin, json={"site_id": s2, "kind": "room", "name": "Halle"}).json()["id"]
    dev = lambda h, t, loc: client.post("/api/devices", headers=admin, json={"hostname": h, "type": t, "location_id": loc}).json()["id"]  # noqa: E731
    k = client.post("/api/contacts", headers=admin, json={"name": "Service", "org": "Brandschutz Süd GmbH"}).json()["id"]
    return {"s1": s1, "s2": s2, "bmz": dev("bmz-1", "fire_panel", l1), "ups": dev("usv-1", "ups", l1), "srv": dev("srv-1", "server", l1),
            "sw2": dev("sw-2", "switch", l2), "contact": k}


def _contract(client, h, **kw):
    return client.post("/api/contracts", headers=h, json={"title": "Wartung BMA", **kw})


def test_evaluate_terms_and_notice():
    from app.contracts import evaluate
    today = date(2026, 12, 29)
    base = {"active": 1, "start_date": "2024-01-01", "end_date": None, "notice_months": 0, "renew_months": 0, "remind_days": 90}
    assert evaluate(base, today)["status"] == "active"                                              # unbefristet
    assert evaluate({**base, "end_date": "2026-12-31"}, today) | {} == {"term_end": "2026-12-31", "notice_by": None, "action_date": "2026-12-31",
                                                                        "days_left": 2, "status": "ending"}
    assert evaluate({**base, "end_date": "2026-06-30"}, today)["status"] == "expired"
    # Laufzeit bis 31.12.2025, Verlängerung um 12 Monate, 3 Monate Kündigungsfrist: Termin 30.09.2026 verstrichen → nächster 30.09.2027
    r = evaluate({**base, "end_date": "2025-12-31", "renew_months": 12, "notice_months": 3}, today)
    assert (r["term_end"], r["notice_by"], r["status"]) == ("2027-12-31", "2027-09-30", "active")
    r = evaluate({**base, "end_date": "2027-03-31", "renew_months": 12, "notice_months": 3}, today)
    assert (r["notice_by"], r["days_left"], r["status"]) == ("2026-12-31", 2, "notice")
    assert evaluate({**base, "start_date": "2027-02-01"}, today)["status"] == "not_started"
    assert evaluate({**base, "active": 0, "end_date": "2026-01-01"}, today)["status"] == "inactive"


def test_contract_lifecycle_and_objects(client, admin, lab):
    r = _contract(client, admin, site_id=lab["s1"], number="V-2026-17", contact_id=lab["contact"], scope="Inspektion 4x jährlich, Störungsdienst",
                  response_time="4 h, 24/7", start_date="2026-01-01", end_date="2027-12-31", notice_months=3, renew_months=12, annual_cost=4800)
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["company"] == "Brandschutz Süd GmbH" and c["annual_cost"] == 4800 and c["can_write"] and c["objects"] == []
    cid = c["id"]
    r = client.post(f"/api/contracts/{cid}/objects", headers=admin, json={"object_id": lab["bmz"]})
    assert r.status_code == 201 and [o["hostname"] for o in r.json()["objects"]] == ["bmz-1"]
    assert client.post(f"/api/contracts/{cid}/objects", headers=admin, json={"object_id": lab["bmz"]}).status_code == 409
    assert client.post(f"/api/contracts/{cid}/objects", headers=admin, json={"object_id": lab["sw2"]}).status_code == 400     # anderer Standort
    got = client.get("/api/contracts/for", headers=admin, params={"object_type": "device", "object_id": lab["bmz"]}).json()
    assert [x["id"] for x in got["contracts"]] == [cid] and got["choices"] == []
    assert [x["id"] for x in client.get("/api/contracts/for", headers=admin, params={"object_type": "device", "object_id": lab["ups"]}).json()["choices"]] == [cid]
    r = client.put(f"/api/contracts/{cid}", headers=admin, json={**{k: c[k] for k in ("site_id", "number", "title", "contact_id", "scope")},
                                                                 "end_date": "2027-12-31", "renew_months": 12, "notice_months": 6, "active": True})
    assert r.json()["notice_months"] == 6 and r.json()["notice_by"] == "2027-06-30"
    assert client.put(f"/api/contracts/{cid}", headers=admin, json={"title": "x", "site_id": lab["s2"]}).status_code == 409   # Gerät steht in W1
    assert client.delete(f"/api/contracts/{cid}/objects/device/{lab['bmz']}", headers=admin).json()["objects"] == []
    assert client.delete(f"/api/contracts/{cid}", headers=admin).json() == {"ok": True}
    assert client.get(f"/api/contracts/{cid}", headers=admin).status_code == 404


def test_validation(client, admin, lab):
    assert _contract(client, admin, start_date="2027-01-01", end_date="2026-01-01").status_code == 400
    assert _contract(client, admin, renew_months=12).status_code == 400                    # Verlängerung ohne Ende
    assert _contract(client, admin, site_id=9999).status_code == 404
    assert _contract(client, admin, contact_id=9999).status_code == 404
    assert _contract(client, admin, title="").status_code == 422
    assert client.get("/api/contracts", headers=admin, params={"status": "bad"}).status_code == 400


def test_rights_and_cost_visibility(client, admin, lab):
    def user(name, roles=(), scopes=(), areas=()):
        client.post("/api/users", headers=admin, json={"username": name, "password": "Passwort-123", "roles": list(roles), "areas": list(areas),
                                                       "scopes": [{"role": r, "site_id": s} for r, s in scopes]})
        return login(client, name, "Passwort-123")
    site_admin = user("w1admin", scopes=[("admin", lab["s1"])])
    planer = user("planer", scopes=[("planer", lab["s1"])])
    fremd = user("fremd", scopes=[("admin", lab["s2"])])
    assert _contract(client, planer, site_id=lab["s1"]).status_code == 403
    assert _contract(client, site_admin).status_code == 403                                  # standortübergreifend nur global
    cid = _contract(client, site_admin, site_id=lab["s1"], annual_cost=1200).json()["id"]
    glob = _contract(client, admin, title="Rahmenvertrag USV").json()["id"]
    assert client.get(f"/api/contracts/{cid}", headers=planer).json()["annual_cost"] is None   # Kosten nur für Administratoren
    assert client.get(f"/api/contracts/{cid}", headers=site_admin).json()["annual_cost"] == 1200
    assert client.get(f"/api/contracts/{cid}", headers=fremd).status_code == 404
    assert client.get(f"/api/contracts/{glob}", headers=site_admin).status_code == 404         # standortübergreifend unsichtbar
    assert [x["id"] for x in client.get("/api/contracts", headers=planer).json()["items"]] == [cid]
    r = client.post(f"/api/contracts/{cid}/objects", headers=site_admin, json={"object_id": lab["bmz"]})
    assert r.status_code == 403 and "Sicherheitstechnik" in r.json()["detail"]
    assert client.post(f"/api/contracts/{cid}/objects", headers=site_admin, json={"object_id": lab["srv"]}).status_code == 201


def test_plans_reference_contracts(client, admin, lab):
    cid = _contract(client, admin, site_id=lab["s1"], number="V-1").json()["id"]
    body = {"object_type": "device", "object_id": lab["ups"], "title": "USV-Wartung", "interval_months": 12, "contract_id": cid}
    assert client.post("/api/inspections", headers=admin, json=body).status_code == 400        # Gerät nicht im Vertrag
    client.post(f"/api/contracts/{cid}/objects", headers=admin, json={"object_id": lab["ups"]})
    p = client.post("/api/inspections", headers=admin, json=body).json()
    assert p["contract_id"] == cid and p["contract_number"] == "V-1"
    assert client.get(f"/api/contracts/{cid}", headers=admin).json()["plans"][0]["title"] == "USV-Wartung"
    assert client.put(f"/api/inspections/{p['id']}", headers=admin, json={"clear_contract": True}).json()["contract_id"] is None
    client.put(f"/api/inspections/{p['id']}", headers=admin, json={"contract_id": cid})
    client.delete(f"/api/contracts/{cid}/objects/device/{lab['ups']}", headers=admin)            # Gerät raus → Verweis weg
    assert client.get("/api/inspections", headers=admin, params={"object_type": "device", "object_id": lab["ups"]}).json()["plans"][0]["contract_id"] is None


def test_uncovered_devices(client, admin, lab):
    old = _contract(client, admin, site_id=lab["s1"], title="Alt", end_date="2025-12-31").json()["id"]
    new = _contract(client, admin, site_id=lab["s1"], title="Neu").json()["id"]
    for d in ("ups", "srv"):
        client.post(f"/api/contracts/{old}/objects", headers=admin, json={"object_id": lab[d]})
    client.post(f"/api/contracts/{new}/objects", headers=admin, json={"object_id": lab["srv"]})
    r = client.get("/api/contracts", headers=admin).json()
    assert [g["hostname"] for g in r["uncovered"]] == ["usv-1"]
    assert r["counts"]["expired"] == 1 and r["counts"]["active"] == 1
    assert [x["title"] for x in client.get("/api/contracts", headers=admin, params={"status": "attention"}).json()["items"]] == ["Alt"]


def test_weekly_mail_includes_contracts(client, admin, lab, fake_smtp, monkeypatch):  # noqa: F811
    from app import db, inspections, notifications
    monkeypatch.setattr(notifications, "SEND_IN_BACKGROUND", False)
    client.put("/api/admin/mail", headers=admin, json={"enabled": True, "host": "mail.example.test", "port": 25, "from_addr": "opp@example.test"})
    db.execute("UPDATE users SET email = 'admin@example.test' WHERE username = 'admin'")
    monday = date(2026, 11, 23)
    _contract(client, admin, site_id=lab["s1"], number="V-9", title="Wartung Klima", contact_id=lab["contact"],
              end_date="2027-01-31", renew_months=12, notice_months=3)                           # kündbar bis 31.10.2026 → nächste Laufzeit
    _contract(client, admin, title="Rahmenvertrag USV", end_date="2026-12-31")                    # läuft aus, standortübergreifend
    assert inspections.weekly_mail(monday) == 1
    m = fake_smtp.sent[0]
    assert m["Subject"] == "[Strippenwerk] Prüffristen und Verträge: 1 Punkte"
    body = m.get_body(preferencelist=("plain",)).get_content()
    assert "Rahmenvertrag USV (–): läuft aus am 2026-12-31" in body and "alle Standorte" in body and "V-9" not in body
