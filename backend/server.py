#!/usr/bin/env python3
"""Smart Farming demo backend.

A dependency-free HTTP server that serves the dashboard frontend and exposes
JSON APIs with authenticated dummy/simulated irrigation data.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import secrets
import time
from datetime import datetime
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = BASE_DIR / "frontend"
PASSWORD = os.environ.get("SMART_FARM_PASSWORD", "change-me-before-public-use")
SESSION_COOKIE = "smartfarm_session"
SESSIONS: dict[str, float] = {}
LOGIN_ATTEMPTS: dict[str, list[float]] = {}
SESSION_TTL = 60 * 60 * 12
LOGIN_WINDOW = 60
LOGIN_MAX_ATTEMPTS = 8

START_TIME = time.time()
EVENTS: list[dict[str, Any]] = []
COMMAND_LOG: list[dict[str, Any]] = []

STATE: dict[str, Any] = {
    "system": {
        "name": "Smart Farming",
        "subtitle": "IoT Irrigation System",
        "status": "ONLINE",
        "mode": "AUTO",
        "lastSync": "",
        "gateway": "LoRa Gateway #1",
    },
    "zones": [
        {"id": "zone-a", "name": "ZONA A", "relay": "RELAY 1", "pin": 18, "status": "Aktif", "mode": "AUTO", "duration": 10, "soil": 32, "valve": "OPEN", "active": True, "order": 1, "description": "Bedengan cabai sisi utara"},
        {"id": "zone-b", "name": "ZONA B", "relay": "RELAY 2", "pin": 19, "status": "Standby", "mode": "AUTO", "duration": 10, "soil": 45, "valve": "CLOSE", "active": True, "order": 2, "description": "Bedengan tomat tengah"},
        {"id": "zone-c", "name": "ZONA C", "relay": "RELAY 3", "pin": 21, "status": "Standby", "mode": "AUTO", "duration": 10, "soil": 28, "valve": "CLOSE", "active": True, "order": 3, "description": "Bedengan melon dripline"},
        {"id": "zone-d", "name": "ZONA D", "relay": "RELAY 4", "pin": 22, "status": "Standby", "mode": "AUTO", "duration": 10, "soil": 40, "valve": "CLOSE", "active": True, "order": 4, "description": "Area polybag percobaan"},
    ],
    "pumps": [
        {"id": "pump-1", "name": "Pompa Distribusi (P1)", "status": "ON", "pressure": 2.6, "current": 3.2, "type": "Distribusi"},
        {"id": "pump-2", "name": "Pompa Bilas Hujan (P2)", "status": "OFF", "pressure": 0.0, "current": 0.0, "type": "Bilas Hujan"},
        {"id": "pump-3", "name": "Pompa Nutrisi (P3)", "status": "OFF", "pressure": 0.0, "current": 0.0, "type": "Fertigasi"},
    ],
    "nodes": [
        {"id": "gateway", "name": "Gateway", "rssi": -48, "battery": 100, "status": "ONLINE", "updated": "16:45:10"},
        {"id": "node-a", "name": "Node Zona A", "rssi": -72, "battery": 88, "status": "ONLINE", "updated": "16:45:02"},
        {"id": "node-b", "name": "Node Zona B", "rssi": -77, "battery": 74, "status": "ONLINE", "updated": "16:44:58"},
        {"id": "node-c", "name": "Node Zona C", "rssi": -83, "battery": 61, "status": "ONLINE", "updated": "16:44:51"},
        {"id": "node-d", "name": "Node Zona D", "rssi": -69, "battery": 93, "status": "ONLINE", "updated": "16:45:08"},
    ],
    "rules": [
        {"id": "rule-1", "name": "Irigasi Otomatis Zona A", "enabled": True, "logic": "AND", "conditions": [{"sensor": "Soil Moisture Zona A", "operator": "<", "value": "35%"}, {"sensor": "Rain Sensor", "operator": "=", "value": "Tidak Hujan"}], "actions": [{"device": "RELAY 1 - ZONA A", "action": "ON", "duration": "10 menit"}]},
        {"id": "rule-2", "name": "Irigasi Pagi", "enabled": True, "logic": "OR", "conditions": [{"sensor": "Jam", "operator": "antara", "value": "06:00-07:00"}, {"sensor": "Soil Moisture semua zona", "operator": "<", "value": "38%"}], "actions": [{"device": "Zona berstatus kering", "action": "ON", "duration": "8 menit"}]},
        {"id": "rule-3", "name": "Bilas Hujan Setelah Hujan", "enabled": True, "logic": "AND", "conditions": [{"sensor": "Rain Sensor", "operator": "=", "value": "Hujan berhenti"}, {"sensor": "Durasi Tidak Hujan", "operator": ">", "value": "10 menit"}], "actions": [{"device": "Pompa Bilas Hujan", "action": "ON", "duration": "5 menit"}]},
        {"id": "rule-4", "name": "Fertigasi Nutrisi A", "enabled": True, "logic": "AND", "conditions": [{"sensor": "Jadwal Fertigasi", "operator": "=", "value": "Aktif"}, {"sensor": "EC Nutrisi", "operator": "<", "value": "1.8 mS/cm"}], "actions": [{"device": "Pompa Nutrisi", "action": "ON", "duration": "3 menit"}]},
    ],
    "parameters": {
        "systemModeDefault": "AUTO",
        "sensorReadInterval": 30,
        "serverSendInterval": 60,
        "defaultIrrigationDuration": 10,
        "rainFlushDuration": 5,
        "soilLowThreshold": 35,
        "soilHighThreshold": 70,
        "temperatureUnit": "°C",
        "language": "Indonesia",
        "telegramEnabled": True,
        "otaEnabled": True,
    },
}


def now_text() -> str:
    return datetime.now().strftime("%d %b %Y - %H:%M:%S")


def log_event(level: str, title: str, detail: str) -> None:
    EVENTS.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "level": level, "title": title, "detail": detail})
    del EVENTS[12:]


def seed_events() -> None:
    if EVENTS:
        return
    log_event("warning", "Risiko jamur sedang", "Leaf wetness tinggi selama 35 menit")
    log_event("critical", "Soil moisture Zona C rendah", "Nilai 28%, di bawah ambang 35%")
    log_event("info", "Bilas hujan siap", "Hujan ringan terdeteksi 12 menit lalu")


def simulated_metrics() -> dict[str, Any]:
    elapsed = time.time() - START_TIME
    wave = math.sin(elapsed / 32.0)
    rain_wave = max(0, math.sin(elapsed / 95.0) - 0.68)
    temp = 28.4 + wave * 1.3 + random.uniform(-0.15, 0.15)
    humidity = 78 + math.cos(elapsed / 45.0) * 5 + random.uniform(-1.0, 1.0)
    rainfall = round(rain_wave * 3.2, 2)
    leaf_wetness = int(58 + rain_wave * 30 + random.uniform(-3, 3))
    fungal_risk = int(min(96, max(12, humidity * 0.55 + leaf_wetness * 0.42 + rainfall * 4)))
    return {
        "temperature": round(temp, 1),
        "humidity": int(humidity),
        "rainfall": rainfall,
        "leafWetness": leaf_wetness,
        "fungalRisk": fungal_risk,
        "fungalStatus": "TINGGI" if fungal_risk >= 75 else "SEDANG" if fungal_risk >= 55 else "RENDAH",
        "lastUpdateSeconds": random.randint(8, 45),
        "rainStatus": "Hujan" if rainfall > 0.2 else "Tidak Hujan",
    }


def update_simulation() -> None:
    metrics = simulated_metrics()
    for idx, zone in enumerate(STATE["zones"]):
        drift = math.sin((time.time() - START_TIME) / (55 + idx * 11)) * 1.1
        if zone["valve"] == "OPEN":
            zone["soil"] = min(88, round(zone["soil"] + 0.25 + random.uniform(0, 0.35), 1))
            zone["status"] = "Aktif"
        else:
            zone["soil"] = max(18, round(zone["soil"] - 0.06 + drift * 0.05 + random.uniform(-0.08, 0.06), 1))
            zone["status"] = "Standby"
    for node in STATE["nodes"]:
        node["rssi"] = int(node["rssi"] + random.choice([-1, 0, 0, 1]))
        node["rssi"] = max(-96, min(-42, node["rssi"]))
        if node["id"] != "gateway":
            node["battery"] = max(15, min(100, node["battery"] - random.choice([0, 0, 0, 1])))
        node["updated"] = datetime.now().strftime("%H:%M:%S")
    STATE["system"]["lastSync"] = now_text()
    for zone in STATE["zones"]:
        if zone["soil"] < STATE["parameters"]["soilLowThreshold"] and not any(e["title"].endswith(zone["name"] + " rendah") for e in EVENTS[:4]):
            log_event("critical", f"Soil moisture {zone['name']} rendah", f"Nilai {zone['soil']}%, buka valve atau jalankan rule AUTO")
    if metrics["fungalRisk"] >= 76 and not any(e["title"] == "Risiko jamur tinggi" for e in EVENTS[:4]):
        log_event("warning", "Risiko jamur tinggi", "Pertimbangkan bilas hujan/fungisida sesuai SOP")


def chart_series() -> list[dict[str, Any]]:
    labels = ["00:00", "04:00", "08:00", "12:00", "16:00", "20:00"]
    colors = ["#5ee08a", "#46a6ff", "#ffcf5a", "#ff6b7a"]
    series = []
    for idx, zone in enumerate(STATE["zones"][:4]):
        base = float(zone["soil"])
        values = [max(15, min(92, round(base + (5 - i) * 2.1 + math.sin(i + idx) * 3, 1))) for i in range(len(labels))]
        values[-1] = zone["soil"]
        series.append({"name": zone["name"], "color": colors[idx], "values": values})
    return [{"labels": labels}, *series]


def dashboard_payload() -> dict[str, Any]:
    seed_events()
    update_simulation()
    metrics = simulated_metrics()
    return {
        "system": STATE["system"],
        "metrics": metrics,
        "zones": STATE["zones"],
        "pumps": STATE["pumps"],
        "nodes": STATE["nodes"],
        "alerts": EVENTS,
        "chart": chart_series(),
        "rules": STATE["rules"],
        "parameters": STATE["parameters"],
        "commandLog": COMMAND_LOG[:20],
    }


def public_api(path: str) -> bool:
    return path in {"/api/login", "/api/health"}


def parse_cookie(header: str | None) -> str | None:
    if not header:
        return None
    cookie = SimpleCookie()
    cookie.load(header)
    morsel = cookie.get(SESSION_COOKIE)
    return morsel.value if morsel else None


def is_authenticated(handler: SimpleHTTPRequestHandler) -> bool:
    token = parse_cookie(handler.headers.get("Cookie"))
    if not token:
        return False
    expires = SESSIONS.get(token)
    if not expires or expires < time.time():
        SESSIONS.pop(token, None)
        return False
    SESSIONS[token] = time.time() + SESSION_TTL
    return True


def client_ip(handler: SimpleHTTPRequestHandler) -> str:
    forwarded = handler.headers.get("CF-Connecting-IP") or handler.headers.get("X-Forwarded-For", "")
    return forwarded.split(",", 1)[0].strip() or handler.client_address[0]


def login_rate_limited(ip: str) -> bool:
    now = time.time()
    attempts = [ts for ts in LOGIN_ATTEMPTS.get(ip, []) if now - ts < LOGIN_WINDOW]
    LOGIN_ATTEMPTS[ip] = attempts
    return len(attempts) >= LOGIN_MAX_ATTEMPTS


def record_failed_login(ip: str) -> None:
    LOGIN_ATTEMPTS.setdefault(ip, []).append(time.time())


class SmartFarmHandler(SimpleHTTPRequestHandler):
    server_version = "SmartFarmHTTP/1.0"

    def translate_path(self, path: str) -> str:
        parsed = urlparse(path)
        clean = parsed.path
        if clean == "/":
            clean = "/index.html"
        return str(FRONTEND_DIR / clean.lstrip("/"))

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        super().end_headers()

    def json_response(self, payload: Any, status: int = 200, extra_headers: dict[str, str] | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/"):
            if not public_api(path) and not is_authenticated(self):
                self.json_response({"ok": False, "error": "UNAUTHORIZED"}, HTTPStatus.UNAUTHORIZED)
                return
            self.handle_api_get(path, parse_qs(parsed.query))
            return
        return super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        if not path.startswith("/api/"):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if not public_api(path) and not is_authenticated(self):
            self.json_response({"ok": False, "error": "UNAUTHORIZED"}, HTTPStatus.UNAUTHORIZED)
            return
        self.handle_api_post(path)

    def handle_api_get(self, path: str, query: dict[str, list[str]]) -> None:
        if path == "/api/health":
            self.json_response({"ok": True, "time": now_text()})
        elif path == "/api/me":
            self.json_response({"ok": True, "user": {"name": "Operator Kebun", "role": "Admin"}})
        elif path == "/api/dashboard":
            self.json_response({"ok": True, "data": dashboard_payload()})
        elif path == "/api/zones":
            self.json_response({"ok": True, "zones": STATE["zones"]})
        elif path == "/api/rules":
            self.json_response({"ok": True, "rules": STATE["rules"]})
        elif path == "/api/parameters":
            self.json_response({"ok": True, "parameters": STATE["parameters"]})
        elif path == "/api/logs":
            self.json_response({"ok": True, "commands": COMMAND_LOG, "alerts": EVENTS})
        else:
            self.json_response({"ok": False, "error": "NOT_FOUND"}, HTTPStatus.NOT_FOUND)

    def handle_api_post(self, path: str) -> None:
        body = self.read_json()
        if path == "/api/login":
            ip = client_ip(self)
            if login_rate_limited(ip):
                self.json_response({"ok": False, "error": "TERLALU_BANYAK_PERCOBAAN"}, HTTPStatus.TOO_MANY_REQUESTS)
                return
            submitted_password = str(body.get("password", ""))
            if not secrets.compare_digest(submitted_password, PASSWORD):
                record_failed_login(ip)
                self.json_response({"ok": False, "error": "PASSWORD_SALAH"}, HTTPStatus.UNAUTHORIZED)
                return
            LOGIN_ATTEMPTS.pop(ip, None)
            token = secrets.token_urlsafe(24)
            SESSIONS[token] = time.time() + SESSION_TTL
            secure_flag = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
            cookie = f"{SESSION_COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={SESSION_TTL}{secure_flag}"
            self.json_response({"ok": True, "user": {"name": "Operator Kebun", "role": "Admin"}}, extra_headers={"Set-Cookie": cookie})
        elif path == "/api/logout":
            token = parse_cookie(self.headers.get("Cookie"))
            if token:
                SESSIONS.pop(token, None)
            self.json_response({"ok": True}, extra_headers={"Set-Cookie": f"{SESSION_COOKIE}=; Path=/; Max-Age=0"})
        elif path == "/api/command":
            self.handle_command(body)
        elif path == "/api/zones":
            self.save_zone(body)
        elif path == "/api/rules":
            self.save_rule(body)
        elif path == "/api/parameters":
            STATE["parameters"].update(body)
            COMMAND_LOG.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "actor": "Operator Kebun", "action": "UPDATE_PARAMETERS", "target": "System", "status": "ACK"})
            self.json_response({"ok": True, "parameters": STATE["parameters"]})
        else:
            self.json_response({"ok": False, "error": "NOT_FOUND"}, HTTPStatus.NOT_FOUND)

    def handle_command(self, body: dict[str, Any]) -> None:
        target_id = body.get("targetId")
        action = body.get("action", "TOGGLE")
        target_type = body.get("targetType", "zone")
        status = "ACK"
        target_name = target_id
        if target_type == "zone":
            zone = next((z for z in STATE["zones"] if z["id"] == target_id), None)
            if not zone:
                self.json_response({"ok": False, "error": "ZONE_NOT_FOUND"}, HTTPStatus.NOT_FOUND)
                return
            zone["valve"] = "OPEN" if action == "ON" else "CLOSE"
            zone["status"] = "Aktif" if action == "ON" else "Standby"
            target_name = zone["name"]
            log_event("info", f"Valve {zone['name']} {zone['valve']}", f"Perintah manual {action} diterima gateway")
        elif target_type == "pump":
            pump = next((p for p in STATE["pumps"] if p["id"] == target_id), None)
            if not pump:
                self.json_response({"ok": False, "error": "PUMP_NOT_FOUND"}, HTTPStatus.NOT_FOUND)
                return
            pump["status"] = "ON" if action == "ON" else "OFF"
            pump["pressure"] = 2.4 if action == "ON" else 0.0
            pump["current"] = 3.0 if action == "ON" else 0.0
            target_name = pump["name"]
            log_event("info", f"{pump['name']} {pump['status']}", f"Perintah manual {action} diterima gateway")
        COMMAND_LOG.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "actor": "Operator Kebun", "action": action, "target": target_name, "status": status})
        del COMMAND_LOG[50:]
        self.json_response({"ok": True, "data": dashboard_payload()})

    def save_zone(self, body: dict[str, Any]) -> None:
        zone_id = body.get("id") or f"zone-{secrets.token_hex(3)}"
        existing = next((z for z in STATE["zones"] if z["id"] == zone_id), None)
        payload = {
            "id": zone_id,
            "name": body.get("name", "ZONA BARU"),
            "relay": body.get("relay", "RELAY X"),
            "pin": int(body.get("pin", 26)),
            "status": body.get("status", "Standby"),
            "mode": body.get("mode", "AUTO"),
            "duration": int(body.get("duration", 10)),
            "soil": float(body.get("soil", 42)),
            "valve": body.get("valve", "CLOSE"),
            "active": bool(body.get("active", True)),
            "order": int(body.get("order", len(STATE["zones"]) + 1)),
            "description": body.get("description", "Zona tambahan"),
        }
        if existing:
            existing.update(payload)
        else:
            STATE["zones"].append(payload)
        COMMAND_LOG.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "actor": "Operator Kebun", "action": "SAVE_ZONE", "target": payload["name"], "status": "SAVED"})
        self.json_response({"ok": True, "zones": STATE["zones"]})

    def save_rule(self, body: dict[str, Any]) -> None:
        rule_id = body.get("id") or f"rule-{secrets.token_hex(3)}"
        existing = next((r for r in STATE["rules"] if r["id"] == rule_id), None)
        payload = {
            "id": rule_id,
            "name": body.get("name", "Rule Baru"),
            "enabled": bool(body.get("enabled", True)),
            "logic": body.get("logic", "AND"),
            "conditions": body.get("conditions") or [{"sensor": "Soil Moisture", "operator": "<", "value": "35%"}],
            "actions": body.get("actions") or [{"device": "RELAY 1", "action": "ON", "duration": "10 menit"}],
        }
        if existing:
            existing.update(payload)
        else:
            STATE["rules"].append(payload)
        COMMAND_LOG.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "actor": "Operator Kebun", "action": "SAVE_RULE", "target": payload["name"], "status": "SAVED"})
        self.json_response({"ok": True, "rules": STATE["rules"]})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.environ.get("SMART_FARM_PORT", "8797")))
    args = parser.parse_args()
    seed_events()
    server = ThreadingHTTPServer((args.host, args.port), SmartFarmHandler)
    print(f"Smart Farming dashboard running at http://{args.host}:{args.port}")
    print("Password configured with SMART_FARM_PASSWORD environment variable")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping Smart Farming dashboard")


if __name__ == "__main__":
    main()
