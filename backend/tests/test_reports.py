"""Berichtsvorlagen: CSV und PDF mit festen Spalten, Filter, Rechte, gespeicherte Filter für Aufträge und WAN."""
import pytest

from conftest import login


@pytest.fixture()
def world(client, admin):
    out = {}
    for code in ("A", "B"):
        s = client.post("/api/sites", headers=admin, json={"code": code, "name": f"Standort {code}"}).json()
        loc = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "rack", "name": f"R-{code}", "rack_units": 20}).json()
        out[code] = {"site": s["id"], "loc": loc["id"]}
    for host, typ, code in (("sw-a1", "switch", "A"), ("sw-a2", "switch", "A"), ("fw-b1", "firewall", "B")):
        client.post("/api/devices", headers=admin, json={"hostname": host, "type": typ, "location_id": out[code]["loc"], "vendor": "Acme"})
    return out


def _csv(r):
    assert r.status_code == 200, r.text
    text = r.content.decode("utf-8-sig")
    return [l.split(";") for l in text.strip().splitlines()]


def test_datasets_and_adhoc_csv(client, admin, world):
    ds = {d["key"]: d for d in client.get("/api/reports/datasets", headers=admin).json()}
    assert set(ds) == {"devices", "cables", "workorders", "wan"} and "hostname" in {c["key"] for c in ds["devices"]["columns"]}
    r = client.post("/api/reports/run", headers=admin, json={"dataset": "devices", "columns": ["hostname", "type", "vendor"], "format": "csv"})
    rows = _csv(r)
    assert rows[0] == ["Hostname", "Typ", "Hersteller"] and [x[0] for x in rows[1:]] == ["fw-b1", "sw-a1", "sw-a2"]
    assert "attachment" in r.headers["content-disposition"] and r.headers["content-disposition"].endswith('.csv"')
    # Filter wirkt, unbekannte Filter entfallen
    f = _csv(client.post("/api/reports/run", headers=admin, json={"dataset": "devices", "columns": ["hostname"], "params": {"type": "switch", "unsinn": "x"}}))
    assert [x[0] for x in f[1:]] == ["sw-a1", "sw-a2"]
    # Standardspalten, wenn keine gewählt sind
    d = _csv(client.post("/api/reports/run", headers=admin, json={"dataset": "devices"}))
    assert d[0][:3] == ["Hostname", "Typ", "Status"]


def test_csv_formula_injection_is_defused(client, admin, world):
    client.post("/api/devices", headers=admin, json={"hostname": "=cmd", "type": "switch", "location_id": world["A"]["loc"]})
    rows = _csv(client.post("/api/reports/run", headers=admin, json={"dataset": "devices", "columns": ["hostname"], "params": {"q": "cmd"}}))
    assert rows[1][0] == "'=cmd"


def test_pdf(client, admin, world):
    r = client.post("/api/reports/run", headers=admin, json={"dataset": "devices", "columns": ["hostname", "type", "location"], "format": "pdf", "title": "Geräteliste"})
    assert r.status_code == 200 and r.content[:4] == b"%PDF" and r.headers["content-type"] == "application/pdf"
    assert client.post("/api/reports/run", headers=admin, json={"dataset": "devices", "format": "xlsx"}).status_code == 400


def test_tags_and_custom_fields_as_columns(client, admin, world):
    tag = client.post("/api/tags", headers=admin, json={"name": "kritisch"}).json()["id"]
    client.post("/api/custom-fields", headers=admin, json={"key": "owner", "label": "Eigentümer", "applies_to": ["device"]})
    did = client.get("/api/devices", headers=admin, params={"q": "sw-a1"}).json()["items"][0]["id"]
    client.put(f"/api/meta/device/{did}", headers=admin, json={"tags": [tag], "fields": {"owner": "Netz"}})
    cols = {c["key"] for c in client.get("/api/reports/datasets", headers=admin).json()[0]["columns"]}
    assert {"tags", "cf:owner"} <= cols
    rows = _csv(client.post("/api/reports/run", headers=admin, json={"dataset": "devices", "columns": ["hostname", "tags", "cf:owner"], "params": {"q": "sw-a"}}))
    assert rows[0] == ["Hostname", "Tags", "Eigentümer"] and rows[1] == ["sw-a1", "kritisch", "Netz"] and rows[2] == ["sw-a2", "", ""]
    assert client.post("/api/reports/run", headers=admin, json={"dataset": "devices", "columns": ["cf:gibtsnicht"]}).status_code == 400


