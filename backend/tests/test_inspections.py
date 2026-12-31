"""Wartungs- und Prüffristen: Prüfpläne an Geräten, Fälligkeit, Protokolle, Rechte (Standort und Sonderbereich), Übersicht, Wochenmail."""
import os
from datetime import date, datetime, timedelta, timezone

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
    base = {"interval_months": 12, "remind_days": 30, "active": 1, "first_due": None, "last_done": None, "open_defects": 0}
    assert evaluate(base, today)["status"] == "never"
    assert evaluate({**base, "first_due": "2027-06-01"}, today)["status"] == "ok"
    assert evaluate({**base, "last_done": "2025-12-01"}, today) | {} == {"next_due": "2026-12-01", "days_left": -28, "status": "overdue", "defects_open": False}
    assert evaluate({**base, "last_done": "2026-01-15"}, today)["status"] == "due"
    assert evaluate({**base, "last_done": "2026-12-01", "open_defects": 2}, today) == {"next_due": "2027-12-01", "days_left": 337, "status": "ok",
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


def test_defects_tracking(client, admin, lab):
    today = date.today()
    found = (today - timedelta(days=20)).isoformat()
    pid = _plan(client, admin, lab["ups"]).json()["id"]
    r = client.post(f"/api/inspections/{pid}/records", headers=admin, json={
        "done_on": found, "result": "defects", "defects": "- Batterie 3 schwach\n\n2) Lüfter laut",
        "defects_due": (today - timedelta(days=1)).isoformat(), "defects_assignee": "USV-Service"})
    a, b = r.json()["defects"]
    assert [a["title"], b["title"]] == ["Batterie 3 schwach", "Lüfter laut"] and a["overdue"] and a["assignee"] == "USV-Service"
    # eine spätere Prüfung ohne Mängel schließt nichts von selbst
    r = client.post(f"/api/inspections/{pid}/records", headers=admin, json={"done_on": today.isoformat()})
    assert r.json()["defects_open"]
    url = f"/api/inspections/defects/{a['id']}"
    assert client.post(url + "/resolve", headers=admin, json={"done_on": (today - timedelta(days=30)).isoformat()}).status_code == 400
    assert client.post(url + "/resolve", headers=admin, json={"done_on": (today + timedelta(days=1)).isoformat()}).status_code == 400
    r = client.post(url + "/resolve", headers=admin, json={"done_on": today.isoformat(), "done_by": "Hr. Meier", "note": "getauscht"})
    assert r.json()["defects_open"] and r.json()["defects"][-1]["done_by"] == "Hr. Meier"
    assert client.post(url + "/resolve", headers=admin, json={"done_on": today.isoformat()}).status_code == 409
    r = client.put(f"/api/inspections/defects/{b['id']}", headers=admin, json={"clear_due": True, "assignee": "Haustechnik"})
    assert r.json()["defects"][0]["due_on"] is None and not r.json()["defects"][0]["overdue"]
    ov = client.get("/api/inspections/defects", headers=admin).json()
    assert [x["title"] for x in ov["items"]] == ["Lüfter laut"] and ov["counts"] == {"open": 1, "overdue": 0, "done": 1}
    assert client.get("/api/inspections/defects", headers=admin, params={"state": "done"}).json()["items"][0]["hostname"] == "usv-1"
    assert client.get("/api/inspections/defects", headers=admin, params={"state": "x"}).status_code == 400
    r = client.post(f"/api/inspections/defects/{b['id']}/resolve", headers=admin, json={"done_on": today.isoformat()})
    assert not r.json()["defects_open"]
    assert client.post(url + "/reopen", headers=admin).json()["defects_open"]


def test_defect_rights_and_cascade(client, admin, lab):
    from app import db
    pid = _plan(client, admin, lab["bmz"]).json()["id"]
    r = client.post(f"/api/inspections/{pid}/records", headers=admin,
                    json={"done_on": date.today().isoformat(), "result": "failed", "defects": "Melder 4 defekt"}).json()
    did, rid = r["defects"][0]["id"], r["records"][0]["id"]
    client.post("/api/users", headers=admin, json={"username": "planer", "password": "Passwort-123", "roles": [],
                                                   "scopes": [{"role": "planer", "site_id": lab["s1"]}]})
    h = login(client, "planer", "Passwort-123")
    assert client.put(f"/api/inspections/defects/{did}", headers=h, json={"assignee": "x"}).status_code == 403
    assert [x["can_edit"] for x in client.get("/api/inspections/defects", headers=h).json()["items"]] == [False]
    assert client.delete(f"/api/inspections/records/{rid}", headers=admin).status_code == 200
    assert db.row("SELECT COUNT(*) AS n FROM inspection_defects")["n"] == 0


def test_migration_takes_over_old_records(client, admin, lab):
    from app import db
    pid = _plan(client, admin, lab["ups"]).json()["id"]
    pid2 = _plan(client, admin, lab["srv"]).json()["id"]
    for plan_id, done_on, result, text in ((pid, "2025-01-10", "defects", "alt, erledigt"), (pid, "2026-01-10", "ok", ""),
                                           (pid2, "2026-02-01", "failed", "noch offen")):
        db.execute("INSERT INTO inspection_records(plan_id, done_on, result, defects, created_at) VALUES (?,?,?,?,0)", (plan_id, done_on, result, text))
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "migrations", "0070_inspection_defects.sql")
    sql = open(path, encoding="utf-8").read()
    db.execute(sql[sql.index("INSERT INTO inspection_defects"):].rstrip().rstrip(";"))
    rows = {r["title"]: r["done_on"] for r in db.rows("SELECT title, done_on FROM inspection_defects")}
    assert rows == {"alt, erledigt": "2026-01-10", "noch offen": None}


