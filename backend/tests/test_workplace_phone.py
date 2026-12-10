"""Telefon am Arbeitsplatz: PoE an Ports, PoE-Vorrang im Assistenten, neues/vorhandenes Telefon, PC dahinter, Durchwahl, Anschlussübersicht."""
from conftest import login, make_user
from test_workplace import OVR, lab, wiz  # noqa: F401  (Fixture)


def confirm(client, admin, wid):
    for act in ("submit", "approve", "start"):
        assert client.post(f"/api/workorders/{wid}/transition/{act}", headers=admin, json=OVR).status_code == 200
    for it in client.get(f"/api/workorders/{wid}", headers=admin).json()["items"]:
        assert client.post(f"/api/workorders/{wid}/items/{it['id']}/execute", headers=admin, json={"item_status": "done"}).status_code == 200
    for act in ("finish", "confirm"):
        r = client.post(f"/api/workorders/{wid}/transition/{act}", headers=admin, json=OVR)
        assert r.status_code == 200, r.text


def block(client, admin, lab):
    r = client.post("/api/numbers/blocks", headers=admin, json={"site_id": lab["site"], "prefix": "+49 6181 1234", "range_from": 0, "range_to": 99})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def set_poe(client, admin, port_id, name, poe):
    r = client.put(f"/api/ports/{port_id}", headers=admin, json={"name": name, "medium": "RJ45", "poe": poe})
    assert r.status_code == 200 and r.json()["poe"] == poe, r.text


def test_poe_on_ports(client, admin, lab):
    set_poe(client, admin, lab["sw"]["Gi2"], "Gi2", "at")
    assert client.put(f"/api/ports/{lab['sw']['Gi2']}", headers=admin, json={"name": "Gi2", "poe": "xx"}).status_code in (400, 422)
    r = client.post(f"/api/devices/{lab['sw']['id']}/ports/bulk", headers=admin, json={"prefix": "Ge", "count": 2, "poe": "bt"})
    assert r.status_code == 201
    ports = {p["name"]: p["poe"] for p in client.get(f"/api/devices/{lab['sw']['id']}/ports", headers=admin).json()}
    assert ports["Ge1"] == "bt" and ports["Gi1"] == ""


def test_phone_prefers_poe_and_warns(client, admin, lab):
    set_poe(client, admin, lab["sw"]["Gi2"], "Gi2", "at")
    plain = wiz(client, admin, outlet_port_id=lab["do1"]["1"], dry_run=True).json()
    assert plain["switch_port"]["label"] == "sw-e2:Gi1"                                   # ohne Telefon: wie bisher
    d = wiz(client, admin, outlet_port_id=lab["do1"]["1"], new_phone={"hostname": "tel-217"}, dry_run=True).json()
    assert d["switch_port"]["label"] == "sw-e2:Gi2" and d["candidates"][0]["poe"] == "at"   # Telefon: PoE zuerst
    assert any("Telefon tel-217 einbauen (neu)" == i["text"] for i in d["items"]) and d["items"][-1]["text"] == "do-2.17:1 ↔ tel-217:LAN (Telefon)"
    assert any("Voice-VLAN" in w for w in d["warnings"]) is False                          # ohne Konfiguration keine VLAN-Warnung
    d = wiz(client, admin, outlet_port_id=lab["do1"]["1"], new_phone={"hostname": "tel-217"}, switch_port_id=lab["sw"]["Gi1"],
            cfg={"port_mode": "access", "access_vid": 10}, dry_run=True).json()
    assert len(d["warnings"]) == 2 and "kein PoE" in d["warnings"][0] and "Voice-VLAN" in d["warnings"][1]