def test_templates_crud_and_run(client, admin, world):
    body = {"name": "Switches", "dataset": "devices", "params": {"type": "switch"}, "columns": ["hostname", "location"], "format": "csv"}
    t = client.post("/api/reports", headers=admin, json=body)
    assert t.status_code == 201 and t.json()["columns"] == ["hostname", "location"] and t.json()["dataset_label"] == "Geräte"
    assert client.post("/api/reports", headers=admin, json=body).status_code == 409
    rows = _csv(client.get(f"/api/reports/{t.json()['id']}/run", headers=admin))
    assert [x[0] for x in rows[1:]] == ["sw-a1", "sw-a2"] and rows[1][1] == "A / R-A"
    pdf = client.get(f"/api/reports/{t.json()['id']}/run", headers=admin, params={"format": "pdf"})
    assert pdf.content[:4] == b"%PDF"
    up = client.put(f"/api/reports/{t.json()['id']}", headers=admin, json={**body, "params": {"type": "firewall"}, "format": "pdf"})
    assert up.status_code == 200 and up.json()["params"] == {"type": "firewall"} and up.json()["format"] == "pdf"
    assert client.post("/api/reports", headers=admin, json={**body, "name": "X", "dataset": "nix"}).status_code == 400
    assert client.post("/api/reports", headers=admin, json={**body, "name": "X", "columns": ["gibtsnicht"]}).status_code == 400
    assert client.delete(f"/api/reports/{t.json()['id']}", headers=admin).status_code == 200
    assert client.get(f"/api/reports/{t.json()['id']}/run", headers=admin).status_code == 404


def test_other_datasets(client, admin, world):
    a, b = world["A"]["site"], world["B"]["site"]
    client.post("/api/wan", headers=admin, json={"name": "MPLS A-B", "technology": "mpls", "site_a_id": a, "site_b_id": b, "provider": "Telco"})
    client.post("/api/workorders", headers=admin, json={"title": "Umzug", "location_id": world["A"]["loc"]})
    w = _csv(client.post("/api/reports/run", headers=admin, json={"dataset": "wan", "columns": ["name", "provider", "site_a"]}))
    assert w[1][0] == "MPLS A-B" and w[1][1] == "Telco" and w[1][2].startswith("A")
    o = _csv(client.post("/api/reports/run", headers=admin, json={"dataset": "workorders", "columns": ["number", "title", "location", "progress"]}))
    assert o[1][1] == "Umzug" and o[1][2] == "R-A" and o[1][3] == "0/0"
    ids = [d["id"] for d in client.get("/api/devices", headers=admin).json()["items"]]
    assert len(ids) == 3
    pa = client.get("/api/devices", headers=admin, params={"q": "sw-a1"}).json()["items"][0]
    pb = client.get("/api/devices", headers=admin, params={"q": "sw-a2"}).json()["items"][0]
    p1 = client.post(f"/api/devices/{pa['id']}/ports", headers=admin, json={"name": "1"}).json()["id"]
    p2 = client.post(f"/api/devices/{pb['id']}/ports", headers=admin, json={"name": "1"}).json()["id"]
    client.put(f"/api/ports/{p1}/cable", headers=admin, json={"port_b_id": p2, "cable_label": "K-1"})
    c = _csv(client.post("/api/reports/run", headers=admin, json={"dataset": "cables", "columns": ["label", "device_a", "port_a", "device_b"], "params": {"fixed": False}}))
    assert c[1] == ["K-1", "sw-a1", "1", "sw-a2"]


