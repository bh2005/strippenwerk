"""LAN als geschützter Bereich: Ohne Freigabe sind Netzdetails verborgen, frei/belegt bleibt erkennbar, Strom bleibt bearbeitbar."""
import json

import pytest


def _setup(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "LN", "name": "LN"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "R"}).json()["id"]

    def dev(name, typ, ip=""):
        r = client.post("/api/devices", headers=admin, json={"hostname": name, "type": typ, "location_id": room, "mgmt_ip": ip, "serial": "SER-" + name})
        assert r.status_code == 201, r.text
        return r.json()["id"]

    def port(did, name, medium="RJ45", descr=""):
        r = client.post(f"/api/devices/{did}/ports", headers=admin, json={"name": name, "medium": medium, "description": descr})
        assert r.status_code == 201, r.text
        return r.json()["id"]

    def cable(a, b, label, ctype="Cat6"):
        r = client.put(f"/api/ports/{a}/cable", headers=admin, json={"port_b_id": b, "cable_label": label, "cable_type": ctype})
        assert r.status_code in (200, 201), r.text

    core, acc = dev("CORE-1", "switch", "10.0.0.1"), dev("ACC-1", "switch", "10.0.0.2")
    sps, pdu, pp = dev("SPS-1", "plc"), dev("PDU-1", "pdu"), dev("PP-1", "patchpanel")
    ids = {"core": core, "acc": acc, "sps": sps, "pdu": pdu, "pp": pp,
           "core1": port(core, "Te1", descr="Backbone nach ACC-1"), "core2": port(core, "Te2"),
           "acc1": port(acc, "Te1"), "acc2": port(acc, "Gi1", descr="SPS Halle"), "acc3": port(acc, "Gi2"),
           "accpwr": port(acc, "PSU1", "C14"), "pdu1": port(pdu, "C13-1", "C13"),
           "sps1": port(sps, "X1"), "pp1": port(pp, "1"), "pp2": port(pp, "2")}
    cable(ids["core1"], ids["acc1"], "BACKBONE-GEHEIM")
    cable(ids["acc2"], ids["sps1"], "K-SPS")
    cable(ids["accpwr"], ids["pdu1"], "K-STROM", "Strom C13/C14")
    return ids, room


def _token(client, admin, lan, areas=()):
    r = client.post("/api/tokens", headers=admin, json={"name": f"t-{lan}-{'-'.join(areas)}", "scope": "write", "areas": list(areas), "lan": lan})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def _ports(client, h, did):
    r = client.get(f"/api/devices/{did}/ports", headers=h)
    assert r.status_code == 200, r.text
    return {p["name"]: p for p in r.json()}


def test_hidden_details_but_occupancy_visible(client, admin):
    ids, _ = _setup(client, admin)
    h = _token(client, admin, False, ["ot"])
    d = client.get(f"/api/devices/{ids['acc']}", headers=h).json()
    assert (d["hostname"], d["mgmt_ip"], d["serial"]) == ("ACC-1", "", "")           # Name sichtbar, Details nicht
    p = _ports(client, h, ids["acc"])
    assert p["Te1"]["cable"] and p["Gi1"]["cable"] and p["Gi2"]["cable"] is None       # belegt / frei erkennbar
    assert p["Te1"]["cable"]["device_hostname"] == "LAN (verborgen)"
    assert p["Te1"]["cable"]["cable_label"] == "" and p["Gi1"]["description"] == ""
    assert p["PSU1"]["cable"]["device_hostname"] == "PDU-1"                           # Strom bleibt sichtbar
    assert p["PSU1"]["cable"]["cable_label"] == "K-STROM"
    own = _ports(client, h, ids["sps"])["X1"]["cable"]                                # eigenes Gerät: verbunden, aber nicht wohin
    assert own["device_hostname"] == "LAN (verborgen)"