def test_new_phone_with_pc_behind_and_number(client, admin, lab):
    set_poe(client, admin, lab["sw"]["Gi2"], "Gi2", "at")
    bid = block(client, admin, lab)
    client.put(f"/api/numbers/blocks/{bid}/ext/1", headers=admin, json={"status": "reserved", "holder": "für Neue"})
    r = wiz(client, admin, outlet_port_id=lab["do1"]["1"], profile_id=lab["profile"], new_phone={"hostname": "tel-217", "vendor": "Unify", "model": "CP400"},
            endpoint_port_id=lab["pc"]["eth0"], pc_behind_phone=True, number={"block_id": bid, "extension": 1, "holder": "Erika Müller"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["number"] == {"number": "+49 6181 1234-1", "holder": "Erika Müller"} and d["warnings"] == []
    items = client.get(f"/api/workorders/{d['workorder']['id']}", headers=admin).json()["items"]
    assert [i["action"] for i in items] == ["install_device", "connect", "connect", "connect"]
    phone = items[0]["device"]
    assert phone["hostname"] == "tel-217" and phone["status"] == "planned"
    assert (items[2]["port_a"]["device_hostname"], items[2]["port_b"]["name"]) == ("do-2.17", "LAN")
    assert (items[3]["port_a"]["name"], items[3]["port_b"]["name"]) == ("PC", "eth0")
    n = client.get(f"/api/numbers/by-device/{phone['id']}", headers=admin).json()
    assert n[0]["number"] == "+49 6181 1234-1" and n[0]["holder"] == "Erika Müller" and n[0]["status"] == "assigned"
    confirm(client, admin, d["workorder"]["id"])
    info = client.get(f"/api/wizards/phone/{phone['id']}", headers=admin).json()
    assert info["status"] == "active" and info["outlet"]["label"] == "do-2.17:1" and info["switch_port"]["label"] == "sw-e2:Gi2"
    assert info["voice_vid"] == 30 and info["poe"] == "at" and info["pc"]["label"] == "pc-1:eth0" and info["warnings"] == []
    assert info["numbers"][0]["number"] == "+49 6181 1234-1"
    lst = client.get("/api/numbers/phones", headers=admin).json()
    assert [p["hostname"] for p in lst] == ["tel-217"] and lst[0]["switch_port"]["label"] == "sw-e2:Gi2"
    # an der jetzt belegten Dose kann kein zweites Telefon gesteckt werden
    other = client.post("/api/devices", headers=admin, json={"hostname": "tel-alt", "type": "phone"}).json()["id"]
    client.post(f"/api/devices/{other}/ports", headers=admin, json={"name": "LAN"})
    r = wiz(client, admin, outlet_port_id=lab["do1"]["1"], phone_device_id=other, dry_run=True)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "port_busy" and "tel-217:LAN" in r.json()["detail"]["message"]

def test_phone_errors(client, admin, lab):
    bid = block(client, admin, lab)
    base = {"outlet_port_id": lab["do1"]["1"]}
    assert wiz(client, admin, **base, number={"block_id": bid, "extension": 5, "holder": "x"}).status_code == 400          # ohne Telefon
    assert wiz(client, admin, **base, new_phone={"hostname": "sw-e2"}).status_code == 409                                 # Hostname vergeben
    assert wiz(client, admin, **base, phone_device_id=lab["sw"]["id"]).status_code == 400                                 # kein Telefon
    assert wiz(client, admin, **base, new_phone={"hostname": "t1"}, endpoint_port_id=lab["pc"]["eth0"]).status_code == 400  # PC nicht hinter Telefon
    bare = client.post("/api/devices", headers=admin, json={"hostname": "tel-ohne", "type": "phone"}).json()["id"]
    assert wiz(client, admin, **base, phone_device_id=bare).status_code == 400                                            # ohne Ports
    client.put(f"/api/numbers/blocks/{bid}/ext/5", headers=admin, json={"holder": "Schon weg"})
    r = wiz(client, admin, **base, new_phone={"hostname": "t2"}, number={"block_id": bid, "extension": 5, "holder": "x"})
    assert r.status_code == 409 and "bereits vergeben" in r.json()["detail"]
    assert wiz(client, admin, **base, new_phone={"hostname": "t3"}, number={"block_id": bid, "extension": 500, "holder": "x"}).status_code == 422
    # Planer ohne Freigabe „Telefonie“: Telefon ja, Durchwahl nein
    make_user(client, admin, "pl", roles=("planer",))
    h = login(client, "pl", "Passwort-123")
    assert wiz(client, h, **base, new_phone={"hostname": "t4"}, dry_run=True).status_code == 200
    assert wiz(client, h, **base, new_phone={"hostname": "t4"}, number={"block_id": bid, "extension": 6, "holder": "x"}, dry_run=True).status_code == 403
    assert client.get("/api/numbers/phones", headers=h).status_code == 403