def test_rights(client, admin, world):
    a = world["A"]["site"]
    client.post("/api/users", headers=admin, json={"username": "nuraa", "password": "Passwort-123", "roles": [], "areas": [], "scopes": [{"role": "planer", "site_id": a}]})
    h = login(client, "nuraa", "Passwort-123")
    rows = _csv(client.post("/api/reports/run", headers=h, json={"dataset": "devices", "columns": ["hostname"]}))
    assert [x[0] for x in rows[1:]] == ["sw-a1", "sw-a2"]                                     # fw-b1 steht an Standort B
    assert "wan" not in {d["key"] for d in client.get("/api/reports/datasets", headers=h).json()}   # WAN ist Sonderbereich
    assert client.post("/api/reports/run", headers=h, json={"dataset": "wan"}).status_code == 403
    # geteilte Vorlage: Admin gibt frei, Planer führt mit eigenen Rechten aus, ändern darf er sie nicht
    t = client.post("/api/reports", headers=admin, json={"name": "Alle Geräte", "dataset": "devices", "columns": ["hostname"], "shared": True}).json()
    assert client.post("/api/reports", headers=h, json={"name": "Meine", "dataset": "devices", "shared": True}).status_code == 403
    mine = client.post("/api/reports", headers=h, json={"name": "Privat", "dataset": "devices"}).json()
    assert {x["name"] for x in client.get("/api/reports", headers=h).json()} == {"Alle Geräte", "Privat"}
    assert [x[0] for x in _csv(client.get(f"/api/reports/{t['id']}/run", headers=h))[1:]] == ["sw-a1", "sw-a2"]
    assert client.put(f"/api/reports/{t['id']}", headers=h, json={"name": "x", "dataset": "devices"}).status_code == 403
    assert client.delete(f"/api/reports/{t['id']}", headers=h).status_code == 403
    assert client.get(f"/api/reports/{mine['id']}/run", headers=admin).status_code == 404       # fremde private Vorlage unsichtbar


def test_saved_filters_for_workorders_and_wan(client, admin):
    for view in ("workorders", "wan"):
        r = client.post("/api/saved-filters", headers=admin, json={"view": view, "name": "mein", "params": {"status": "draft"}})
        assert r.status_code == 201, r.text
        assert [f["name"] for f in client.get("/api/saved-filters", headers=admin, params={"view": view}).json()] == ["mein"]


# ── 0.47.0: wiederkehrender E-Mail-Versand ─────────────────────────────────────

import smtplib
from datetime import datetime


class FakeSMTP:
    sent: list = []
    fail = False

    def __init__(self, host, port, timeout=None, context=None):
        pass

    def __enter__(self):
        if FakeSMTP.fail:
            raise smtplib.SMTPConnectError(421, "nicht erreichbar")
        return self

    def __exit__(self, *a):
        return False

    def starttls(self, context=None):
        pass

    def login(self, u, p):
        pass

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


@pytest.fixture()
def smtp(monkeypatch):
    from app import mailer
    FakeSMTP.sent, FakeSMTP.fail = [], False
    monkeypatch.setattr(mailer, "smtp_class", lambda: FakeSMTP)
    mailer._sent.clear()
    return FakeSMTP


def _mail_on(client, admin, **kw):
    r = client.put("/api/admin/mail", headers=admin, json={"enabled": True, "host": "mail.example.test", "port": 25, "from_addr": "opp@example.test", **kw})
    assert r.status_code == 200, r.text


