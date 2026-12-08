"""Gehäuse-Katalog (Rittal-Racks und -Schaltschränke) und Auswahl beim Anlegen eines Racks."""


def test_catalog_has_rittal_and_crud(client, admin):
    lst = client.get("/api/enclosure-models", headers=admin).json()
    assert any(e["vendor"] == "Rittal" and e["kind"] == "rack" and e["rack_units"] == 42 for e in lst)
    assert any(e["kind"] == "cabinet" and e["rack_units"] is None for e in lst)
    e = next(e for e in lst if e["model"] == "TS IT 42 HE 800×2000×1000")
    assert e["dimensions"] == "800×2000×1000 mm" and e["label"].startswith("Rittal ")
    assert client.get("/api/enclosure-models", headers=admin, params={"kind": "wallrack"}).json()
    new = client.post("/api/enclosure-models", headers=admin, json={"vendor": "Eigen", "model": "Schrank 1", "kind": "rack", "rack_units": 20})
    assert new.status_code == 201
    assert client.post("/api/enclosure-models", headers=admin, json={"vendor": "Eigen", "model": "Schrank 1", "kind": "rack", "rack_units": 20}).status_code == 409
    assert client.post("/api/enclosure-models", headers=admin, json={"model": "x", "kind": "rack"}).status_code == 400      # Rack ohne HE
    assert client.delete(f"/api/enclosure-models/{e['id']}", headers=admin).status_code == 409                             # mitgeliefert
    assert client.delete(f"/api/enclosure-models/{new.json()['id']}", headers=admin).status_code == 200


def test_location_keeps_model_text(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "G1", "name": "Werk"}).json()
    r = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "rack", "name": "R9", "rack_units": 42, "model": "Rittal TS IT 42 HE 800×2000×1000"})
    assert r.status_code == 201 and r.json()["model"] == "Rittal TS IT 42 HE 800×2000×1000"
