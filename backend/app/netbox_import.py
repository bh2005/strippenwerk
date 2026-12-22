"""NetBox-Import per Datei-Upload (CSV „All data“/Import-Format oder JSON aus der REST-API).

Es können mehrere Dateien auf einmal hochgeladen werden; die Art jeder Datei wird an den Spalten erkannt:

* Geräte (``name``, ``device_type``, ``role``/``device_role``, ``site`` …), Racks (``u_height``, ``site``), Gerätetypen (``manufacturer``, ``model``, ``u_height``)
* Interfaces, Front-Ports (``rear_port``), Rear-Ports (``positions``)
* Kabel (``side_a_device``, ``side_a_name``, ``side_b_device``, ``side_b_name`` …)

Geräte und Ports laufen über ``importer.run`` (Trockenlauf, atomar, idempotent über den Gerätenamen). Racks, Einbaupositionen, Vorder-/Rückseiten von
Patchfeldern und Kabel werden in derselben Transaktion nachgezogen (``importer.run(..., post=...)``). Vorhandene Kabel werden nie überschrieben.
Tags (Spalte ``tags``) und eigene Felder (Spalten ``cf_<name>``, in JSON ``custom_fields``) von Geräten und Kabeln werden übernommen: fehlende Tags werden angelegt,
Felder nur, wenn es das Feld mit dem Namen bei uns schon gibt (sonst Hinweis); vorhandene Tags bleiben, Feldwerte werden überschrieben.
Nicht übernommen: IPAM, Virtualisierung, Mandanten, Module, Konsolen-/Stromports, Kabel mit mehreren Terminierungen je Seite.
"""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Any, Optional

from . import importer

MAX_FILES = 12

# ── Spalten-/Dateierkennung ───────────────────────────────────────────────────

HEADER_ALIASES = {
    "device_role": "role", "devicetype": "device_type", "type_of_device": "device_type", "primary_ipv4": "primary_ip4",
    "primary_ip": "primary_ip4", "ip_address": "primary_ip4", "primary_ipv4_address": "primary_ip4",
    "rack_position": "position", "rack_face": "face", "height_u": "u_height", "u_height_(u)": "u_height",
}


def _hdr(h: str) -> str:
    n = re.sub(r"[\s\-]+", "_", str(h or "").strip().lower())
    return HEADER_ALIASES.get(n, n)


def classify(cols: set[str]) -> Optional[str]:
    if "side_a_device" in cols or "side_a_name" in cols:
        return "cables"
    if "device_type" in cols and "name" in cols:
        return "devices"
    if {"manufacturer", "model", "u_height"} <= cols and "device" not in cols:
        return "device_types"
    if "u_height" in cols and "name" in cols and "site" in cols:
        return "racks"
    if "device" in cols and "name" in cols and "rear_port" in cols:
        return "front_ports"
    if "device" in cols and "name" in cols and "positions" in cols:
        return "rear_ports"
    if "device" in cols and "name" in cols and "type" in cols:
        return "interfaces"
    return None


def _g(o: Any, *path: str) -> Any:
    for p in path:
        if not isinstance(o, dict):
            return None
        o = o.get(p)
    return o


def _val(x: Any) -> str:
    """NetBox-API: Auswahlfelder sind {"value": …, "label": …}, Objekte {"name"/"model"/"display": …}."""
    if isinstance(x, dict):
        for k in ("value", "name", "model", "display", "label"):
            if x.get(k) not in (None, ""):
                return str(x[k])
        return ""
    return "" if x is None else str(x)


def _meta_cols(o: dict) -> dict:
    """Tags und eigene Felder eines API-Objekts als Spalten ``tags`` und ``cf_<name>``."""
    out = {"tags": ",".join(_val(t) for t in (o.get("tags") or []) if _val(t))}
    for k, v in (o.get("custom_fields") or {}).items():
        if v not in (None, "") and not isinstance(v, (dict, list)):
            out["cf_" + re.sub(r"[\s\-]+", "_", str(k).strip().lower())] = _val(v)
    return out


