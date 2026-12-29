"""Dateiablage: Typprüfung am Inhalt, Bilder ohne Metadaten mit Vorschau, Größenlimit, Rechte, Auslieferung, Aufräumen, Sicherung."""
import io
import shutil

import pytest
from PIL import Image

from conftest import ADMIN_PW, login


@pytest.fixture(autouse=True)
def clean_files():
    from app import attachments, backup
    shutil.rmtree(attachments.files_dir(), ignore_errors=True)
    shutil.rmtree(backup.backup_dir(), ignore_errors=True)
    yield


@pytest.fixture()
def lab(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "W1", "name": "Werk"}).json()["id"]
    loc = client.post("/api/locations", headers=admin, json={"site_id": s, "kind": "room", "name": "Flur"}).json()["id"]
    dev = lambda h, t: client.post("/api/devices", headers=admin, json={"hostname": h, "type": t, "location_id": loc}).json()["id"]  # noqa: E731
    return {"site": s, "loc": loc, "ap": dev("ap-1", "ap"), "bmz": dev("bmz-1", "fire_panel")}


def jpeg(size=(800, 600), exif_orientation=None, gps=False):
    im = Image.new("RGB", size, (200, 30, 30))
    exif = Image.Exif()
    if exif_orientation:
        exif[0x0112] = exif_orientation
    if gps:
        exif[0x8825] = {1: "N", 2: (48.0, 8.0, 0.0)}
    out = io.BytesIO()
    im.save(out, "JPEG", exif=exif.tobytes())
    return out.getvalue()


def png_rgba():
    out = io.BytesIO()
    Image.new("RGBA", (300, 200), (0, 0, 255, 128)).save(out, "PNG")
    return out.getvalue()


def up(client, h, obj_type, obj_id, files, caption=""):
    return client.post("/api/attachments", headers=h, data={"object_type": obj_type, "object_id": str(obj_id), "caption": caption},
                       files=[("files", (name, data, "application/octet-stream")) for name, data in files])


def test_upload_image_strips_metadata_and_rotates(client, admin, lab):
    r = up(client, admin, "device", lab["ap"], [("Montageort AP.jpg", jpeg(exif_orientation=6, gps=True))], caption="Decke Flur, über Tür 1.07")
    assert r.status_code == 201, r.text
    a = r.json()["items"][0]
    assert a["kind"] == "image" and a["content_type"] == "image/jpeg" and (a["width"], a["height"]) == (600, 800)   # gedreht
    assert a["caption"] == "Decke Flur, über Tür 1.07" and a["filename"] == "Montageort AP.jpg"
    f = client.get(f"/api/attachments/{a['id']}/file", headers=admin)
    assert f.status_code == 200 and f.headers["x-content-type-options"] == "nosniff" and "inline" in f.headers["content-disposition"]
    stored = Image.open(io.BytesIO(f.content))
    assert not stored.getexif()                                                                        # keine Metadaten (GPS, Lage)
    t = client.get(f"/api/attachments/{a['id']}/thumb", headers=admin)
    assert t.status_code == 200 and max(Image.open(io.BytesIO(t.content)).size) <= 400
    lst = client.get("/api/attachments", headers=admin, params={"object_type": "device", "object_id": lab["ap"]}).json()
    assert lst["can_upload"] and len(lst["items"]) == 1 and lst["items"][0]["can_delete"]


def test_large_and_transparent_images(client, admin, lab):
    r = up(client, admin, "location", lab["loc"], [("gross.jpg", jpeg((5000, 3000))), ("logo.png", png_rgba())])
    big, logo = r.json()["items"]
    assert (big["width"], big["height"]) == (4096, 2458) and logo["content_type"] == "image/png"
    assert client.get(f"/api/attachments/{logo['id']}/thumb", headers=admin).status_code == 200


def test_types_are_checked_by_content(client, admin, lab):
    ok = up(client, admin, "site", lab["site"], [("plan.pdf", b"%PDF-1.4\n%test\n"), ("liste.csv", "Port;Ziel\n1;Dose 3\n".encode()),
                                                  ("Angebot.docx", b"PK\x03\x04" + b"\x00" * 30)])
    assert ok.status_code == 201 and [x["content_type"] for x in ok.json()["items"]][:2] == ["application/pdf", "text/csv; charset=utf-8"]
    pdf, csv = ok.json()["items"][:2]
    assert "inline" in client.get(f"/api/attachments/{pdf['id']}/file", headers=admin).headers["content-disposition"]
    got = client.get(f"/api/attachments/{csv['id']}/file", headers=admin)
    assert "attachment" in got.headers["content-disposition"] and "sandbox" in got.headers["content-security-policy"]
    for name, data in (("bild.jpg", b"<html><script>alert(1)</script></html>"), ("x.svg", b"<svg onload='alert(1)'/>"),
                       ("tool.exe", b"MZ\x90\x00"), ("x.html", b"<html></html>"), ("kaputt.jpg", b"\xff\xd8\xff\xe0garbage")):
        assert up(client, admin, "site", lab["site"], [(name, data)]).status_code == 400, name
    assert up(client, admin, "site", lab["site"], [("leer.txt", b"")]).status_code == 400
    assert client.get("/api/attachments", headers=admin, params={"object_type": "site", "object_id": lab["site"]}).json()["items"].__len__() == 3


