import json
import logging
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("DB_PATH", "rental.sqlite"))
QUERIES = {
    "owners": "SELECT id, name FROM owners",
    "properties": """SELECT p.id, p.title, p.price, p.area, o.name AS owner
                     FROM properties p JOIN owners o ON o.id = p.owner_id""",
    "requests": """SELECT r.id, r.applicant, p.title AS property
                   FROM requests r JOIN properties p ON p.id = r.property_id""",
}
FIELDS = {
    "owners": {"name": str},
    "properties": {"title": str, "owner_id": int, "price": int, "area": int},
    "requests": {"applicant": str, "property_id": int},
}


def connect(path=None):
    db = sqlite3.connect(path or DATABASE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize():
    with closing(connect()) as db:
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))


def positive(value):
    if type(value) is not int or not 0 < value <= 2_147_483_647:
        raise ValueError("Оң бүтін сан енгізіңіз (1–2147483647).")
    return value


def create(db, table, body):
    fields = FIELDS[table]
    if not isinstance(body, dict) or body.keys() != fields.keys():
        raise ValueError("Өрістерді толық толтырыңыз.")
    values = []
    for field, kind in fields.items():
        value = body[field]
        if kind is str:
            if not isinstance(value, str) or not 1 <= len(value.strip()) <= 120:
                raise ValueError("Мәтін ұзындығы 1–120 таңба болуы керек.")
            value = value.strip()
        else:
            value = positive(value)
        values.append(value)
    columns = ", ".join(fields)
    placeholders = ", ".join("?" for _ in fields)
    with db:
        row = db.execute(f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", values)
    return {"id": row.lastrowid}


def find(db, table, query):
    sql = QUERIES[table]
    values = []
    if query:
        allowed = {"min_price", "max_price", "min_area", "max_area"}
        if table != "properties" or query.keys() - allowed:
            raise ValueError("Сүзгі параметрі жарамсыз.")
        conditions = []
        for field in ("price", "area"):
            bounds = {}
            for prefix, operator in (("min", ">="), ("max", "<=")):
                items = query.get(f"{prefix}_{field}")
                if items is not None:
                    if len(items) != 1:
                        raise ValueError("Сүзгі мәні бір рет көрсетілуі керек.")
                    value = positive(int(items[0]))
                    bounds[prefix] = value
                    conditions.append(f"p.{field} {operator} ?")
                    values.append(value)
            if bounds.get("min", 0) > bounds.get("max", 2_147_483_647):
                raise ValueError("Төменгі шек жоғарғы шектен аспауы керек.")
        sql += " WHERE " + " AND ".join(conditions)
    return [dict(row) for row in db.execute(sql + " ORDER BY 1", values)]


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, mime="application/json"):
        blob = json.dumps(body, ensure_ascii=False).encode() if mime == "application/json" else body
        self.send_response(status)
        self.send_header("Content-Type", f"{mime}; charset=utf-8")
        self.send_header("Content-Length", str(len(blob)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(blob)

    def log_message(self, fmt, *args):
        logging.info(fmt, *args)

    def dispatch(self):
        url = urlsplit(self.path)
        if self.command == "GET" and url.path == "/":
            return self.respond(200, (ROOT / "index.html").read_bytes(), "text/html")
        if self.command == "GET" and url.path == "/health":
            try:
                with closing(connect()) as db:
                    for table in FIELDS:
                        db.execute(f"SELECT id FROM {table} LIMIT 1").fetchone()
            except sqlite3.Error:
                logging.exception("database health check failed")
                return self.respond(503, {"status": "unavailable"})
            return self.respond(200, {"status": "ok"})
        table = url.path.removeprefix("/api/")
        if not url.path.startswith("/api/") or table not in FIELDS:
            return self.respond(404, {"error": "Мекенжай табылмады."})
        try:
            with closing(connect()) as db:
                if self.command == "GET":
                    return self.respond(200, find(db, table, parse_qs(
                        url.query, keep_blank_values=True, max_num_fields=8
                    )))
                if self.headers.get_content_type() != "application/json":
                    return self.respond(415, {"error": "application/json қажет."})
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 8192:
                    return self.respond(400, {"error": "Сұрау көлемі жарамсыз."})
                return self.respond(201, create(db, table, json.loads(self.rfile.read(size))))
        except (ValueError, UnicodeError):
            return self.respond(400, {"error": "Деректерді және сүзгі шектерін тексеріңіз."})
        except sqlite3.IntegrityError:
            return self.respond(409, {"error": "Байланысты жазба табылмады немесе мән жарамсыз."})
        except sqlite3.Error:
            logging.exception("database request failed")
            return self.respond(503, {"error": "Деректер қоры уақытша қолжетімсіз."})

    do_GET = dispatch
    do_POST = dispatch


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    initialize()
    with ThreadingHTTPServer((os.getenv("BIND_HOST", "127.0.0.1"), int(os.getenv("PORT", "8000"))), Handler) as server:
        logging.info("Listening on %s:%s", *server.server_address)
        server.serve_forever()