def test_weekly_mail_lists_open_defects(client, admin, lab, fake_smtp, monkeypatch):  # noqa: F811
    from app import db, inspections, notifications
    monkeypatch.setattr(notifications, "SEND_IN_BACKGROUND", False)
    client.put("/api/admin/mail", headers=admin, json={"enabled": True, "host": "mail.example.test", "port": 25, "from_addr": "opp@example.test"})
    db.execute("UPDATE users SET email = 'admin@example.test' WHERE username = 'admin'")
    pid = _plan(client, admin, lab["ups"]).json()["id"]
    client.post(f"/api/inspections/{pid}/records", headers=admin,
                json={"done_on": date.today().isoformat(), "result": "defects", "defects": "Tür klemmt", "defects_assignee": "Schlosser"})
    assert inspections.weekly_mail(force=True) == 1
    mail = fake_smtp.sent[-1]
    assert mail["Subject"] == "[Strippenwerk] Prüffristen und Mängel: 1 Punkte"
    assert "W1 usv-1: Tür klemmt (ohne Frist, Schlosser)" in mail.get_body(preferencelist=("plain",)).get_content()


def test_downtime_in_checkmk(client, admin, lab, monkeypatch):
    from app import checkmk_api
    calls = []

    def fake(cfg, method, path, body=None, headers=None, timeout=15):
        calls.append(body)
        return (404, {"detail": "unknown host"}) if body["host_name"] == "srv-1" else (204, None)
    monkeypatch.setattr(checkmk_api, "request", fake)
    pid = _plan(client, admin, lab["ups"], title="USV-Wartung").json()["id"]
    listing = lambda: client.get("/api/inspections", headers=admin, params={"object_type": "device", "object_id": lab["ups"]}).json()  # noqa: E731
    assert not listing()["downtime_available"]
    body = {"start": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(), "hours": 2, "device_ids": [lab["ups"]]}
    assert client.post(f"/api/inspections/{pid}/downtime", headers=admin, json=body).status_code == 409      # nicht eingerichtet
    client.put("/api/admin/checkmk-api", headers=admin, json={"enabled": True, "api_url": "http://cmk.example.test/s", "user": "u", "secret": "s"})
    assert listing()["downtime_available"]
    r = client.post(f"/api/inspections/{pid}/downtime", headers=admin, json=body)
    assert r.status_code == 200 and r.json() == {"set": ["usv-1"], "failed": []}
    assert calls[0]["downtime_type"] == "host" and calls[0]["comment"] == "USV-Wartung (Strippenwerk, admin)"
    post = lambda **kw: client.post(f"/api/inspections/{pid}/downtime", headers=admin, json={**body, **kw}).status_code  # noqa: E731
    assert post(device_ids=[lab["srv"]]) == 400 and post(start="2020-01-01T10:00:00Z") == 400 and post(start="2030-01-01T10:00:00") == 400
    deal = client.post("/api/contracts", headers=admin, json={"title": "USV", "site_id": lab["s1"]}).json()["id"]
    for d in ("ups", "srv"):
        assert client.post(f"/api/contracts/{deal}/objects", headers=admin, json={"object_type": "device", "object_id": lab[d]}).status_code < 300
    client.put(f"/api/inspections/{pid}", headers=admin, json={"contract_id": deal})
    devs = client.get(f"/api/inspections/{pid}/downtime", headers=admin).json()["devices"]
    assert [(d["hostname"], d["own"]) for d in devs] == [("usv-1", True), ("srv-1", False)]
    r = client.post(f"/api/inspections/{pid}/downtime", headers=admin, json={**body, "device_ids": [lab["ups"], lab["srv"]]}).json()
    assert r["set"] == ["usv-1"] and r["failed"][0]["host_name"] == "srv-1"
