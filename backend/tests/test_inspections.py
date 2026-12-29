"""Wartungs- und Prüffristen: Prüfpläne an Geräten, Fälligkeit, Protokolle, Rechte (Standort und Sonderbereich), Übersicht, Wochenmail."""
from datetime import date, timedelta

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
    return {"s1": s1, "s2": s2, "ups": dev("usv-1", "ups", l1), "bmz": dev("bmz-1", "fire_panel", l1), "sw": dev("sw-1", "switch", l2),
            "srv": dev("srv-1", "server", l1)}


def _plan(client, h, obj, **kw):
    body = {"object_type": "device", "object_id": obj, "title": "Jahresprüfung", "interval_months": 12, **kw}
    return client.post("/api/inspections", headers=h, json=body)


def test_add_months_clamps_to_month_end():
    from app.inspections import add_months
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert add_months(date(2026, 11, 15), 3) == date(2027, 2, 15)
    assert add_months(date(2026, 5, 10), 24) == date(2028, 5, 10)


def test_evaluate_status():
    from app.inspections import evaluate
    today = date(2026, 12, 29)
    base = {"interval_months": 12, "remind_days": 30, "active": 1, "first_due": None, "last_done": None, "last_result": None}
    assert evaluate(base, today)["status"] == "never"
    assert evaluate({**base, "first_due": "2027-06-01"}, today)["status"] == "ok"
    assert evaluate({**base, "last_done": "2025-12-01"}, today) | {} == {"next_due": "2026-12-01", "days_left": -28, "status": "overdue", "defects_open": False}
    assert evaluate({**base, "last_done": "2026-01-15"}, today)["status"] == "due"
    assert evaluate({**base, "last_done": "2026-12-01", "last_result": "defects"}, today) == {"next_due": "2027-12-01", "days_left": 337, "status": "ok",
                                                                                              "defects_open": True}
    assert evaluate({**base, "active": 0}, today)["status"] == "inactive"


def test_plan_lifecycle(client, admin, lab):
    r = _plan(client, admin, lab["ups"], kind="maintenance", standard="Herstellervorgabe", contractor="USV-Service GmbH")
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["status"] == "never" and p["next_due"] is None and p["records"] == []
    pid = p["id"]
    last_year = (date.today() - timedelta(days=400)).isoformat()
    r = client.post(f"/api/inspections/{pid}/records", headers=admin, json={"done_on": last_year, "done_by": "Hr. Meier"})
    assert r.status_code == 201 and r.json()["status"] == "overdue" and r.json()["last_done"] == last_year
    r = client.post(f"/api/inspections/{pid}/records", headers=admin, json={"done_on": date.today().isoformat(), "result": "defects",
                                                                           "defects": "Batterie 3 schwach"})
    got = r.json()
    assert got["status"] == "ok" and got["defects_open"] and [x["result"] for x in got["records"]] == ["defects", "ok"]
    lst = client.get("/api/inspections", headers=admin, params={"object_type": "device", "object_id": lab["ups"]}).json()
    assert lst["can_plan"] and lst["can_record"] and lst["plans"][0]["record_count"] == 2
    r = client.put(f"/api/inspections/{pid}", headers=admin, json={"interval_months": 6, "active": False})
    assert r.json()["interval_months"] == 6 and r.json()["status"] == "inactive"
    rid = got["records"][0]["id"]
    assert client.delete(f"/api/inspections/records/{rid}", headers=admin).json()["records"][0]["result"] == "ok"
    assert client.delete(f"/api/inspections/{pid}", headers=admin).json() == {"ok": True}
    assert client.get("/api/inspections", headers=admin, params={"object_type": "device", "object_id": lab["ups"]}).json()["plans"] == []


def test_validation(client, admin, lab):
    assert _plan(client, admin, lab["ups"], kind="x").status_code == 400
    assert _plan(client, admin, lab["ups"], interval_months=0).status_code == 422
    assert _plan(client, admin, 9999).status_code == 404
    assert client.post("/api/inspections", headers=admin, json={"object_type": "rack", "object_id": 1, "title": "x", "interval_months": 1}).status_code == 400
    pid = _plan(client, admin, lab["ups"]).json()["id"]
    rec = lambda **kw: client.post(f"/api/inspections/{pid}/records", headers=admin, json={"done_on": date.today().isoformat(), **kw})  # noqa: E731
    assert rec(result="bad").status_code == 400
    assert rec(result="failed").status_code == 400                                            # Mängel beschreiben
    assert client.post(f"/api/inspections/{pid}/records", headers=admin,
                       json={"done_on": (date.today() + timedelta(days=1)).isoformat()}).status_code == 400   # Zukunft
    assert client.post("/api/inspections/9999/records", headers=admin, json={"done_on": "2026-01-01"}).status_code == 404


def test_plans_vanish_with_the_device(client, admin, lab):
    from app import db
    pid = _plan(client, admin, lab["srv"]).json()["id"]
    client.post(f"/api/inspections/{pid}/records", headers=admin, json={"done_on": date.today().isoformat()})
    assert client.delete(f"/api/devices/{lab['srv']}", headers=admin).status_code == 200
    assert db.row("SELECT COUNT(*) AS n FROM inspection_plans")["n"] == 0
    assert db.row("SELECT COUNT(*) AS n FROM inspection_records")["n"] == 0