def test_all_or_nothing_and_size_limit(client, admin, lab, monkeypatch):
    from app import attachments, db
    r = up(client, admin, "device", lab["ap"], [("a.jpg", jpeg()), ("b.exe", b"MZ")])
    assert r.status_code == 400 and db.row("SELECT COUNT(*) AS n FROM attachments")["n"] == 0
    monkeypatch.setattr(attachments.settings, "max_upload_mb", 1)
    assert up(client, admin, "device", lab["ap"], [("gross.pdf", b"%PDF-" + b"0" * (1024 * 1024 + 1))]).status_code == 413
    assert up(client, admin, "rack", 1, [("a.pdf", b"%PDF-")]).status_code == 400
    assert up(client, admin, "device", 9999, [("a.pdf", b"%PDF-")]).status_code == 404


def test_rights(client, admin, lab):
    def user(name, roles=(), scopes=(), areas=()):
        client.post("/api/users", headers=admin, json={"username": name, "password": "Passwort-123", "roles": list(roles), "areas": list(areas),
                                                       "scopes": [{"role": r, "site_id": s} for r, s in scopes]})
        return login(client, name, "Passwort-123")
    viewer = user("leser", roles=["viewer"])
    tech = user("tech", scopes=[("techniker", lab["site"])])
    tech2 = user("tech2", scopes=[("techniker", lab["site"])])
    assert up(client, viewer, "device", lab["ap"], [("a.pdf", b"%PDF-")]).status_code == 403
    r = up(client, tech, "device", lab["ap"], [("foto.jpg", jpeg())])
    assert r.status_code == 201
    aid = r.json()["id"] if "id" in r.json() else r.json()["items"][0]["id"]
    assert client.get(f"/api/attachments/{aid}/file", headers=viewer).status_code == 200                  # lesen darf jeder mit Sicht
    assert client.delete(f"/api/attachments/{aid}", headers=tech2).status_code == 403                     # fremde Datei
    assert client.put(f"/api/attachments/{aid}", headers=tech2, json={"caption": "neu"}).json()["caption"] == "neu"
    r = up(client, tech, "device", lab["bmz"], [("bmz.jpg", jpeg())])                                      # Sicherheitstechnik
    assert r.status_code == 403 and "Sicherheitstechnik" in r.json()["detail"]
    assert client.delete(f"/api/attachments/{aid}", headers=tech).status_code == 200                      # eigene Datei
    cid = client.post("/api/contracts", headers=admin, json={"site_id": lab["site"], "title": "Wartung"}).json()["id"]
    assert up(client, tech, "contract", cid, [("vertrag.pdf", b"%PDF-")]).status_code == 403              # Verträge: nur Administratoren
    assert up(client, admin, "contract", cid, [("vertrag.pdf", b"%PDF-")]).status_code == 201
    other = user("fremd", scopes=[("admin", client.post("/api/sites", headers=admin, json={"code": "W2", "name": "x"}).json()["id"])])
    assert client.get("/api/attachments", headers=other, params={"object_type": "contract", "object_id": cid}).status_code == 404


def test_delete_with_object_and_sweep(client, admin, lab):
    from app import attachments, db
    up(client, admin, "device", lab["ap"], [("foto.jpg", jpeg())])
    stored = db.row("SELECT stored_name FROM attachments")["stored_name"]
    assert (attachments.files_dir() / stored).is_file() and (attachments.files_dir() / f"{stored}.thumb.jpg").is_file()
    assert client.delete(f"/api/devices/{lab['ap']}", headers=admin).status_code == 200
    assert db.row("SELECT COUNT(*) AS n FROM attachments")["n"] == 0
    (attachments.files_dir() / "notizen.txt").write_text("bleibt")                                       # fremde Dateien bleiben
    assert attachments.sweep() == 2 and not (attachments.files_dir() / stored).exists()
    assert (attachments.files_dir() / "notizen.txt").exists()


def test_backup_contains_and_restores_files(client, admin, lab):
    from app import attachments
    a = up(client, admin, "device", lab["ap"], [("foto.jpg", jpeg())]).json()["items"][0]
    content = client.get(f"/api/attachments/{a['id']}/file", headers=admin).content
    b = client.post("/api/admin/backups", headers=admin).json()
    assert b["files"] == 1                                                                                  # ohne Vorschau gezählt
    client.delete(f"/api/attachments/{a['id']}", headers=admin)
    assert not any(attachments.files_dir().iterdir())
    r = client.post(f"/api/admin/backups/{b['name']}/restore", headers=admin, json={"confirm": True})
    assert r.status_code == 200 and r.json()["files"] == 1
    admin = login(client, "admin", ADMIN_PW)
    assert client.get(f"/api/attachments/{a['id']}/file", headers=admin).content == content