def _flatten_json(kind: str, o: dict) -> dict:
    """API-Objekt -> flache Zeile im Spaltenformat des CSV-Imports."""
    if kind in ("devices", "cables"):
        return {**_flatten_json_base(kind, o), **_meta_cols(o)}
    return _flatten_json_base(kind, o)


def _flatten_json_base(kind: str, o: dict) -> dict:
    if kind == "devices":
        return {"name": o.get("name") or "", "role": _val(o.get("role") or o.get("device_role")), "manufacturer": _val(_g(o, "device_type", "manufacturer")),
                "device_type": _val(_g(o, "device_type", "model") or o.get("device_type")), "serial": o.get("serial") or "", "asset_tag": o.get("asset_tag") or "",
                "status": _val(o.get("status")), "site": _val(o.get("site")), "location": _val(o.get("location")), "rack": _val(o.get("rack")),
                "position": _val(o.get("position")), "face": _val(o.get("face")), "primary_ip4": _val(_g(o, "primary_ip4", "address")),
                "description": o.get("description") or "", "comments": o.get("comments") or ""}
    if kind == "racks":
        return {"name": o.get("name") or "", "site": _val(o.get("site")), "location": _val(o.get("location")), "u_height": _val(o.get("u_height"))}
    if kind == "device_types":
        return {"manufacturer": _val(o.get("manufacturer")), "model": o.get("model") or "", "u_height": _val(o.get("u_height")),
                "is_full_depth": _val(o.get("is_full_depth"))}
    if kind in ("interfaces", "front_ports", "rear_ports"):
        return {"device": _val(o.get("device")), "name": o.get("name") or "", "type": _val(o.get("type")), "label": o.get("label") or "",
                "description": o.get("description") or "", "speed": _val(o.get("speed")), "rear_port": _val(o.get("rear_port")),
                "positions": _val(o.get("positions"))}
    if kind == "cables":
        def side(key):
            t = (o.get(key) or [None])[0] or {}
            obj = t.get("object") or {}
            return _val(obj.get("device")), _val(obj.get("name")), (t.get("object_type") or ""), len(o.get(key) or [])
        ad, an, at, ac = side("a_terminations"); bd, bn, bt, bc = side("b_terminations")
        return {"side_a_device": ad, "side_a_name": an, "side_a_type": at, "side_b_device": bd, "side_b_name": bn, "side_b_type": bt,
                "type": _val(o.get("type")), "status": _val(o.get("status")), "label": o.get("label") or "", "color": o.get("color") or "",
                "length": _val(o.get("length")), "length_unit": _val(o.get("length_unit")), "description": o.get("description") or "",
                "_multi": ac > 1 or bc > 1}
    return o


def _json_kind(o: dict) -> Optional[str]:
    if "a_terminations" in o:
        return "cables"
    if "device_type" in o and "name" in o:
        return "devices"
    if "manufacturer" in o and "model" in o and "u_height" in o and "device" not in o:
        return "device_types"
    if "u_height" in o and "site" in o and "name" in o:
        return "racks"
    if "device" in o and "rear_port" in o:
        return "front_ports"
    if "device" in o and "positions" in o:
        return "rear_ports"
    if "device" in o and "name" in o and "type" in o:
        return "interfaces"
    return None


