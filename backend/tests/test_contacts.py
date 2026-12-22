"""Kontakte und Rollen: Verzeichnis, Verknüpfung an Standort/Rack/WAN, Rechte je Standort."""
import pytest

from conftest import login


@pytest.fixture()
def world(client, admin):
    out = {}
    for code in ("A", "B", "C"):
        s = client.post("/api/sites", headers=admin, json={"code": code, "name": f"Standort {code}"}).json()
        loc = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "rack", "name": f"R-{code}", "rack_units": 20}).json()
        out[code] = {"site": s["id"], "loc": loc["id"]}
    return out


def _contact(client, h, name="Erika Muster", **kw):
    r = client.post("/api/contacts", headers=h, json={"name": name, "org": "Telco", "email": "e.muster@example.com", **kw})
    assert r.status_code == 201, r.text
    return r.json()


def _user(client, admin, name, role, site, areas=()):
    client.post("/api/users", headers=admin, json={"username": name, "password": "Passwort-123", "roles": [], "areas": list(areas),
                                                   "scopes": [{"role": role, "site_id": site}]})
    return login(client, name, "Passwort-123")


def test_directory_crud_and_validation(client, admin):
    c = _contact(client, admin)
    assert c["name"] == "Erika Muster" and c["links"] == 0 and c["active"] is True
    assert client.post("/api/contacts", headers=admin, json={"name": "erika muster", "org": "telco"}).status_code == 409      # Name+Organisation eindeutig
    assert client.post("/api/contacts", headers=admin, json={"name": "X", "email": "kein-mail"}).status_code == 400
    assert client.post("/api/contacts", headers=admin, json={"name": "   "}).status_code == 400
    up = client.put(f"/api/contacts/{c['id']}", headers=admin, json={"name": "Erika Muster", "org": "Telco", "phone": "0561 123", "active": False})
    assert up.status_code == 200 and up.json()["phone"] == "0561 123" and up.json()["active"] is False
    assert client.get("/api/contacts", headers=admin).json() == []                                                            # inaktive nur mit all
    assert len(client.get("/api/contacts", headers=admin, params={"all": True}).json()) == 1
    assert client.put("/api/contacts/9999", headers=admin, json={"name": "x"}).status_code == 404
    assert client.delete(f"/api/contacts/{c['id']}", headers=admin).status_code == 200
    assert client.delete(f"/api/contacts/{c['id']}", headers=admin).status_code == 404


def test_link_site_rack_wan(client, admin, world):
    c = _contact(client, admin)
    w = client.post("/api/wan", headers=admin, json={"name": "MPLS A-B", "site_a_id": world["A"]["site"], "site_b_id": world["B"]["site"]}).json()
    for typ, oid, role in (("site", world["A"]["site"], "Ansprechpartner vor Ort"), ("location", world["A"]["loc"], "Schlüssel"), ("wan", w["id"], "Störungsmeldung")):
        r = client.post(f"/api/contact-links/{typ}/{oid}", headers=admin, json={"contact_id": c["id"], "role": role})
        assert r.status_code == 201, r.text
        assert r.json()["name"] == "Erika Muster" and r.json()["role"] == role
        got = client.get(f"/api/contact-links/{typ}/{oid}", headers=admin).json()
        assert got["can_write"] is True and [l["role"] for l in got["links"]] == [role]
    dup = client.post(f"/api/contact-links/wan/{w['id']}", headers=admin, json={"contact_id": c["id"], "role": "Störungsmeldung"})
    assert dup.status_code == 409
    assert client.post(f"/api/contact-links/wan/{w['id']}", headers=admin, json={"contact_id": c["id"], "role": "Vertrag"}).status_code == 201   # andere Rolle ok
    assert client.get("/api/contacts/roles", headers=admin).json() == ["Ansprechpartner vor Ort", "Schlüssel", "Störungsmeldung", "Vertrag"]
    objs = client.get(f"/api/contacts/{c['id']}/objects", headers=admin).json()
    assert {(o["object_type"], o["label"]) for o in objs} == {("site", "Standort A"), ("location", "R-A"), ("wan", "MPLS A-B")}
    assert client.get("/api/contacts", headers=admin).json()[0]["links"] == 4
    assert client.post("/api/contact-links/auto/1", headers=admin, json={"contact_id": c["id"]}).status_code == 400
    assert client.post("/api/contact-links/site/9999", headers=admin, json={"contact_id": c["id"]}).status_code == 404
    assert client.post(f"/api/contact-links/site/{world['A']['site']}", headers=admin, json={"contact_id": 9999}).status_code == 400