def test_nothing_leaks_through_lists_search_paths_exports(client, admin):
    ids, _ = _setup(client, admin)
    h = _token(client, admin, False)
    urls = ["/api/devices", "/api/cables", "/api/cables/export.csv?fixed=false", "/api/stats", "/api/search?q=CORE", "/api/search?q=10.0.0",
            "/api/search?q=BACKBONE", f"/api/ports/{ids['core1']}/path", f"/api/ports/{ids['acc1']}/path", f"/api/ports/{ids['sps1']}/path"]
    for url in urls:
        r = client.get(url, headers=h)
        assert r.status_code == 200, (url, r.text)
        for secret in ("BACKBONE-GEHEIM", "Backbone nach", "10.0.0.1", "10.0.0.2", "SER-CORE-1", "K-SPS"):
            assert secret not in r.text.replace('"q":"BACKBONE"', ""), (url, secret)
    names = [d["hostname"] for d in client.get("/api/devices", headers=h).json()["items"]]
    assert "LAN (verborgen)" not in names and "CORE-1" in names
    assert "CORE-1" not in client.get(f"/api/ports/{ids['acc1']}/path", headers=h).text
    for url in ("/api/devices/-1", "/api/devices/-1/ports", "/api/ports/-1/path"):
        assert client.get(url, headers=h).status_code == 404, url
    for url in ("/api/vlans", "/api/compare", "/api/cable-history", "/api/cleanup"):
        assert client.get(url, headers=h).status_code == 403, url


def test_with_lan_everything_visible(client, admin):
    ids, _ = _setup(client, admin)
    h = _token(client, admin, True)
    assert client.get(f"/api/devices/{ids['acc']}", headers=h).json()["mgmt_ip"] == "10.0.0.2"
    assert _ports(client, h, ids["acc"])["Te1"]["cable"]["device_hostname"] == "CORE-1"
    assert "BACKBONE-GEHEIM" in client.get("/api/cables", headers=h).text
    assert client.get("/api/devices", headers=admin).json()["total"] == 5


def test_write_guard(client, admin):
    ids, room = _setup(client, admin)
    h = _token(client, admin, False)
    assert client.delete(f"/api/devices/{ids['acc']}", headers=h).status_code == 403
    assert client.post("/api/devices", headers=h, json={"hostname": "NEU", "type": "switch", "location_id": room}).status_code == 403
    assert client.put(f"/api/ports/{ids['acc3']}/cable", headers=h, json={"port_b_id": ids["pp1"], "cable_label": "X", "cable_type": "Cat6"}).status_code == 403
    assert client.put(f"/api/ports/{ids['acc2']}/cable", headers=h, json={"port_b_id": None}).status_code == 403
    # Patchfeld und Stromversorgung des Switches bleiben bearbeitbar
    assert client.put(f"/api/ports/{ids['pp1']}/cable", headers=h, json={"port_b_id": ids["pp2"], "cable_label": "P", "cable_type": "Cat6"}).status_code in (200, 201)
    r = client.put(f"/api/ports/{ids['accpwr']}/cable", headers=h, json={"port_b_id": None})
    assert r.status_code in (200, 204), r.text


def test_ot_switch_belongs_to_ot(client, admin):
    _, room = _setup(client, admin)
    r = client.post("/api/devices", headers=admin, json={"hostname": "SCHRANK-SW", "type": "ot_switch", "location_id": room, "mgmt_ip": "10.9.9.9"})
    assert r.status_code == 201, r.text
    did = r.json()["id"]
    elektriker, nur_lan = _token(client, admin, False, ["ot"]), _token(client, admin, True)
    assert client.get(f"/api/devices/{did}", headers=elektriker).json()["mgmt_ip"] == "10.9.9.9"
    assert client.post(f"/api/devices/{did}/ports", headers=elektriker, json={"name": "P1", "medium": "RJ45"}).status_code == 201
    assert client.get(f"/api/devices/{did}", headers=nur_lan).status_code == 200
    assert client.delete(f"/api/devices/{did}", headers=nur_lan).status_code == 403
    assert "SCHRANK-SW" in client.get("/api/ot/equipment", headers=elektriker).text


def test_user_lan_flag(client, admin):
    r = client.post("/api/users", headers=admin, json={"username": "elektro", "password": "Elektro-Passwort-123!", "roles": ["techniker"], "areas": ["ot"], "lan": False})
    assert r.status_code == 201, r.text
    assert r.json()["lan"] is False
    uid = r.json()["id"]
    assert client.put(f"/api/users/{uid}", headers=admin, json={"full_name": "E"}).json()["lan"] is False   # bleibt ohne Angabe
    assert client.put(f"/api/users/{uid}", headers=admin, json={"lan": True}).json()["lan"] is True
    r = client.post("/api/users", headers=admin, json={"username": "netz", "password": "Netzwerk-Passwort-123!", "roles": ["viewer"]})
    assert r.json()["lan"] is True                                                                          # Standard: mit LAN


