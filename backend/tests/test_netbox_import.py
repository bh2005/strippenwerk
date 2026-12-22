"""NetBox-Import per Datei-Upload (CSV „All data“ und API-JSON)."""
import json

DEVICES = """name,role,manufacturer,device_type,status,site,location,rack,position,face,serial,primary_ip4,description
sw-core-01,Core Switch,Cisco,C9300-48P,active,Werk Nord,Serverraum,Rack A,10,front,SN1,10.0.0.10/24,Kern
pp-a-01,Patch Panel,Generic,PP24,active,Werk Nord,Serverraum,Rack A,20,front,,,
srv-01,Server,Dell,R740,planned,Werk Nord,Serverraum,Rack A,22,front,,,
trafo-1,Transformer,Siemens,GEAFOL,active,Werk Nord,Trafostation,,,,,,
"""
RACKS = "name,site,location,u_height,status\nRack A,Werk Nord,Serverraum,24,active\n"
DTYPES = "manufacturer,model,slug,u_height,is_full_depth\nCisco,C9300-48P,c9300,1,true\nDell,R740,r740,2,true\nGeneric,PP24,pp24,1,false\n"
IFACES = "device,name,type,description\nsw-core-01,Gi1/0/1,1000base-t,Uplink\nsw-core-01,Gi1/0/2,1000base-t,\nsw-core-01,Te1/1/1,10gbase-x-sfpp,\nsw-core-01,Vlan1,virtual,\nsrv-01,eth0,1000base-t,\n"
FRONT = "device,name,type,rear_port,rear_port_position\npp-a-01,1,8p8c,RP1,1\npp-a-01,2,8p8c,RP2,1\n"
REAR = "device,name,type,positions\npp-a-01,RP1,8p8c,1\npp-a-01,RP2,8p8c,1\n"
CABLES = ("side_a_device,side_a_type,side_a_name,side_b_device,side_b_type,side_b_name,type,status,label,color,length,length_unit\n"
          "sw-core-01,dcim.interface,Gi1/0/1,pp-a-01,dcim.frontport,1,cat6,connected,K-1,aa1409,3,m\n"
          "srv-01,dcim.interface,eth0,pp-a-01,dcim.rearport,RP2,cat6a,planned,K-2,,300,cm\n"
          "sw-core-01,dcim.interface,Gi1/0/9,pp-a-01,dcim.frontport,2,cat6,connected,K-X,,,\n")


def files(**kw):
    return [("files", (n, d.encode(), "text/csv")) for n, d in kw.items()]


def upload(client, admin, dry=True, **extra):
    fl = files(**{"devices.csv": DEVICES, "racks.csv": RACKS, "device_types.csv": DTYPES, "interfaces.csv": IFACES,
                  "front_ports.csv": FRONT, "rear_ports.csv": REAR, "cables.csv": CABLES})
    return client.post("/api/import/netbox", headers=admin, files=fl, data={"dry_run": str(dry).lower(), "atomic": "false", **extra})


def test_dry_run_changes_nothing(client, admin):
    r = upload(client, admin, True)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["applied"] is False and {f["kind"] for f in j["files"]} == {"devices", "racks", "device_types", "interfaces", "front_ports", "rear_ports", "cables"}
    assert j["stats"]["created"] == 4
    assert client.get("/api/devices", headers=admin).json()["total"] == 0