def test_unlink_and_delete_contact_removes_links(client, admin, world):
    c = _contact(client, admin)
    lid = client.post(f"/api/contact-links/site/{world['A']['site']}", headers=admin, json={"contact_id": c["id"], "role": "A"}).json()["id"]
    client.post(f"/api/contact-links/site/{world['A']['site']}", headers=admin, json={"contact_id": c["id"], "role": "B"})
    assert client.delete(f"/api/contact-links/{lid}", headers=admin).status_code == 200
    assert client.delete(f"/api/contact-links/{lid}", headers=admin).status_code == 404
    assert len(client.get(f"/api/contact-links/site/{world['A']['site']}", headers=admin).json()["links"]) == 1
    client.delete(f"/api/contacts/{c['id']}", headers=admin)
    assert client.get(f"/api/contact-links/site/{world['A']['site']}", headers=admin).json()["links"] == []


def test_inactive_contact_cannot_be_linked(client, admin, world):
    c = _contact(client, admin)
    client.put(f"/api/contacts/{c['id']}", headers=admin, json={"name": "Erika Muster", "org": "Telco", "active": False})
    assert client.post(f"/api/contact-links/site/{world['A']['site']}", headers=admin, json={"contact_id": c["id"]}).status_code == 400


def test_rights_per_site(client, admin, world):
    c = _contact(client, admin)
    w = client.post("/api/wan", headers=admin, json={"name": "A-B", "site_a_id": world["A"]["site"], "site_b_id": world["B"]["site"]}).json()
    client.post(f"/api/contact-links/wan/{w['id']}", headers=admin, json={"contact_id": c["id"], "role": "Vertrag"})
    client.post(f"/api/contact-links/site/{world['C']['site']}", headers=admin, json={"contact_id": c["id"], "role": "Geheim"})
    adm = _user(client, admin, "adm_a", "admin", world["A"]["site"])
    plan = _user(client, admin, "plan_a", "planer", world["A"]["site"])
    # Bereichs-Admin A: sieht WAN A-B, schreibt dort, sieht Standort C nicht
    g = client.get(f"/api/contact-links/wan/{w['id']}", headers=adm).json()
    assert g["can_write"] is True and len(g["links"]) == 1
    assert client.get(f"/api/contact-links/site/{world['C']['site']}", headers=adm).status_code == 404
    assert client.post(f"/api/contact-links/site/{world['C']['site']}", headers=adm, json={"contact_id": c["id"]}).status_code == 404
    ok = client.post(f"/api/contact-links/site/{world['A']['site']}", headers=adm, json={"contact_id": c["id"], "role": "Leiter"})
    assert ok.status_code == 201
    assert client.get("/api/contacts", headers=adm).status_code == 200
    assert [o["label"] for o in client.get(f"/api/contacts/{c['id']}/objects", headers=adm).json() if o["object_type"] == "site"] == ["Standort A"]   # C bleibt verborgen
    assert client.delete(f"/api/contacts/{c['id']}", headers=adm).status_code == 403                                                                     # Löschen nur global
    # Planer: darf lesen, nicht schreiben, kein Verzeichnis
    pg = client.get(f"/api/contact-links/site/{world['A']['site']}", headers=plan).json()
    assert pg["can_write"] is False and len(pg["links"]) == 1
    assert client.post(f"/api/contact-links/site/{world['A']['site']}", headers=plan, json={"contact_id": c["id"], "role": "X"}).status_code == 403
    assert client.delete(f"/api/contact-links/{ok.json()['id']}", headers=plan).status_code == 403
    assert client.get("/api/contacts", headers=plan).status_code == 403
    assert client.post("/api/contacts", headers=plan, json={"name": "Neu"}).status_code == 403