def test_slots():
    from app.report_schedule import last_slot, next_slot
    mon = datetime(2026, 12, 21, 12, 0)                                   # Montag
    assert last_slot("daily", "06:00", 0, 1, mon) == datetime(2026, 12, 21, 6, 0)
    assert last_slot("daily", "18:00", 0, 1, mon) == datetime(2026, 12, 20, 18, 0)
    assert last_slot("weekly", "06:00", 0, 1, mon) == datetime(2026, 12, 21, 6, 0)           # heute Montag, schon vorbei
    assert last_slot("weekly", "13:00", 0, 1, mon) == datetime(2026, 12, 14, 13, 0)          # heute noch nicht -> letzte Woche
    assert last_slot("weekly", "06:00", 4, 1, mon) == datetime(2026, 12, 18, 6, 0)           # Freitag davor
    assert last_slot("monthly", "06:00", 0, 15, mon) == datetime(2026, 12, 15, 6, 0)
    assert last_slot("monthly", "06:00", 0, 25, mon) == datetime(2026, 11, 25, 6, 0)
    assert last_slot("monthly", "06:00", 0, 1, datetime(2026, 1, 1, 5, 0)) == datetime(2025, 12, 1, 6, 0)
    assert next_slot("daily", "06:00", 0, 1, mon) == datetime(2026, 12, 22, 6, 0)
    assert next_slot("weekly", "06:00", 0, 1, mon) == datetime(2026, 12, 28, 6, 0)
    assert next_slot("monthly", "06:00", 0, 1, mon) == datetime(2027, 1, 1, 6, 0)


def test_schedule_validation(client, admin, world, smtp):
    base = {"name": "Wöchentlich", "dataset": "devices", "columns": ["hostname"], "format": "csv"}
    assert client.post("/api/reports", headers=admin, json={**base, "schedule": "daily", "recipients": ["a@example.test"]}).status_code == 409          # Mail nicht eingerichtet
    _mail_on(client, admin, allowed_domains=["example.test"])
    assert client.post("/api/reports", headers=admin, json={**base, "schedule": "daily"}).status_code == 400                                          # ohne Empfänger
    assert client.post("/api/reports", headers=admin, json={**base, "schedule": "hourly", "recipients": ["a@example.test"]}).status_code == 400
    assert client.post("/api/reports", headers=admin, json={**base, "schedule": "daily", "send_time": "25:00", "recipients": ["a@example.test"]}).status_code == 400
    assert client.post("/api/reports", headers=admin, json={**base, "schedule": "daily", "recipients": ["a@fremd.test"]}).status_code == 403          # Domain nicht freigegeben
    assert client.post("/api/reports", headers=admin, json={**base, "schedule": "daily", "recipients": ["kein-mail"]}).status_code == 400
    ok = client.post("/api/reports", headers=admin, json={**base, "schedule": "weekly", "weekday": 2, "send_time": "07:30", "recipients": ["a@example.test", "b@example.test"]})
    assert ok.status_code == 201, ok.text
    j = ok.json()
    assert j["schedule"] == "weekly" and j["recipients"] == ["a@example.test", "b@example.test"] and j["next_send"] and j["last_status"] == ""