def test_every_get_endpoint_survives_the_filter(client, admin):
    """Jeder lesende Endpunkt muss mit den gefilterten Sichten laufen und darf nichts Verborgenes ausgeben."""
    from app.main import app
    ids, room = _setup(client, admin)
    wo = client.post("/api/workorders", headers=admin, json={"title": "WO", "site_id": 1})
    assert client.post("/api/journal", headers=admin, json={"object_type": "device", "object_id": ids["core"], "comment": "GEHEIM-JOURNAL"}).status_code in (200, 201)
    h = _token(client, admin, False, ["wan", "telephony", "energy", "ot", "building", "security"])
    fill = {"did": ids["acc"], "pid": ids["acc1"], "lid": room, "location_id": room, "wid": wo.json().get("id", 1), "sid": 1}
    crashed, leaked, checked = [], [], 0
    # Über das OpenAPI-Schema statt app.routes: ab FastAPI 0.16x stehen eingebundene Router dort nicht mehr flach drin
    paths = sorted(p for p, ops in app.openapi()["paths"].items() if "get" in ops and p.startswith("/api/"))
    for path in paths:
        url = path
        for k, v in fill.items():
            url = url.replace("{%s}" % k, str(v))
        if "{" in url or url.startswith(("/api/admin", "/api/checkmk", "/api/openplan", "/api/integrations")):
            continue
        try:
            r = client.get(url, headers=h)
        except Exception as e:                                   # TestClient reicht Serverfehler als Ausnahme durch
            crashed.append((url, repr(e)[:200]))
            continue
        checked += 1
        if r.status_code >= 500:
            crashed.append((url, r.status_code))
        for secret in ("BACKBONE-GEHEIM", "Backbone nach", "10.0.0.1", "10.0.0.2", "SER-CORE-1", "GEHEIM-JOURNAL"):
            if secret in r.text:
                leaked.append((url, secret))
    for url in (f"/api/journal?object_type=device&object_id={ids['core']}", f"/api/labels?device_id={ids['core']}", f"/api/labels?device_id={ids['acc']}"):
        r = client.get(url, headers=h)
        assert r.status_code < 500, (url, r.text)
        for secret in ("BACKBONE-GEHEIM", "GEHEIM-JOURNAL"):
            assert secret not in r.text, (url, secret)
    assert not crashed, crashed
    assert not leaked, leaked
    assert checked > 40, checked


def test_fiber_trunk_between_patch_panels_hidden(client, admin):
    ids, room = _setup(client, admin)

    def panel(name, medium):
        did = client.post("/api/devices", headers=admin, json={"hostname": name, "type": "patchpanel", "location_id": room}).json()["id"]
        return did, [client.post(f"/api/devices/{did}/ports", headers=admin, json={"name": str(i), "medium": medium}).json()["id"] for i in (1, 2, 3)]

    a, ap = panel("LWL-A", "LWL")
    b, bp = panel("LWL-B", "LWL")
    r = client.put(f"/api/ports/{ap[0]}/cable", headers=admin, json={"port_b_id": bp[0], "cable_label": "TRUNK-GEHEIM", "cable_type": "LWL-SM-OS2"})
    assert r.status_code in (200, 201), r.text
    h = _token(client, admin, False)
    p = _ports(client, h, a)
    assert p["1"]["cable"]["device_hostname"] == "LAN (verborgen)" and p["2"]["cable"] is None     # belegt / frei
    for url in ("/api/cables", f"/api/ports/{ap[0]}/path", f"/api/devices/{a}/ports", "/api/search?q=TRUNK"):
        text = client.get(url, headers=h).text.replace('"q":"TRUNK"', "")
        assert "TRUNK-GEHEIM" not in text, url
    assert "LWL-B" not in client.get(f"/api/ports/{ap[0]}/path", headers=h).text
    # ändern gesperrt, neue Glasfaserstrecke ebenfalls
    assert client.put(f"/api/ports/{ap[0]}/cable", headers=h, json={"port_b_id": None}).status_code == 403
    assert client.put(f"/api/ports/{ap[1]}/cable", headers=h, json={"port_b_id": bp[1], "cable_label": "N", "cable_type": "LWL-SM-OS2"}).status_code == 403
    # Kupfer zwischen Patchfeldern (siehe _setup) bleibt sichtbar und bearbeitbar
    r = client.put(f"/api/ports/{ids['pp1']}/cable", headers=h, json={"port_b_id": ids["pp2"], "cable_label": "KUPFER", "cable_type": "Cat6"})
    assert r.status_code in (200, 201), r.text
    assert "KUPFER" in client.get("/api/cables", headers=h).text
    # mit LAN alles sichtbar
    assert "TRUNK-GEHEIM" in client.get("/api/cables", headers=_token(client, admin, True)).text