def load_files(files: list[tuple[str, bytes]], delimiter: str = "") -> tuple[dict[str, list[dict]], list[dict]]:
    """-> ({art: [zeile, …]}, [{datei, art, zeilen}])"""
    if not files:
        raise ValueError("Keine Datei hochgeladen")
    if len(files) > MAX_FILES:
        raise ValueError(f"Höchstens {MAX_FILES} Dateien je Import")
    data: dict[str, list[dict]] = {}
    info: list[dict] = []
    for name, raw in files:
        stripped = raw.lstrip(b"\xef\xbb\xbf \r\n\t")
        if stripped[:1] in (b"{", b"["):
            try:
                doc = json.loads(importer.decode_csv(raw))
            except json.JSONDecodeError as e:
                raise ValueError(f"{name}: ungültiges JSON ({e})")
            rows = doc.get("results") if isinstance(doc, dict) else doc
            if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
                raise ValueError(f"{name}: erwartet wird eine NetBox-API-Antwort mit „results“ oder eine Liste von Objekten")
            kind = _json_kind(rows[0])
            if not kind:
                raise ValueError(f"{name}: Art der Daten nicht erkannt (Geräte, Racks, Gerätetypen, Interfaces, Front-/Rear-Ports oder Kabel)")
            flat = [_flatten_json(kind, r) for r in rows]
        else:
            headers, rows = importer.parse_csv(raw, delimiter)
            if not headers or not rows:
                raise ValueError(f"{name}: keine Datenzeilen")
            cols = {_hdr(h) for h in headers}
            kind = classify(cols)
            if not kind:
                raise ValueError(f"{name}: Art der Datei nicht erkannt. Erwartet wird der NetBox-Export „All data“ (CSV) von Geräten, Racks, Gerätetypen, "
                                 f"Interfaces, Front-/Rear-Ports oder Kabeln; Spalten: {', '.join(headers[:12])}")
            flat = [{_hdr(k): v for k, v in r.items()} for r in rows]
        data.setdefault(kind, []).extend(flat)
        info.append({"file": name, "kind": kind, "rows": len(flat)})
    return data, info


# ── Abbildung NetBox -> Strippenwerk ──────────────────────────────────────────

TYPE_KEYWORDS = [                                   # (Schlüsselwörter im Namen der Rolle/des Gerätetyps, Strippenwerk-Typ); erster Treffer gilt
    (("patch panel", "patchpanel", "patchfeld", "patch-panel"), "patchpanel"), (("outlet", "faceplate", "dose", "wall jack"), "outlet"),
    (("firewall", "fortigate", "palo alto"), "firewall"), (("access point", "wireless", "wlan", "wifi"), "ap"), (("router",), "router"),
    (("scalance", "industrial switch", "industrie-switch"), "ot_switch"), (("switch",), "switch"), (("server", "hypervisor", "esx"), "server"), (("pdu", "power distribution"), "pdu"), (("ups", "usv"), "ups"),
    (("transformer", "trafo"), "transformer"), (("panelboard", "distribution board", "verteiler", "unterverteilung"), "distribution"),
    (("fuse", "sicherung", "circuit breaker"), "fuse"),
    (("brandmeldezentrale", "fire alarm panel", "fire panel"), "fire_panel"), (("brandmelder", "smoke detector", "fire detector"), "fire_detector"),
    (("einbruchmelde", "intrusion panel"), "alarm_panel"), (("access controller", "zutrittscontroller", "door controller"), "access_control"),
    (("card reader", "kartenleser", "zutrittsleser", "badge reader"), "card_reader"), (("video recorder", "videorekorder", "nvr"), "video_recorder"),
    (("camera", "kamera"), "camera"), (("hvac", "klimaanlage", "lüftung"), "hvac"), (("lighting", "lichtsteuerung"), "lighting"),
    (("building automation", "bms", "ddc"), "bms"),
    (("plc", "sps", "controller"), "plc"), (("hmi", "operator panel"), "hmi"),
    (("i/o", "io module", "io-module"), "io_module"), (("drive", "frequenzumrichter", "inverter"), "drive"), (("power supply", "netzteil"), "power_supply"),
    (("cable management", "kabelführung", "cable manager"), "cable_mgmt"), (("blank", "filler", "blende"), "blank_panel"), (("shelf", "fachboden"), "shelf"),
    (("media converter", "medienkonverter"), "media_converter"), (("ntp", "time server", "zeitserver"), "timeserver"), (("sbc",), "sbc"),
    (("pbx", "tk-anlage"), "pbx"), (("voice gateway",), "voice_gateway"), (("phone", "telefon"), "phone"), (("gateway",), "gateway"),
]
STATUS_MAP = {"active": "active", "planned": "planned", "staged": "planned", "inventory": "planned", "offline": "retired",
              "decommissioning": "retired", "failed": "active"}
