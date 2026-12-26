# Multi-source Monitor

A small operations monitor combines a CSV feed, an optional Open-Meteo API
fetch, and a local webhook receiver. It normalizes temperatures and timestamps,
stores observations in SQLite, deduplicates by site, timestamp and source, and
prints threshold alerts.

## Quick start

Python 3.10+ and the standard library are sufficient.

```bash
python3 monitor.py collect
python3 monitor.py collect --live
python3 monitor.py alerts --threshold 30
python3 -m unittest discover
```

The first command works offline using synthetic CSV observations. The second
also requests current weather from Open-Meteo. See the
[API documentation](https://open-meteo.com/en/docs) for usage terms.

## Receive a webhook

Start the local receiver in one terminal.

```bash
python3 monitor.py serve --port 8080
```

In another terminal, submit an observation and inspect alerts.

```bash
curl -X POST http://127.0.0.1:8080/webhook \
  -H 'Content-Type: application/json' \
  -d '{"site":"london","timestamp":"2026-07-01T13:00:00Z","temperature_c":32}'
python3 monitor.py alerts --threshold 30
```

Naive timestamps are interpreted as UTC. Duplicate observations from the same
source are ignored. Alerts query all stored observations and are printed on each
report, so they are not delivery notifications. The receiver is a local demo
and has no authentication. Do not expose it directly to the internet.
Use `--db PATH` before the command to select a different database.
