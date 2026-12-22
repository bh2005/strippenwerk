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
