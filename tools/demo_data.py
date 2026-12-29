#!/usr/bin/env python3
"""Demodaten für eine leere Strippenwerk-Instanz, angelegt über die REST-API (dieselben Prüfungen wie in der Oberfläche).

Legt zwei Standorte (Werk München, Niederlassung Berlin) mit Gebäuden, Räumen, Racks und rund 50 Geräten aus dem Katalog an:
Netz, Server, USV/PDU, Brandmelde- und Einbruchmeldetechnik, Zutritt, Video, Gebäude- und Energietechnik. Dazu kommen knapp 60 Kabel
(Patch- und Verlegekabel, LWL, DAC, ein Brandmelde-Ring), VLANs, Tags, Kontakte, eine Port-Reservierung, Journal-Einträge und ein
Patchauftrag als Entwurf. Gibt es die Prüffristen (``/api/inspections``) und Wartungsverträge (``/api/contracts``), kommen Prüfpläne mit
fälligen und überfälligen Terminen, Verträge mit nahem Kündigungstermin, auslaufend und abgelaufen, und mit der Dateiablage\n(``/api/attachments``) Beispielbilder und -PDFs dazu.

Aufruf (nur Standardbibliothek)::

    python tools/demo_data.py --url http://localhost:8084 --user admin --password '…'

Das Passwort kann auch in ``STRIPPENWERK_PASSWORD`` stehen. Das Skript bricht ab, wenn es schon Standorte gibt (``--force`` legt
trotzdem an und scheitert dann an doppelten Namen).
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import struct
import sys
import zlib
import urllib.error
import urllib.request
from datetime import date, timedelta


class Api:
    def __init__(self, base: str, user: str, password: str):
        self.base = base.rstrip("/")
        self.token = None
        self.token = self.call("POST", "/auth/login", {"username": user, "password": password})["token"]

    def call(self, method: str, path: str, body=None):
        headers = {"Content-Type": "application/json", **({"X-Auth-Token": self.token} if self.token else {})}
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req) as resp:
                return json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as e:
            raise SystemExit(f"{method} {path}: HTTP {e.code} {e.read().decode(errors='replace')[:300]}") from None

    def get(self, path):
        return self.call("GET", path)

    def post(self, path, body):
        return self.call("POST", path, body)

    def put(self, path, body):
        return self.call("PUT", path, body)

    def upload(self, path, fields: dict, files: list):
        """Multipart-Upload ohne Fremdpakete; ``files`` = [(Feldname, Dateiname, Bytes)]."""
        boundary = secrets.token_hex(12)
        parts = []
        for k, v in fields.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        for field, name, data in files:
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{name}"\r\n'
                         f'Content-Type: application/octet-stream\r\n\r\n'.encode() + data + b"\r\n")
        body = b"".join(parts) + f"--{boundary}--\r\n".encode()
        req = urllib.request.Request(self.base + path, data=body, method="POST",
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "X-Auth-Token": self.token})
        try:
            with urllib.request.urlopen(req) as resp:
                return json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as e:
            raise SystemExit(f"POST {path}: HTTP {e.code} {e.read().decode(errors='replace')[:300]}") from None


def demo_png(w: int, h: int, top: tuple, bottom: tuple) -> bytes:
    """Einfaches PNG mit Farbverlauf (Platzhalter für ein Foto), nur mit der Standardbibliothek."""
    rows = b"".join(b"\x00" + bytes(int(top[c] + (bottom[c] - top[c]) * y / (h - 1)) for _ in range(w) for c in range(3)) for y in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)  # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def demo_pdf(title: str, lines: list) -> bytes:
    """Einseitiges PDF mit Text (Platzhalter für Datenblatt oder Vertrag)."""
    esc = lambda t: t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")  # noqa: E731
    text = "BT /F1 18 Tf 50 780 Td (" + esc(title) + ") Tj /F1 11 Tf " + " ".join(f"0 -22 Td ({esc(x)}) Tj" for x in lines) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(text)} >>\nstream\n{text}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, start=1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + "".join(f"{o:010d} 00000 n \n" for o in offs).encode()
    return out + f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()


class Demo:
    def __init__(self, api: Api):
        self.api = api
        self.models = {(m["vendor"], m["model"]): m for m in api.get("/api/device-models")}
        self.dev_ids: dict[str, int] = {}
        self.ports: dict[str, dict[str, int]] = {}
        self.cables = 0

    # ── Bausteine ─────────────────────────────────────────────────────────────
    def site(self, code, name, address):
        return self.api.post("/api/sites", {"code": code, "name": name, "address": address})["id"]

    def loc(self, site_id, kind, name, parent=None, **kw):
        return self.api.post("/api/locations", {"site_id": site_id, "parent_id": parent, "kind": kind, "name": name, **kw})["id"]

    def dev(self, host, model, location, pos=None, status="active", **kw):
        m = self.models.get(("Generisch", model))
        if not m:
            raise SystemExit(f"Katalogmodell „Generisch / {model}“ fehlt")
        body = {"hostname": host, "type": m["type"], "vendor": m["vendor"], "model": m["model"], "model_id": m["id"], "apply_model_ports": True,
                "location_id": location, "rack_position": pos, "height_u": m.get("height_u") or 1, "status": status, **kw}
        self.dev_ids[host] = self.api.post("/api/devices", body)["id"]

    def port(self, host, name):
        if host not in self.ports:
            self.ports[host] = {p["name"]: p["id"] for p in self.api.get(f"/api/devices/{self.dev_ids[host]}/ports")}
        return self.ports[host][name]

    def cable(self, a, b, label, ctype="Cat6A", **kw):
        self.api.put(f"/api/ports/{self.port(*a)}/cable", {"port_b_id": self.port(*b), "cable_label": label, "cable_type": ctype, **kw})
        self.cables += 1

    # ── Bestand ───────────────────────────────────────────────────────────────
    def inventory(self):
        muc = self.site("MUC", "Werk München", "Industriestraße 12, 80939 München")
        ber = self.site("BER", "Niederlassung Berlin", "Friedrichstraße 100, 10117 Berlin")
        self.sites = {"MUC": muc, "BER": ber}
        ga = self.loc(muc, "building", "Gebäude A")
        eg, og = self.loc(muc, "floor", "EG", ga), self.loc(muc, "floor", "1. OG", ga)
        srv, tech, halle = self.loc(muc, "room", "Serverraum A.0.10", eg), self.loc(muc, "room", "Technikraum A.0.12", eg), self.loc(muc, "room", "Halle 1", eg)
        b101, b102, flur = self.loc(muc, "room", "Büro A.1.01", og), self.loc(muc, "room", "Büro A.1.02", og), self.loc(muc, "room", "Flur 1. OG", og)
        r01 = self.loc(muc, "rack", "R01", srv, rack_units=42, model="Rittal TS IT 42 HE 800×2000×1000")
        r02 = self.loc(muc, "rack", "R02", srv, rack_units=42, model="Rittal TS IT 42 HE 800×2000×1000")
        uv = self.loc(muc, "cabinet", "UV-A.0.12", tech)
        bb = self.loc(ber, "building", "Bürohaus")
        b3 = self.loc(ber, "floor", "3. OG", bb)
        bbuero, wr = self.loc(ber, "room", "Büro 3.05", b3), self.loc(ber, "wallrack", "WR01", b3, rack_units=12)
        self.locs = {"tech": tech, "srv": srv, "r01": r01}

        d = self.dev
        d("fw-muc-01", "Firewall 1 HE", r01, 42, mgmt_ip="10.10.0.1", serial="FW2026A001")
        d("rt-muc-01", "Router 1 HE", r01, 41, mgmt_ip="10.10.0.2")
        d("pp-muc-r01-01", "Patchfeld Cat6A 24 Port", r01, 39)
        d("sw-muc-core-01", "Switch 24 Port + 4 SFP+", r01, 38, mgmt_ip="10.10.0.10", serial="SW24X0001")
        d("sw-muc-acc-01", "Switch 24 Port + 2 SFP", r01, 36, mgmt_ip="10.10.0.11")
        d("pp-muc-r01-02", "Patchfeld Cat6A 24 Port", r01, 35)
        d("srv-muc-01", "Server 2 HE", r01, 20, mgmt_ip="10.10.1.21")
        d("srv-muc-02", "Server 2 HE", r01, 18, mgmt_ip="10.10.1.22")
        d("srv-muc-03", "Server 1 HE", r01, 16, status="planned", note="Ersatz für srv-muc-01, Lieferung KW 3")
        d("usv-muc-01", "USV 2 HE", r01, 2, mgmt_ip="10.10.0.40", serial="USV-9PX-0042")
        d("pdu-muc-r01", "PDU 1 HE 8x C13 (hinten)", r01, 1)
        d("pp-muc-r02-lwl", "Patchfeld LWL 24 Port", r02, 40)
        d("sw-muc-acc-02", "Switch 24 Port + 2 SFP", r02, 38, mgmt_ip="10.10.0.12")
        d("nvr-muc-01", "Videorekorder (NVR) 1 HE", r02, 30, mgmt_ip="10.10.5.10")
        for room, tag in ((b101, "1.01"), (b102, "1.02")):
            for i in range(1, 5):
                d(f"dose-{tag}-{i:02d}", "Netzwerkdose 2 Port", room)
        d("ap-muc-og-01", "Access Point", flur, mgmt_ip="10.10.4.11")
        d("ap-muc-og-02", "Access Point", flur, mgmt_ip="10.10.4.12")
        d("tel-1.01-a", "IP-Telefon", b101)
        d("tel-1.02-a", "IP-Telefon", b102)
        d("bmz-muc-01", "Brandmeldezentrale", tech, mgmt_ip="10.10.6.10", serial="BMZ-8000-17")
        for i, room in enumerate((srv, srv, tech, b101, b102, flur), start=1):
            d(f"bm-muc-{i:02d}", "Brandmelder", room)
        d("ema-muc-01", "Einbruchmeldezentrale", tech, mgmt_ip="10.10.6.20")
        d("zk-muc-01", "Zutrittscontroller", tech, mgmt_ip="10.10.6.30")
        d("leser-muc-haupteingang", "Zutrittsleser", flur)
        d("leser-muc-serverraum", "Zutrittsleser", srv)
        for n, room in (("cam-muc-eingang", flur), ("cam-muc-halle-1", halle), ("cam-muc-halle-2", halle), ("cam-muc-serverraum", srv)):
            d(n, "IP-Kamera", room)
        d("ddc-muc-01", "DDC-Controller (Hutschiene)", tech, mgmt_ip="10.10.7.10")
        d("klima-muc-serverraum", "Klima-/Lüftungsanlage", srv, mgmt_ip="10.10.7.20")
        d("uv-muc-eg", "Verteiler / Einspeisung (8 Abgänge)", uv)
        d("f-muc-eg-01", "Leitungsschutzschalter 3-polig (Hutschiene)", uv)
        d("f-muc-eg-02", "Leitungsschutzschalter 3-polig (Hutschiene)", uv)
        d("fi-muc-eg-01", "FI-Schutzschalter 4-polig (Hutschiene)", uv)
        d("rt-ber-01", "Router 1 HE", wr, 12, mgmt_ip="10.20.0.1")
        d("sw-ber-01", "Switch 12 Port + 2 SFP", wr, 11, mgmt_ip="10.20.0.10")
        d("pp-ber-01", "Patchfeld Cat6A 12 Port", wr, 10)
        for i in range(1, 4):
            d(f"dose-ber-3.05-{i:02d}", "Netzwerkdose 2 Port", bbuero)
        d("ap-ber-01", "Access Point", bbuero, mgmt_ip="10.20.4.11")

    def cabling(self):
        c = self.cable
        c(("fw-muc-01", "Port1"), ("rt-muc-01", "Gi0/0"), "PK-0001", length_m=0.5, color="rot")
        c(("fw-muc-01", "Port2"), ("sw-muc-core-01", "Port24"), "PK-0002", length_m=1, color="rot")
        c(("sw-muc-core-01", "SFP+1"), ("sw-muc-acc-01", "SFP1"), "DAC-0001", "DAC", length_m=1)
        c(("sw-muc-core-01", "SFP+2"), ("pp-muc-r02-lwl", "F1"), "LWL-0001", "LWL-MM-OM4", length_m=2, fiber_count=2, color="türkis")
        c(("pp-muc-r02-lwl", "F1-back"), ("sw-muc-acc-02", "SFP1"), "LWL-0002", "LWL-MM-OM4", length_m=3, fiber_count=2, color="türkis")
        for i, (srv, lan) in enumerate((("srv-muc-01", "LAN1"), ("srv-muc-01", "LAN2"), ("srv-muc-02", "LAN1"), ("srv-muc-02", "LAN2")), start=1):
            c((srv, lan), ("sw-muc-core-01", f"Port{i}"), f"PK-{10 + i:04d}", length_m=2, color="blau")
        c(("srv-muc-01", "Mgmt1"), ("sw-muc-acc-01", "Port23"), "PK-0020", length_m=2, color="gelb")
        c(("usv-muc-01", "Netzwerkkarte1"), ("sw-muc-acc-01", "Port24"), "PK-0021", length_m=3, color="gelb")
        doses = [f"dose-{r}-{i:02d}" for r in ("1.01", "1.02") for i in range(1, 5)]
        for i, d in enumerate(doses, start=1):                     # Switch → Patchfeld vorne (Patchkabel), Patchfeld hinten → Dose (Verlegekabel)
            c(("sw-muc-acc-01", f"Port{i}"), ("pp-muc-r01-01", f"P{i}"), f"PK-{100 + i:04d}", length_m=0.5, color="grau")
            c(("pp-muc-r01-01", f"P{i}-back"), (d, "Dose1"), f"A.{d[5:9]}-{d[-2:]}", length_m=35 + i, installed_at="2026-03-15", measurement_ok=True)
        for i, ap in enumerate(("ap-muc-og-01", "ap-muc-og-02"), start=9):
            c(("sw-muc-acc-01", f"Port{i}"), ("pp-muc-r01-01", f"P{i}"), f"PK-{100 + i:04d}", length_m=0.5, color="grün")
            c(("pp-muc-r01-01", f"P{i}-back"), (ap, "LAN1"), f"AP-OG-{i - 8:02d}", length_m=42, installed_at="2026-03-15", measurement_ok=True)
        for i, h in enumerate(("nvr-muc-01", "cam-muc-serverraum", "cam-muc-eingang", "cam-muc-halle-1", "cam-muc-halle-2", "zk-muc-01",
                               "bmz-muc-01", "ema-muc-01", "ddc-muc-01", "klima-muc-serverraum"), start=1):
            c(("sw-muc-acc-02", f"Port{i}"), (h, "LAN1"), f"SEC-{i:04d}", length_m=25 if h.startswith("cam-muc-halle") else 8)
        c(("zk-muc-01", "Leser 1"), ("leser-muc-haupteingang", "Bus1"), "ZK-0001", "RS485", length_m=18)
        c(("zk-muc-01", "Leser 2"), ("leser-muc-serverraum", "Bus1"), "ZK-0002", "RS485", length_m=6)
        chain = [("bmz-muc-01", "Ring 1")] + [x for i in range(1, 7) for x in ((f"bm-muc-{i:02d}", "Ring 1"), (f"bm-muc-{i:02d}", "Ring 2"))] + [("bmz-muc-01", "Ring 2")]
        for k in range(0, len(chain), 2):                           # Brandmelde-Ring: BMZ Ring 1 → Melder 1 … 6 → BMZ Ring 2
            c(chain[k], chain[k + 1], f"BMA-R1-{k // 2 + 1:02d}", "Brandmeldekabel", color="rot")
        c(("rt-ber-01", "Gi0/0"), ("sw-ber-01", "Port12"), "BER-PK-01", length_m=0.5)
        for i in range(1, 4):
            c(("sw-ber-01", f"Port{i}"), ("pp-ber-01", f"P{i}"), f"BER-PK-{i + 1:02d}", length_m=0.3)
            c(("pp-ber-01", f"P{i}-back"), (f"dose-ber-3.05-{i:02d}", "Dose1"), f"BER-3.05-{i:02d}", length_m=20 + i)
        c(("sw-ber-01", "Port4"), ("pp-ber-01", "P4"), "BER-PK-05", length_m=0.3)
        c(("pp-ber-01", "P4-back"), ("ap-ber-01", "LAN1"), "BER-AP-01", length_m=15)

    def extras(self):
        a, ids = self.api, self.dev_ids
        for vid, name in ((10, "Server"), (20, "Clients"), (30, "Voice"), (40, "WLAN"), (50, "Sicherheitstechnik"), (60, "Gebäudeleittechnik"), (99, "Management")):
            a.post("/api/vlans", {"site_id": None, "vid": vid, "name": name})
        tag = {n: a.post("/api/tags", {"name": n, "color": col})["id"]
               for n, col in (("Brandschutz", "#b91c1c"), ("Kritisch", "#c2410c"), ("Wartungsvertrag", "#1d4ed8"), ("Außenbereich", "#15803d"))}
        for h, ts in (("bmz-muc-01", ("Brandschutz", "Kritisch", "Wartungsvertrag")), ("usv-muc-01", ("Kritisch", "Wartungsvertrag")),
                      ("klima-muc-serverraum", ("Wartungsvertrag",)), ("sw-muc-core-01", ("Kritisch",)), ("fw-muc-01", ("Kritisch",)),
                      ("cam-muc-halle-2", ("Außenbereich",))):
            a.put(f"/api/meta/device/{ids[h]}", {"tags": [tag[t] for t in ts]})
        con = {n: a.post("/api/contacts", {"name": n, "org": o, "phone": ph, "email": em})["id"] for n, o, ph, em in (
            ("Sabine Krüger", "Facility Management", "+49 89 1234-200", "s.krueger@example.com"),
            ("Markus Weber", "IT-Infrastruktur", "+49 89 1234-310", "m.weber@example.com"),
            ("Brandschutz Süd GmbH", "Wartungsfirma BMA", "+49 89 555 0100", "service@brandschutz-sued.example"),
            ("Kälte-Klima Huber", "Wartungsfirma Klima", "+49 89 555 0200", "service@kaelte-huber.example"),
            ("Jan Schulz", "IT Berlin", "+49 30 9876-10", "j.schulz@example.com"))}
        for obj, oid, cname, role in (("site", self.sites["MUC"], "Sabine Krüger", "Standortverantwortliche"),
                                      ("site", self.sites["MUC"], "Markus Weber", "IT-Ansprechpartner"),
                                      ("location", self.locs["tech"], "Brandschutz Süd GmbH", "Wartung BMA"),
                                      ("location", self.locs["srv"], "Kälte-Klima Huber", "Wartung Klima"),
                                      ("site", self.sites["BER"], "Jan Schulz", "IT-Ansprechpartner")):
            a.post(f"/api/contact-links/{obj}/{oid}", {"contact_id": con[cname], "role": role})
        a.post("/api/reservations", {"port_ids": [self.port("sw-muc-acc-01", f"Port{i}") for i in range(13, 17)], "purpose": "Umbau Büro A.1.03",
                                     "until": (date.today() + timedelta(days=90)).isoformat()})
        for h, kind, text in (("usv-muc-01", "warning", "Batterietest: Restlaufzeit 18 min, Tausch der Batterien im Frühjahr einplanen."),
                              ("bmz-muc-01", "success", "Jahresinspektion durch Brandschutz Süd ohne Mängel."),
                              ("srv-muc-03", "info", "Bestellt, Lieferung KW 3; Einbau in R01 HE 16."),
                              ("klima-muc-serverraum", "danger", "Störung Kompressor 2, Techniker informiert.")):
            a.post("/api/journal", {"object_type": "device", "object_id": ids[h], "kind": kind, "comment": text})
        start = date.today() + timedelta(days=14)
        w = a.post("/api/workorders", {"title": "Büro A.1.03 anbinden", "description": "Zwei Arbeitsplätze im neuen Büro A.1.03", "priority": "normal",
                                       "location_id": self.locs["r01"], "planned_from": start.isoformat(), "planned_to": (start + timedelta(days=4)).isoformat()})
        for i in (11, 12):
            a.post(f"/api/workorders/{w['id']}/items", {"action": "connect", "port_a_id": self.port("sw-muc-acc-01", f"Port{i}"),
                                                        "port_b_id": self.port("pp-muc-r01-01", f"P{i}")})

    def contracts(self) -> int:
        """Wartungsverträge, wenn die Instanz sie kennt: Kündigungstermin naht, läuft aus, abgelaufen, läuft."""
        try:
            self.api.get("/api/contracts")
        except SystemExit:
            return 0
        today, ids = date.today(), self.dev_ids
        contacts = {c["name"]: c["id"] for c in self.api.get("/api/contacts")}
        self.contract_ids = {}
        for key, body, devices in (
            ("Brandschutz Süd GmbH", {"site_id": self.sites["MUC"], "number": "BS-2024-0815", "title": "Wartung Brand- und Einbruchmeldeanlage",
                                      "contact_id": contacts.get("Brandschutz Süd GmbH"), "scope": "Inspektion vierteljährlich, Jahresprüfung, Störungsdienst",
                                      "response_time": "4 h, 24/7", "start_date": "2024-04-01", "end_date": (today + timedelta(days=150)).isoformat(),
                                      "notice_months": 3, "renew_months": 12, "annual_cost": 6400, "document_ref": "DMS 2024/0815"},
             ("bmz-muc-01", "ema-muc-01")),
            ("Kälte-Klima Huber", {"site_id": self.sites["MUC"], "number": "KH-2025-12", "title": "Wartung Klimaanlage Serverraum",
                                   "contact_id": contacts.get("Kälte-Klima Huber"), "scope": "Wartung halbjährlich, Dichtheitsprüfung",
                                   "response_time": "nächster Werktag", "start_date": "2025-01-01", "end_date": (today + timedelta(days=45)).isoformat(),
                                   "annual_cost": 1850}, ("klima-muc-serverraum",)),
            ("USV-Service", {"number": "R-USV-2022", "title": "Rahmenvertrag USV-Service", "contractor": "USV-Service", "start_date": "2022-01-01",
                             "end_date": (today - timedelta(days=20)).isoformat(), "annual_cost": 980}, ("usv-muc-01",)),
            ("Elektro Maier", {"site_id": self.sites["MUC"], "title": "Prüfung elektrischer Anlagen", "contractor": "Elektro Maier",
                               "start_date": "2023-01-01", "annual_cost": 1200}, ("uv-muc-eg", "srv-muc-01")),
        ):
            cid = self.api.post("/api/contracts", body)["id"]
            for h in devices:
                self.api.post(f"/api/contracts/{cid}/objects", {"object_type": "device", "object_id": ids[h]})
            self.contract_ids[key] = cid
        return len(self.contract_ids)

    def files(self) -> int:
        """Beispieldateien, wenn die Instanz die Dateiablage kennt: Fotos vom Montageort, Datenblatt, Vertrag."""
        a, ids, n = self.api, self.dev_ids, 0
        try:
            a.get(f"/api/attachments?object_type=device&object_id={ids['ap-muc-og-01']}")
        except SystemExit:
            return 0
        for obj_type, obj_id, caption, files in (
            ("device", ids["ap-muc-og-01"], "Decke Flur 1. OG, über Tür A.1.07",
             [("files", "ap-muc-og-01_montageort.png", demo_png(640, 480, (210, 215, 220), (120, 130, 140)))]),
            ("device", ids["sw-muc-core-01"], "Datenblatt",
             [("files", "Datenblatt_Switch_24P_4SFP.pdf", demo_pdf("Switch 24 Port + 4 SFP+", ["24 x 1 GbE RJ45, 4 x 10 GbE SFP+", "Leistungsaufnahme 45 W", "Beispieldokument"]))]),
            ("location", self.locs["r01"], "Rackfront R01",
             [("files", "R01_front.png", demo_png(480, 800, (40, 45, 55), (15, 18, 22)))]),
            ("device", ids["bmz-muc-01"], "Typenschild",
             [("files", "bmz-muc-01_typenschild.png", demo_png(600, 300, (190, 30, 30), (120, 10, 10)))]),
        ):
            n += len(a.upload("/api/attachments", {"object_type": obj_type, "object_id": obj_id, "caption": caption}, files)["items"])
        cid = getattr(self, "contract_ids", {}).get("Brandschutz Süd GmbH")
        if cid:
            n += len(a.upload("/api/attachments", {"object_type": "contract", "object_id": cid, "caption": "Vertrag mit Anlagen"},
                              [("files", "BS-2024-0815_Wartungsvertrag.pdf", demo_pdf("Wartungsvertrag BS-2024-0815",
                                ["Brandschutz Süd GmbH", "Wartung Brand- und Einbruchmeldeanlage", "Beispieldokument"]))])["items"])
        return n

    def inspections(self) -> int:
        """Prüfpläne, wenn die Instanz sie kennt (überfällig, bald fällig, mit Mängeln, nie geprüft, in Ordnung)."""
        try:
            self.api.get("/api/inspections/overview")
        except SystemExit:
            return 0
        today, ids, n = date.today(), self.dev_ids, 0
        deals = getattr(self, "contract_ids", {})
        plans = (("bmz-muc-01", "expert", "Jährliche Prüfung BMA", 12, "DIN 14675 / VdS 2095", "Brandschutz Süd GmbH", [(-20, "ok", "")]),
                 ("bmz-muc-01", "inspection", "Vierteljährliche Inspektion BMA", 3, "DIN VDE 0833-2", "Brandschutz Süd GmbH", [(-110, "ok", "")]),
                 ("ema-muc-01", "inspection", "Jährliche Inspektion EMA", 12, "DIN VDE 0833-3", "Brandschutz Süd GmbH",
                  [(-340, "defects", "Akku der Zentrale schwach, Tausch angeboten")]),
                 ("usv-muc-01", "maintenance", "USV-Wartung mit Batterietest", 12, "Herstellervorgabe", "USV-Service", [(-400, "ok", "")]),
                 ("klima-muc-serverraum", "maintenance", "Wartung Klimaanlage", 6, "F-Gase-Verordnung", "Kälte-Klima Huber", [(-170, "ok", "")]),
                 ("srv-muc-01", "inspection", "DGUV V3 Prüfung ortsveränderliche Betriebsmittel", 24, "DGUV Vorschrift 3", "Elektro Maier", []),
                 ("uv-muc-eg", "inspection", "Prüfung elektrischer Anlagen", 48, "DGUV Vorschrift 3", "Elektro Maier", [(-200, "ok", "")]),
                 ("zk-muc-01", "maintenance", "Wartung Zutrittsanlage", 12, "Herstellervorgabe", "", []))
        for host, kind, title, months, std, firm, records in plans:
            body = {"object_type": "device", "object_id": ids[host], "kind": kind, "title": title, "interval_months": months, "standard": std,
                    "contractor": firm}
            if not records and host == "zk-muc-01":
                body["first_due"] = (today + timedelta(days=60)).isoformat()
            if firm in deals:
                body["contract_id"] = deals[firm]
            pid = self.api.post("/api/inspections", body)["id"]
            for days, result, defects in records:
                self.api.post(f"/api/inspections/{pid}/records", {"done_on": (today + timedelta(days=days)).isoformat(), "done_by": firm,
                                                                  "result": result, "defects": defects})
            n += 1
        return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Demodaten für eine leere Strippenwerk-Instanz")
    ap.add_argument("--url", default="http://localhost:8084")
    ap.add_argument("--user", default="admin")
    ap.add_argument("--password", default=os.environ.get("STRIPPENWERK_PASSWORD"), help="Standard: $STRIPPENWERK_PASSWORD")
    ap.add_argument("--force", action="store_true", help="auch anlegen, wenn es schon Standorte gibt")
    args = ap.parse_args(argv)
    if not args.password:
        ap.error("Passwort fehlt (--password oder STRIPPENWERK_PASSWORD)")
    api = Api(args.url, args.user, args.password)
    if api.get("/api/sites") and not args.force:
        print("Die Instanz hat schon Standorte – abgebrochen (--force legt trotzdem an).", file=sys.stderr)
        return 1
    demo = Demo(api)
    demo.inventory()
    demo.cabling()
    demo.extras()
    deals = demo.contracts()
    plans = demo.inspections()
    files = demo.files()
    print(f"Angelegt: 2 Standorte, {len(demo.dev_ids)} Geräte, {demo.cables} Kabel" + (f", {deals} Wartungsverträge" if deals else "")
          + (f", {plans} Prüfpläne" if plans else "") + (f", {files} Dateien" if files else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
