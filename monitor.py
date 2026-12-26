"""Collect weather observations for a site operations dashboard."""
import argparse
import csv
import json
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlencode
from urllib.request import urlopen


def normalize(row, source):
    stamp = datetime.fromisoformat(str(row["timestamp"]).replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    temperature = float(row["temperature_c"])
    if not -100 <= temperature <= 100:
        raise ValueError("Temperature outside supported range")
    site = str(row["site"]).strip().lower()
    if not site:
        raise ValueError("Site is required")
    return site, stamp.astimezone(timezone.utc).isoformat(), temperature, source


def connect(path):
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS observations (
        site TEXT, timestamp TEXT, temperature_c REAL, source TEXT,
        PRIMARY KEY(site, timestamp, source))""")
    return db


def ingest(db, rows, source):
    values = [normalize(row, source) for row in rows]
    with db:
        db.executemany("INSERT OR IGNORE INTO observations VALUES (?,?,?,?)", values)


def weather(site, latitude, longitude):
    query = urlencode({"latitude": latitude, "longitude": longitude,
                       "current": "temperature_2m", "timezone": "UTC"})
    with urlopen("https://api.open-meteo.com/v1/forecast?" + query, timeout=15) as response:
        current = json.load(response)["current"]
    return [{"site": site, "timestamp": current["time"],
             "temperature_c": current["temperature_2m"]}]


def alerts(db, threshold):
    return db.execute("""SELECT site, timestamp, temperature_c, source
        FROM observations WHERE temperature_c >= ? ORDER BY timestamp DESC""",
                      (threshold,)).fetchall()


def serve(path, port):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/webhook":
                self.send_error(404)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 65536:
                    raise ValueError("Invalid body size")
                row = json.loads(self.rfile.read(size))
                with connect(path) as db:
                    ingest(db, [row], "webhook")
                self.send_response(202)
                self.end_headers()
            except (ValueError, KeyError, TypeError):
                self.send_error(400, "Invalid observation")

    print(f"Listening on http://127.0.0.1:{port}/webhook", flush=True)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="monitor.sqlite")
    sub = parser.add_subparsers(dest="command", required=True)
    collect = sub.add_parser("collect")
    collect.add_argument("--csv", default="examples/observations.csv")
    collect.add_argument("--live", action="store_true")
    collect.add_argument("--site", default="london")
    collect.add_argument("--latitude", type=float, default=51.5)
    collect.add_argument("--longitude", type=float, default=-0.12)
    collect.add_argument("--threshold", type=float, default=30)
    server = sub.add_parser("serve")
    server.add_argument("--port", type=int, default=8080)
    report = sub.add_parser("alerts")
    report.add_argument("--threshold", type=float, default=30)
    args = parser.parse_args()
    if args.command == "serve":
        serve(args.db, args.port)
        return
    with connect(args.db) as db:
        if args.command == "collect":
            with open(args.csv, newline="") as handle:
                ingest(db, csv.DictReader(handle), "csv")
            if args.live:
                ingest(db, weather(args.site, args.latitude, args.longitude), "open-meteo")
        for row in alerts(db, args.threshold):
            print(f"ALERT {row[0]} {row[1]} {row[2]} C ({row[3]})")


if __name__ == "__main__":
    main()