def test_send_now_and_due_run(client, admin, world, smtp):
    from app import report_schedule
    _mail_on(client, admin)
    t = client.post("/api/reports", headers=admin, json={"name": "Täglich", "dataset": "devices", "columns": ["hostname", "type"], "format": "csv",
                                                           "schedule": "daily", "send_time": "06:00", "recipients": ["a@example.test"]}).json()
    # Sofort senden
    r = client.post(f"/api/reports/{t['id']}/send", headers=admin)
    assert r.status_code == 200 and "1 Empfänger" in r.json()["status"], r.text
    msg = smtp.sent[-1]
    assert msg["To"] == "a@example.test" and "Täglich" in msg["Subject"]
    att = list(msg.iter_attachments())[0]
    assert att.get_filename().startswith("Täglich-") and att.get_filename().endswith(".csv")
    assert b"sw-a1" in att.get_content().encode() if isinstance(att.get_content(), str) else b"sw-a1" in att.get_content()
    smtp.sent.clear()
    # Zeitplan: frisch angelegt -> nichts nachholen, morgen früh ist fällig
    now = datetime.now()
    assert report_schedule.run_due(now) == 0 and smtp.sent == []
    tomorrow = now.replace(hour=7, minute=0) + __import__("datetime").timedelta(days=1)
    assert report_schedule.run_due(tomorrow) == 1 and len(smtp.sent) == 1
    assert report_schedule.run_due(tomorrow) == 0                                                  # je Termin nur einmal
    st = [x for x in client.get("/api/reports", headers=admin).json() if x["id"] == t["id"]][0]
    assert st["last_status"].startswith("ok:") and st["last_sent_at"]
    # Fehler beim Senden: wird vermerkt, nicht wiederholt
    smtp.fail = True
    later = tomorrow + __import__("datetime").timedelta(days=1)
    assert report_schedule.run_due(later) == 1
    st = [x for x in client.get("/api/reports", headers=admin).json() if x["id"] == t["id"]][0]
    assert st["last_status"].startswith("Fehler:")
    assert report_schedule.run_due(later) == 0


def test_send_uses_owner_rights_and_stops_for_inactive_owner(client, admin, world, smtp):
    from app import report_schedule
    _mail_on(client, admin)
    a = world["A"]["site"]
    client.post("/api/users", headers=admin, json={"username": "owner_a", "password": "Passwort-123", "roles": [], "areas": [], "scopes": [{"role": "admin", "site_id": a}]})
    h = login(client, "owner_a", "Passwort-123")
    t = client.post("/api/reports", headers=h, json={"name": "Nur A", "dataset": "devices", "columns": ["hostname"], "recipients": ["x@example.test"]}).json()
    assert client.post(f"/api/reports/{t['id']}/send", headers=h).status_code == 200
    body = list(smtp.sent[-1].iter_attachments())[0].get_content()
    body = body if isinstance(body, str) else body.decode("utf-8-sig")
    assert "sw-a1" in body and "fw-b1" not in body                                                 # Rechte des Eigentümers, nicht des Admins
    # Fremde dürfen nicht senden, Administrator schon
    assert client.post(f"/api/reports/{t['id']}/send", headers=admin).status_code == 200
    other = client.post("/api/reports", headers=admin, json={"name": "Admin privat", "dataset": "devices", "recipients": ["x@example.test"]}).json()
    assert client.post(f"/api/reports/{other['id']}/send", headers=h).status_code == 404            # nicht sichtbar
    # Eigentümer deaktiviert -> Zeitplan sendet nicht mehr
    sched = client.put(f"/api/reports/{t['id']}", headers=h, json={"name": "Nur A", "dataset": "devices", "columns": ["hostname"], "recipients": ["x@example.test"],
                                                                   "schedule": "daily", "send_time": "06:00"})
    assert sched.status_code == 200
    uid = [u for u in client.get("/api/users", headers=admin).json() if u["username"] == "owner_a"][0]["id"]
    client.put(f"/api/users/{uid}", headers=admin, json={"active": False})
    smtp.sent.clear()
    tomorrow = datetime.now().replace(hour=7, minute=0) + __import__("datetime").timedelta(days=1)
    assert report_schedule.run_due(tomorrow) == 1 and smtp.sent == []
    from app import db
    assert "nicht (mehr) aktiv" in db.row("SELECT last_status FROM report_templates WHERE id = ?", (t["id"],))["last_status"]


def test_send_without_mail_or_recipients(client, admin, world, smtp):
    t = client.post("/api/reports", headers=admin, json={"name": "Ohne", "dataset": "devices", "columns": ["hostname"]}).json()
    assert client.post(f"/api/reports/{t['id']}/send", headers=admin).status_code == 409           # Mail nicht eingerichtet
    _mail_on(client, admin)
    assert client.post(f"/api/reports/{t['id']}/send", headers=admin).status_code == 400           # keine Empfänger