def test_apply_and_idempotent(client, admin):
    r = upload(client, admin, False)
    j = r.json()
    assert r.status_code == 200 and j["applied"] is True, r.text
    ex = j["extra"]
    assert ex["racks"] == 1 and ex["positions"] == 3 and ex["peers"] == 2
    assert ex["cables"]["created"] == 2 and ex["cables"]["errors"] == 1                      # K-X: Port Gi1/0/9 gibt es nicht
    assert "Gi1/0/9" in ex["items"][0]["message"]
    devs = {d["hostname"]: d for d in client.get("/api/devices", headers=admin, params={"limit": 50}).json()["items"]}
    assert devs["sw-core-01"]["type"] == "switch" and devs["pp-a-01"]["type"] == "patchpanel" and devs["srv-01"]["type"] == "server"
    assert devs["trafo-1"]["type"] == "transformer" and devs["srv-01"]["status"] == "planned"
    d = client.get(f"/api/devices/{devs['srv-01']['id']}", headers=admin).json()
    assert d["rack_position"] == 22 and d["height_u"] == 2 and d["mgmt_ip"] == ""
    sw = client.get(f"/api/devices/{devs['sw-core-01']['id']}", headers=admin).json()
    assert sw["mgmt_ip"] == "10.0.0.10" and sw["rack_position"] == 10
    ports = {p["name"]: p for p in sw["ports"]}
    assert "Vlan1" not in ports and ports["Te1/1/1"]["medium"] == "SFP+" and ports["Te1/1/1"]["speed_mbps"] == 10000 and ports["Gi1/0/1"]["speed_mbps"] == 1000
    assert ports["Gi1/0/1"]["cable"]["cable_label"] == "K-1" and ports["Gi1/0/1"]["cable"]["color"] == "#aa1409" and ports["Gi1/0/1"]["cable"]["length_m"] == 3
    pp = client.get(f"/api/devices/{devs['pp-a-01']['id']}", headers=admin).json()
    pn = {p["name"]: p for p in pp["ports"]}
    assert set(pn) == {"1", "1-back", "2", "2-back"} and pn["1"]["peer_port"]["name"] == "1-back" if "peer_port" in pn["1"] else True
    assert pn["2-back"]["cable"]["cable_label"] == "K-2" and pn["2-back"]["cable"]["length_m"] == 3.0 and pn["2-back"]["cable"]["cable_type"] == "Cat6A"
    # zweiter Lauf: nichts Neues, Kabel unverändert
    j2 = upload(client, admin, False).json()
    assert j2["stats"]["created"] == 0 and j2["extra"]["cables"]["created"] == 0 and j2["extra"]["cables"]["unchanged"] == 2


def test_atomic_rolls_back_everything(client, admin):
    fl = files(**{"devices.csv": DEVICES, "interfaces.csv": IFACES, "cables.csv": CABLES})
    r = client.post("/api/import/netbox", headers=admin, files=fl, data={"dry_run": "false", "atomic": "true"})
    j = r.json()
    assert j["applied"] is False and j["extra"]["cables"]["errors"] >= 1
    assert client.get("/api/devices", headers=admin).json()["total"] == 0


def test_api_json_and_type_map(client, admin):
    dev = {"results": [{"name": "x-1", "role": {"name": "Zeitgeber", "slug": "z"}, "device_type": {"model": "M1", "manufacturer": {"name": "Meinberg"}},
                        "site": {"name": "S1"}, "status": {"value": "active"}, "serial": "7"}]}
    cab = {"results": [{"a_terminations": [{"object_type": "dcim.interface", "object": {"name": "eth0", "device": {"name": "x-1"}}}],
                        "b_terminations": [{"object_type": "dcim.interface", "object": {"name": "eth0", "device": {"name": "x-2"}}}],
                        "type": "cat6", "label": "J-1", "status": {"value": "connected"}}]}
    ifc = {"results": [{"device": {"name": "x-1"}, "name": "eth0", "type": {"value": "1000base-t"}}, {"device": {"name": "x-2"}, "name": "eth0", "type": {"value": "1000base-t"}}]}
    dev["results"].append({"name": "x-2", "role": {"name": "Zeitgeber"}, "device_type": {"model": "M1", "manufacturer": {"name": "Meinberg"}}, "site": {"name": "S1"}})
    fl = [("files", (n, json.dumps(d).encode(), "application/json")) for n, d in (("d.json", dev), ("i.json", ifc), ("c.json", cab))]
    r = client.post("/api/import/netbox", headers=admin, files=fl, data={"dry_run": "false", "type_map": json.dumps({"zeitgeber": "timeserver"})})
    j = r.json()
    assert r.status_code == 200 and j["applied"] and j["extra"]["cables"]["created"] == 1, r.text
    devs = {d["hostname"]: d for d in client.get("/api/devices", headers=admin, params={"limit": 50}).json()["items"]}
    assert devs["x-1"]["type"] == "timeserver" and devs["x-1"]["vendor"] == "Meinberg"


def test_errors(client, admin):
    r = client.post("/api/import/netbox", headers=admin, files=files(**{"x.csv": "a,b\n1,2\n"}))
    assert r.status_code == 400 and "nicht erkannt" in r.json()["detail"]
    r = client.post("/api/import/netbox", headers=admin, files=files(**{"i.csv": IFACES}))
    assert r.status_code == 400 and "Geräte" in r.json()["detail"]
    r = client.post("/api/import/netbox", headers=admin, files=files(**{"d.csv": DEVICES}), data={"type_map": json.dumps({"a": "nope"})})
    assert r.status_code == 400