CABLE_TYPE_MAP = {"cat5": "Cat5e", "cat5e": "Cat5e", "cat6": "Cat6", "cat6a": "Cat6A", "cat7": "Cat7", "cat7a": "Cat7A",
                  "mmf-om3": "LWL-MM-OM3", "mmf-om4": "LWL-MM-OM4", "mmf": "LWL-MM-OM3", "smf-os2": "LWL-SM-OS2", "smf": "LWL-SM-OS2"}
LENGTH_M = {"m": 1.0, "cm": 0.01, "km": 1000.0, "ft": 0.3048, "in": 0.0254, "mi": 1609.344}
VIRTUAL_IFACE = ("virtual", "lag", "bridge")
FIBER_PORTS = ("lc", "sc", "st", "fc", "mtrj", "mpo", "splice")


def guess_type(role: str, model: str, type_map: dict[str, str]) -> str:
    for key in (role, model):
        if key and key.strip().lower() in type_map:
            return type_map[key.strip().lower()]
    for text in (role, model):
        t = (text or "").lower()
        for words, typ in TYPE_KEYWORDS:
            if any(w in t for w in words):
                return typ
    return "other"


def iface_medium(t: str) -> tuple[str, Optional[int]]:
    """NetBox-Interface-Typ ('1000base-t', '10gbase-x-sfpp', …) -> (Medium, Geschwindigkeit in Mbit/s)."""
    t = (t or "").lower()
    m = re.match(r"^(\d+(?:\.\d+)?)(base|gbase)", t)
    speed = None
    if m:
        v = float(m.group(1))
        speed = int(v * (1000 if m.group(2) == "gbase" else 1))
    if "qsfp" in t or "osfp" in t or "cfp" in t:
        return "QSFP", speed
    if "sfp28" in t or "sfp-28" in t:
        return "SFP28", speed
    if "sfpp" in t or "sfp+" in t:
        return "SFP+", speed
    if "sfp" in t:
        return "SFP", speed
    if re.search(r"base-(t|tx|cx)$|base-t$", t) or t.endswith(("base-t", "base-tx", "base-t1")):
        return "RJ45", speed
    if "lx" in t or "sx" in t or "base-x" in t or "base-lr" in t or "base-sr" in t or "base-er" in t:
        return "LWL", speed
    return "", speed


def front_medium(t: str) -> str:
    t = (t or "").lower()
    if t.startswith(FIBER_PORTS):
        return "LWL"
    if t.startswith(("8p", "rj45", "rj-45", "6p")):
        return "RJ45" if t.startswith(("8p", "rj")) else ""
    return ""


def _int(v: Any) -> Optional[int]:
    try:
        return int(float(str(v).strip().replace(",", ".")))
    except (ValueError, TypeError):
        return None


def _seg(s: str) -> str:
    return re.sub(r"[/>]", "-", str(s or "").strip())


def _bool(v: Any, default: bool = True) -> bool:
    s = str(v).strip().lower()
    return default if s == "" else s in ("true", "1", "yes", "ja", "t", "y")


def _ip(v: str) -> str:
    return str(v or "").split("/")[0].strip()


