"""Checkmk: Up/Down für Geräte mit Quelle „checkmk“."""
import pytest

from app import checkmk_api, db


@pytest.fixture()
def cmk(client, admin, monkeypatch):
    calls = []

    def fake(cfg, method, path, body=None, headers=None, timeout=15):
        calls.append(path)
        hosts = [("SW-Core-01", 0, 1), ("sw-down", 1, 1), ("sw-unreach", 2, 1), ("sw-new", 0, 0), ("sw-manual", 0, 1)]
        if "Check_MK" in path:
            mk = [("sw-snmp-ok", 0, "[snmp] Success, execution time 2 sec"), ("sw-snmp-broken", 2, "[snmp] Cannot fetch system description OID")]
            return 200, {"value": [{"extensions": {"host_name": n, "state": s, "plugin_output": o}} for n, s, o in mk]}
        if "/service/" in path:
            svc = [("sw-ping-lost", 2, "CRITICAL - 10.0.0.1: rta nan, lost 100%"), ("sw-ping-ok", 0, "OK - rta 1ms lost 0%")]
            return 200, {"value": [{"extensions": {"host_name": n, "state": s, "plugin_output": o}} for n, s, o in svc]}
        out = {"sw-silent": "No IP packet received for 15.7 s (deadline is 15.000000 s)", "sw-ping-ok": "No IP packet received for 15.7 s"}
        out.update({"sw-snmp-ok": "No IP packet received for 15.7 s", "sw-snmp-broken": "Packet received via smart PING"})
        hosts += [("sw-snmp-ok", 0, 1), ("sw-snmp-broken", 0, 1)]
        hosts += [("sw-ping-lost", 0, 1), ("sw-ping-ok", 0, 1), ("sw-silent", 0, 1)]     # Checkmk zeigt per Regel UP
        return 200, {"value": [{"id": n, "extensions": {"name": n, "state": s, "has_been_checked": c, "plugin_output": out.get(n, "")}} for n, s, c in hosts]}
    checkmk_api._state_cache.clear()
    monkeypatch.setattr(checkmk_api, "request", fake)
    assert client.put("/api/admin/checkmk-api", headers=admin, json={"enabled": True, "api_url": "http://cmk.example.test/mysite", "user": "u", "secret": "s"}).status_code == 200
    return calls


def _device(client, admin, name, source="checkmk"):
    r = client.post("/api/devices", headers=admin, json={"hostname": name, "type": "switch"})
    assert r.status_code in (200, 201), r.text
    db.execute("UPDATE devices SET source = ? WHERE id = ?", (source, r.json()["id"]))
    return r.json()["id"]


def test_states_only_for_checkmk_devices(client, admin, cmk):
    ids = {n: _device(client, admin, n) for n in ("sw-core-01", "sw-down", "sw-unreach", "sw-new", "sw-gone")}
    manual = _device(client, admin, "sw-manual", source="manual")
    query = ",".join(str(i) for i in [*ids.values(), manual])
    r = client.get(f"/api/checkmk/states?ids={query}", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json() == {str(ids["sw-core-01"]): "up", str(ids["sw-down"]): "down", str(ids["sw-unreach"]): "unreach",
                        str(ids["sw-new"]): "pending", str(ids["sw-gone"]): "missing"}
    client.get(f"/api/checkmk/states?ids={query}", headers=admin)
    assert len(cmk) == 3                                                  # zwischengespeichert


def test_states_follow_the_ping_not_the_translated_host_state(client, admin, cmk):
    ids = {n: _device(client, admin, n) for n in ("sw-ping-lost", "sw-ping-ok", "sw-silent")}
    r = client.get(f"/api/checkmk/states?ids={','.join(str(i) for i in ids.values())}", headers=admin)
    assert r.json() == {str(ids["sw-ping-lost"]): "down", str(ids["sw-ping-ok"]): "up", str(ids["sw-silent"]): "down"}


def test_states_use_snmp_or_agent_result(client, admin, cmk):
    ids = {n: _device(client, admin, n) for n in ("sw-snmp-ok", "sw-snmp-broken")}
    r = client.get(f"/api/checkmk/states?ids={','.join(str(i) for i in ids.values())}", headers=admin)
    assert r.json() == {str(ids["sw-snmp-ok"]): "up", str(ids["sw-snmp-broken"]): "up"}


def test_states_without_checkmk_devices_asks_nothing(client, admin, cmk):
    manual = _device(client, admin, "sw-manual", source="manual")
    assert client.get(f"/api/checkmk/states?ids={manual},x", headers=admin).json() == {}
    assert cmk == []


def test_states_need_login(client, cmk):
    assert client.get("/api/checkmk/states?ids=1").status_code == 401