# ── 0.45.0: Tags und eigene Felder aus dem NetBox-Export ───────────────────────

def test_tags_and_custom_fields_imported(client, admin):
    client.post("/api/custom-fields", headers=admin, json={"key": "kostenstelle", "label": "Kostenstelle", "applies_to": ["device", "cable"]})
    client.post("/api/custom-fields", headers=admin, json={"key": "zahl", "label": "Zahl", "field_type": "number", "applies_to": ["device"]})
    client.post("/api/tags", headers=admin, json={"name": "Brandschutz"})
    devices = ("name,role,manufacturer,device_type,status,site,location,rack,position,face,serial,primary_ip4,description,tags,cf_kostenstelle,cf_zahl,cf_unbekannt\n"
               "sw-core-01,Core Switch,Cisco,C9300-48P,active,Werk Nord,Serverraum,Rack A,10,front,SN1,10.0.0.10/24,Kern,\"Brandschutz,Neu\",4711,abc,x\n"
               "pp-a-01,Patch Panel,Generic,PP24,active,Werk Nord,Serverraum,Rack A,20,front,,,,,,,\n"
               "srv-01,Server,Dell,R740,planned,Werk Nord,Serverraum,Rack A,22,front,,,,,,,\n")
    cables = CABLES.replace("length_unit\n", "length_unit,tags,cf_kostenstelle\n").replace("3,m\n", "3,m,Neu,99\n", 1)
    fl = files(**{"devices.csv": devices, "racks.csv": RACKS, "device_types.csv": DTYPES, "interfaces.csv": IFACES, "front_ports.csv": FRONT,
                  "rear_ports.csv": REAR, "cables.csv": cables})
    dry = client.post("/api/import/netbox", headers=admin, files=fl, data={"dry_run": "true", "atomic": "false"}).json()
    assert dry["extra"]["tags_new"] == 1 and client.get("/api/tags", headers=admin).json()[0]["count"] == 0       # Trockenlauf ändert nichts
    r = client.post("/api/import/netbox", headers=admin, files=fl, data={"dry_run": "false", "atomic": "false"})
    ex = r.json()["extra"]
    assert ex["tags_new"] == 1 and ex["tags_set"] >= 3 and ex["fields_set"] == 2                                  # Tag „Neu“ neu; Feldwert „abc“ ist keine Zahl
    assert any("cf_unbekannt".replace("cf_", "") in w and "gibt es nicht" in w for w in ex["warnings"])
    assert any("Zahl" in w and "übersprungen" in w for w in ex["warnings"])
    d = client.get("/api/devices", headers=admin, params={"q": "sw-core"}).json()["items"][0]
    m = client.get(f"/api/meta/device/{d['id']}", headers=admin).json()
    assert sorted(t["name"] for t in m["tags"]) == ["Brandschutz", "Neu"]
    assert {f["key"]: f["value"] for f in m["fields"]} == {"kostenstelle": "4711", "zahl": None}
    k1 = [c for c in client.get("/api/cables", headers=admin, params={"fixed": False}).json() if c["cable_label"] == "K-1"][0]
    mc = client.get(f"/api/meta/cable/{k1['id']}", headers=admin).json()
    assert [t["name"] for t in mc["tags"]] == ["Neu"] and mc["fields"][0]["value"] == "99"
    # zweiter Lauf: keine neuen Tags, Zuordnungen bleiben (idempotent)
    ex2 = client.post("/api/import/netbox", headers=admin, files=fl, data={"dry_run": "false", "atomic": "false"}).json()["extra"]
    assert ex2["tags_new"] == 0 and ex2["tags_set"] == 0
    # JSON aus der REST-API
    js = [{"name": "api-sw", "device_type": {"model": "C9300-48P", "manufacturer": {"name": "Cisco"}}, "role": {"name": "Switch"}, "site": {"name": "Werk Nord"},
           "status": {"value": "active"}, "tags": [{"name": "Api-Tag", "slug": "api-tag"}], "custom_fields": {"kostenstelle": "77", "leer": None}}]
    j = client.post("/api/import/netbox", headers=admin, files=[("files", ("d.json", json.dumps(js).encode(), "application/json"))], data={"dry_run": "false", "atomic": "false"})
    assert j.status_code == 200 and j.json()["extra"]["tags_set"] == 1 and j.json()["extra"]["fields_set"] == 1