class Plan:
    """Aus den hochgeladenen Daten abgeleitete Datensätze für importer.run und die Nachbearbeitung."""

    def __init__(self, data: dict[str, list[dict]], type_map: Optional[dict[str, str]] = None, site_map: Optional[dict[str, str]] = None,
                 site_codes: Optional[dict[str, str]] = None):
        self.type_map = {k.strip().lower(): v for k, v in (type_map or {}).items()}
        self.site_map = {k.strip().lower(): v for k, v in (site_map or {}).items()}
        self.site_codes = site_codes or {}                  # vorhandene Standorte: Name (klein) -> Code
        self.warnings: list[str] = []
        self.records: list[dict] = []
        self.racks: dict[str, dict] = {}                    # Location-Pfad des Racks -> {units}
        self.positions: dict[str, dict] = {}                # Gerätename (klein) -> {rack_path, position, height, side}
        self.peers: list[tuple[str, str, str]] = []         # (Gerät, Vorderseite, Rückseite)
        self.rearmap: dict[tuple[str, str], str] = {}       # (Gerät klein, Rear-Port klein) -> Portname bei uns
        self.cables: list[dict] = data.get("cables", [])
        self.meta: dict[str, dict] = {}                     # Gerätename (klein) -> {"tags": [...], "fields": {key: Wert}}
        self._build(data)

    def site(self, name: str) -> str:
        n = (name or "").strip()
        if n.lower() in self.site_map:
            return _seg(self.site_map[n.lower()])
        return _seg(self.site_codes.get(n.lower(), n))

    def _build(self, data: dict[str, list[dict]]) -> None:
        dtypes = {(r.get("model") or "").strip().lower(): r for r in data.get("device_types", [])}
        rack_units = {}
        for r in data.get("racks", []):
            rack_units[((r.get("site") or "").strip().lower(), (r.get("name") or "").strip().lower())] = _int(r.get("u_height"))
        ports: dict[str, list[dict]] = {}

        def add_port(dev: str, p: dict) -> None:
            lst = ports.setdefault(dev.strip().lower(), [])
            if all(x["name"].lower() != p["name"].lower() for x in lst):
                lst.append(p)
            else:
                self.warnings.append(f"{dev}: Port '{p['name']}' kommt mehrfach vor – erster Eintrag gilt")

        for r in data.get("interfaces", []):
            if (r.get("type") or "").strip().lower() in VIRTUAL_IFACE:
                continue
            medium, speed = iface_medium(r.get("type", ""))
            add_port(r.get("device", ""), {"name": (r.get("name") or "").strip(), "medium": medium, "speed_mbps": speed,
                                           "description": (r.get("description") or r.get("label") or "").strip()})
        rears: dict[str, list[dict]] = {}
        for r in data.get("rear_ports", []):
            rears.setdefault((r.get("device") or "").strip().lower(), []).append(r)
        fronts: dict[str, list[dict]] = {}
        for r in data.get("front_ports", []):
            fronts.setdefault((r.get("device") or "").strip().lower(), []).append(r)
        for dev in sorted(set(rears) | set(fronts)):
            fr, rr = fronts.get(dev, []), rears.get(dev, [])
            one_to_one = bool(fr) and len(fr) == len(rr) and len({(f.get("rear_port") or "").strip().lower() for f in fr}) == len(fr) \
                and all(_int(r.get("positions")) in (None, 1) for r in rr)
            if one_to_one:                                          # Patchfeld: je Vorderseite genau eine Rückseite („…-back“, verknüpft)
                for f in fr:
                    fn = (f.get("name") or "").strip()
                    add_port(dev, {"name": fn, "medium": front_medium(f.get("type", "")), "speed_mbps": None, "description": (f.get("description") or f.get("label") or "").strip()})
                    add_port(dev, {"name": fn + "-back", "medium": front_medium(f.get("type", "")), "speed_mbps": None, "description": ""})
                    rname = (f.get("rear_port") or "").strip()
                    self.rearmap[(dev, rname.lower())] = fn + "-back"
                    self.peers.append((dev, fn, fn + "-back"))
            else:
                for f in fr:
                    add_port(dev, {"name": (f.get("name") or "").strip(), "medium": front_medium(f.get("type", "")), "speed_mbps": None,
                                   "description": (f.get("description") or "").strip()})
                for r in rr:
                    add_port(dev, {"name": (r.get("name") or "").strip(), "medium": front_medium(r.get("type", "")), "speed_mbps": None,
                                   "description": (r.get("description") or "").strip()})
                if fr or rr:
                    self.warnings.append(f"{dev}: Vorder-/Rückseiten nicht 1:1 – Ports ohne Verknüpfung übernommen")

        for r in data.get("devices", []):
            name = (r.get("name") or "").strip()
            if not name:
                continue
            role, model = (r.get("role") or "").strip(), (r.get("device_type") or "").strip()
            dt = dtypes.get(model.lower(), {})
            site = self.site(r.get("site", ""))
            loc = (r.get("location") or "").strip()
            rack = (r.get("rack") or "").strip()
            path = "/".join(x for x in (site, _seg(loc), _seg(rack)) if x) if site else ""
            if site and not loc and not rack:
                path = site                                          # nur Standort -> Standard-Location „Allgemein“
            if site and rack and not loc:
                path = f"{site}/{importer.DEFAULT_LOCATION}/{_seg(rack)}"
            rec = {"hostname": name, "type": guess_type(role, model, self.type_map), "vendor": (r.get("manufacturer") or dt.get("manufacturer") or "").strip(),
                   "model": model, "serial": (r.get("serial") or "").strip(), "mgmt_ip": _ip(r.get("primary_ip4", "")),
                   "status": STATUS_MAP.get((r.get("status") or "").strip().lower(), ""), "location": path,
                   "note": (r.get("description") or r.get("comments") or "").strip(), "ext_id": "",
                   "site_name": "", "ports": ports.get(name.lower(), [])}
            self.records.append(rec)
            m = _meta_of(r)
            if m["tags"] or m["fields"]:
                self.meta[name.lower()] = m
            if rack and site:
                rpath = f"{site}/{importer.DEFAULT_LOCATION}/{_seg(rack)}" if not loc else f"{site}/{_seg(loc)}/{_seg(rack)}"
                self.racks.setdefault(rpath, {"units": rack_units.get(((r.get("site") or "").strip().lower(), rack.lower()))})
                pos = _int(r.get("position"))
                if pos:
                    face = (r.get("face") or "front").strip().lower()
                    full = _bool(dt.get("is_full_depth"), True)
                    self.positions[name.lower()] = {"rack": rpath, "position": pos, "height": _int(dt.get("u_height")) or 1,
                                                    "side": "rear" if face == "rear" else ("both" if full else "front")}
        known = {rec["hostname"].lower() for rec in self.records}
        for dev in ports:
            if dev not in known:
                self.warnings.append(f"Ports für '{dev}' übersprungen: das Gerät fehlt in der Geräte-Datei")

    # ── Nachbearbeitung innerhalb der Importer-Transaktion ────────────────────

    def post(self, actor: str):
        def apply(c: sqlite3.Connection, now: float) -> dict:
            out = {"racks": 0, "positions": 0, "peers": 0, "cables": {"created": 0, "unchanged": 0, "errors": 0}, "items": [], "warnings": list(self.warnings), "errors": 0}
            rack_ids: dict[str, int] = {}
            for path, info in self.racks.items():
                try:
                    lid = importer._resolve_location(c, path, False)
                except ValueError:
                    continue
                if lid:
                    c.execute("UPDATE locations SET kind = 'rack', rack_units = COALESCE(?, rack_units, ?) WHERE id = ?",
                              (info["units"], importer_default_units(), lid))
                    rack_ids[path] = lid
                    out["racks"] += 1
            for dev, pos in self.positions.items():
                lid = rack_ids.get(pos["rack"])
                d = c.execute("SELECT id, location_id FROM devices WHERE hostname = ? COLLATE NOCASE", (dev,)).fetchone()
                if not lid or not d or d["location_id"] != lid:
                    continue
                units = c.execute("SELECT rack_units FROM locations WHERE id = ?", (lid,)).fetchone()["rack_units"] or importer_default_units()
                if pos["position"] + pos["height"] - 1 > units:
                    out["warnings"].append(f"{dev}: Position {pos['position']} + {pos['height']} HE passt nicht in das Rack ({units} HE) – ohne Position übernommen")
                    continue
                c.execute("UPDATE devices SET rack_position = ?, height_u = ?, mount_side = ? WHERE id = ?", (pos["position"], pos["height"], pos["side"], d["id"]))
                out["positions"] += 1
            for dev, front, back in self.peers:
                f, b = _port(c, dev, front), _port(c, dev, back)
                if f and b:
                    c.execute("UPDATE ports SET peer_port_id = ? WHERE id = ?", (b, f))
                    c.execute("UPDATE ports SET peer_port_id = ? WHERE id = ?", (f, b))
                    out["peers"] += 1
            out.update({"tags_new": 0, "tags_set": 0, "fields_set": 0})
            for dev, m in self.meta.items():
                d = c.execute("SELECT id FROM devices WHERE hostname = ? COLLATE NOCASE", (dev,)).fetchone()
                if d:
                    _apply_meta(c, "device", d["id"], m, dev, out)
            self._cables(c, actor, now, out)
            out["errors"] = out["cables"]["errors"]
            return out
        return apply

    def _endpoint(self, c: sqlite3.Connection, row: dict, side: str) -> int:
        dev = (row.get(f"side_{side}_device") or "").strip()
        name = (row.get(f"side_{side}_name") or "").strip()
        typ = (row.get(f"side_{side}_type") or "").lower()
        if not dev or not name:
            raise ValueError(f"Seite {side.upper()}: Gerät oder Port fehlt")
        if "," in name:
            raise ValueError(f"Seite {side.upper()}: mehrere Terminierungen ({name}) werden nicht unterstützt")
        if typ and not any(k in typ for k in ("interface", "frontport", "front_port", "rearport", "rear_port")):
            raise ValueError(f"Seite {side.upper()}: Terminierung vom Typ '{typ}' wird nicht unterstützt (nur Interfaces, Front- und Rear-Ports)")
        if "rear" in typ:
            name = self.rearmap.get((dev.lower(), name.lower()), name)
        pid = _port(c, dev, name)
        if not pid:
            raise ValueError(f"Seite {side.upper()}: Port '{name}' an Gerät '{dev}' nicht gefunden")
        return pid

    def _cables(self, c: sqlite3.Connection, actor: str, now: float, out: dict) -> None:
        types = {r["name"].lower(): r["name"] for r in c.execute("SELECT name FROM cable_types")}
        for i, row in enumerate(self.cables, 1):
            label = (row.get("label") or "").strip()
            ref = label or f"{row.get('side_a_device', '')}:{row.get('side_a_name', '')} ↔ {row.get('side_b_device', '')}:{row.get('side_b_name', '')}"
            try:
                if row.get("_multi"):
                    raise ValueError("mehrere Terminierungen je Seite werden nicht unterstützt")
                a, b = self._endpoint(c, row, "a"), self._endpoint(c, row, "b")
                if a == b:
                    raise ValueError("beide Seiten sind derselbe Port")
                lo, hi = (a, b) if a < b else (b, a)
                same = c.execute("SELECT 1 FROM cables WHERE port_a_id = ? AND port_b_id = ?", (lo, hi)).fetchone()
                if same:
                    out["cables"]["unchanged"] += 1
                    continue
                busy = c.execute("SELECT 1 FROM cables WHERE port_a_id IN (?, ?) OR port_b_id IN (?, ?)", (a, b, a, b)).fetchone()
                if busy:
                    raise ValueError("einer der Ports ist bereits mit einem anderen Kabel belegt – nicht überschrieben")
                t = (row.get("type") or "").strip().lower()
                ctype = types.get(CABLE_TYPE_MAP.get(t, t).lower()) or types.get("other") or "other"
                length = None
                if str(row.get("length") or "").strip():
                    try:
                        length = round(float(str(row["length"]).replace(",", ".")) * LENGTH_M.get((row.get("length_unit") or "m").strip().lower(), 1.0), 3)
                    except ValueError:
                        out["warnings"].append(f"Kabel {ref}: Länge '{row.get('length')}' nicht lesbar – ohne Länge übernommen")
                color = (row.get("color") or "").strip()
                if re.fullmatch(r"[0-9a-fA-F]{6}", color):
                    color = "#" + color.lower()
                prov = 1 if (row.get("status") or "").strip().lower() == "planned" else 0
                cur = c.execute("""INSERT INTO cables(port_a_id, port_b_id, cable_label, cable_type, length_m, color, note, created_by, created_at, provisional)
                             VALUES (?,?,?,?,?,?,?,?,?,?)""",
                          (lo, hi, label, ctype, length, color, (row.get("description") or "").strip(), actor, now, prov))
                out["cables"]["created"] += 1
                m = _meta_of(row)
                if m["tags"] or m["fields"]:
                    _apply_meta(c, "cable", cur.lastrowid, m, ref, out)
            except ValueError as e:
                out["cables"]["errors"] += 1
                out["items"].append({"row": i, "cable": ref, "outcome": "error", "message": str(e)})