def test_rights_site_role_and_area(client, admin, lab):
    def user(name, roles=(), scopes=(), areas=()):
        client.post("/api/users", headers=admin, json={"username": name, "password": "Passwort-123", "roles": list(roles), "areas": list(areas),
                                                       "scopes": [{"role": r, "site_id": s} for r, s in scopes]})
        return login(client, name, "Passwort-123")
    tech = user("tech", scopes=[("techniker", lab["s1"])])
    planer = user("planer", scopes=[("planer", lab["s1"])])
    sec_planer = user("secplaner", scopes=[("planer", lab["s1"])], areas=["security"])
    fremd = user("fremd", scopes=[("planer", lab["s2"])])

    assert _plan(client, tech, lab["ups"]).status_code == 403                                 # Techniker: keine Pläne
    pid = _plan(client, planer, lab["srv"]).json()["id"]
    assert client.post(f"/api/inspections/{pid}/records", headers=tech, json={"done_on": date.today().isoformat()}).status_code == 201
    assert _plan(client, fremd, lab["srv"]).status_code == 404                                # anderer Standort: unsichtbar

    r = _plan(client, planer, lab["bmz"], standard="DIN 14675")                               # Sicherheitstechnik ohne Freigabe
    assert r.status_code == 403 and "Sicherheitstechnik" in r.json()["detail"]
    assert _plan(client, sec_planer, lab["bmz"]).status_code == 201
    lst = client.get("/api/inspections", headers=planer, params={"object_type": "device", "object_id": lab["bmz"]}).json()
    assert len(lst["plans"]) == 1 and not lst["can_plan"] and not lst["can_record"]           # lesen ja, ändern nein

    ov = client.get("/api/inspections/overview", headers=fremd).json()
    assert ov["items"] == []
    assert {x["hostname"] for x in client.get("/api/inspections/overview", headers=planer).json()["items"]} == {"srv-1", "bmz-1"}


def test_overview_order_filters_and_counts(client, admin, lab):
    today = date.today()
    a = _plan(client, admin, lab["ups"], title="USV-Wartung").json()["id"]
    client.post(f"/api/inspections/{a}/records", headers=admin, json={"done_on": (today - timedelta(days=400)).isoformat()})     # überfällig
    _plan(client, admin, lab["sw"], title="DGUV V3", first_due=(today + timedelta(days=10)).isoformat())                         # bald fällig
    _plan(client, admin, lab["srv"], title="Sichtprüfung", first_due=(today + timedelta(days=200)).isoformat())                  # ok
    _plan(client, admin, lab["bmz"], title="BMA Inspektion", kind="expert")                                                       # nie geprüft
    ov = client.get("/api/inspections/overview", headers=admin).json()
    assert [x["title"] for x in ov["items"]] == ["USV-Wartung", "BMA Inspektion", "DGUV V3", "Sichtprüfung"]
    assert ov["counts"] == {"overdue": 1, "due": 1, "never": 1, "ok": 1, "inactive": 0}
    att = client.get("/api/inspections/overview", headers=admin, params={"status": "attention"}).json()
    assert len(att["items"]) == 3 and att["counts"]["ok"] == 1
    assert [x["title"] for x in client.get("/api/inspections/overview", headers=admin, params={"site_id": lab["s2"]}).json()["items"]] == ["DGUV V3"]
    assert [x["title"] for x in client.get("/api/inspections/overview", headers=admin, params={"kind": "expert"}).json()["items"]] == ["BMA Inspektion"]
    assert [x["title"] for x in client.get("/api/inspections/overview", headers=admin, params={"q": "usv-1"}).json()["items"]] == ["USV-Wartung"]
    assert client.get("/api/inspections/overview", headers=admin, params={"status": "bad"}).status_code == 400


def test_weekly_mail_per_site(client, admin, lab, fake_smtp, monkeypatch):  # noqa: F811
    from app import db, inspections, notifications
    monkeypatch.setattr(notifications, "SEND_IN_BACKGROUND", False)
    client.put("/api/admin/mail", headers=admin, json={"enabled": True, "host": "mail.example.test", "port": 25, "from_addr": "opp@example.test",
                                                       "public_url": "https://pw.example.test"})
    db.execute("UPDATE users SET email = 'admin@example.test' WHERE username = 'admin'")
    client.post("/api/users", headers=admin, json={"username": "lager", "password": "Passwort-123", "roles": [], "email": "lager@example.test",
                                                   "scopes": [{"role": "admin", "site_id": lab["s2"]}]})
    db.execute("UPDATE users SET email = 'lager@example.test' WHERE username = 'lager'")
    monday, tuesday = date(2026, 11, 23), date(2026, 11, 24)
    assert inspections.weekly_mail(monday) == 0                                                # nichts fällig
    db.put_settings({"inspection_report_week": ""})
    _plan(client, admin, lab["ups"], title="USV-Wartung")                                     # W1, nie geprüft
    _plan(client, admin, lab["sw"], title="DGUV V3", first_due="2026-11-01")                  # W2, überfällig
    assert inspections.weekly_mail(tuesday) == 0 and fake_smtp.sent == []                      # nur montags
    assert inspections.weekly_mail(monday) == 2
    by_to = {m["To"]: m for m in fake_smtp.sent}
    assert by_to["admin@example.test"]["Subject"] == "[Strippenwerk] Prüffristen: 2 Prüfungen fällig"
    lager = by_to["lager@example.test"].get_body(preferencelist=("plain",)).get_content()
    assert "W2 sw-1: DGUV V3 (Prüfung), fällig 2026-11-01" in lager and "usv-1" not in lager and "https://pw.example.test/inspections" in lager
    assert inspections.weekly_mail(monday) == 0                                                # einmal je Woche
    client.put("/auth/me/notifications", headers=login(client, "lager", "Passwort-123"), json={"inspection_due": False})
    assert inspections.weekly_mail(monday, force=True) == 1                                    # abbestellt