def _meta_of(row: dict) -> dict:
    """Tags (kommagetrennt) und Feldwerte (``cf_<name>``) einer Importzeile."""
    tags = [t.strip() for t in str(row.get("tags") or "").split(",") if t.strip()]
    fields = {k[3:]: str(v).strip() for k, v in row.items() if k.startswith("cf_") and v not in (None, "") and str(v).strip()}
    return {"tags": list(dict.fromkeys(tags)), "fields": fields}


def _apply_meta(c: sqlite3.Connection, otype: str, oid: int, m: dict, ref: str, out: dict) -> None:
    """Tags anlegen/zuweisen und Feldwerte setzen (innerhalb der Importer-Transaktion)."""
    from fastapi import HTTPException
    from .routers.meta import _normalise
    for name in m["tags"]:
        t = c.execute("SELECT id FROM tags WHERE name = ? COLLATE NOCASE", (name[:40],)).fetchone()
        if not t:
            tid = c.execute("INSERT INTO tags(name) VALUES (?)", (name[:40],)).lastrowid
            out["tags_new"] += 1
        else:
            tid = t["id"]
        if c.execute("INSERT OR IGNORE INTO tag_assignments(tag_id, object_type, object_id) VALUES (?,?,?)", (tid, otype, oid)).rowcount:
            out["tags_set"] += 1
    for key, raw in m["fields"].items():
        f = c.execute("SELECT * FROM custom_fields WHERE key = ?", (key,)).fetchone()
        if not f:
            msg = f"Feld '{key}' ({ref}) übersprungen: das Feld gibt es nicht – zuvor unter Verwaltung → Tags und Felder anlegen"
            if msg not in out["warnings"]:
                out["warnings"].append(msg)
            continue
        if otype not in json.loads(f["applies_to"]):
            msg = f"Feld '{key}' gilt nicht für {otype} – übersprungen"
            if msg not in out["warnings"]:
                out["warnings"].append(msg)
            continue
        try:
            norm = _normalise(dict(f), raw)
        except HTTPException as e:
            out["warnings"].append(f"{ref}: {e.detail} – übersprungen")
            continue
        if norm is None:
            continue
        c.execute("INSERT INTO custom_field_values(field_id, object_type, object_id, value) VALUES (?,?,?,?) "
                  "ON CONFLICT(field_id, object_type, object_id) DO UPDATE SET value = excluded.value", (f["id"], otype, oid, norm))
        out["fields_set"] += 1


def importer_default_units() -> int:
    from .rackmount import DEFAULT_RACK_UNITS
    return DEFAULT_RACK_UNITS


def _port(c: sqlite3.Connection, dev: str, name: str) -> Optional[int]:
    r = c.execute("SELECT p.id FROM ports p JOIN devices d ON d.id = p.device_id WHERE d.hostname = ? COLLATE NOCASE AND p.name = ? COLLATE NOCASE",
                  (dev, name)).fetchone()
    return r["id"] if r else None
