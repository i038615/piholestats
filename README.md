# PiHoleStats

PiHoleStats is a lightweight FastAPI dashboard that reads Pi-hole's long-term
SQLite query database and provides advanced per-client and per-domain statistics.

MVP features:

- Client selector (`/clients`)
- Client detail page (`/clients/{client_id}`)
- Top blocked domains table per client
- Top allowed domains table per client
- Domain selector (`/domains`)
- Domain detail page (`/domains/{domain_name}`)
- Per-client percentages for a selected domain:
  - allowed calls (%)
  - blocked calls (%)
- Time range selector: `1h`, `24h`, `7d`, `30d`, `all`
- Limit selector: `10`, `25`, `50`
- Pi-hole-inspired layout (sidebar, top nav, cards, tables)

## Data source

Default database path:

- `/etc/pihole/pihole-FTL.db`

The app uses a read-only source connection and creates a short-lived snapshot
copy in `/tmp/piholestats/pihole-FTL-copy.db` before serving queries.

Status grouping:

- Allowed: `2, 3, 12, 13, 14, 17`
- Blocked: `1, 4, 5, 6, 7, 8, 9, 10, 11, 15, 16, 18`

If client IDs are hidden by Pi-hole privacy settings, the UI shows a warning.

## Local development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e .[dev]
uvicorn app.main:app --reload --host 127.0.0.1 --port 8088
```

Open:

- http://127.0.0.1:8088/clients
- http://127.0.0.1:8088/domains

Run tests:

```bash
pytest -q
```

## Deployment on Raspberry Pi

Target host used for MVP:

- `i038615@192.168.1.49`

Deploy to `/opt/piholestats`:

```bash
ssh i038615@192.168.1.49
sudo mkdir -p /opt/piholestats
sudo chown -R i038615:i038615 /opt/piholestats
cd /opt/piholestats
git clone https://github.com/i038615/piholestats.git .
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e .
```

Install service:

```bash
sudo cp /opt/piholestats/systemd/piholestats.service /etc/systemd/system/piholestats.service
sudo systemctl daemon-reload
sudo systemctl enable --now piholestats.service
sudo systemctl status piholestats.service --no-pager
curl -i http://127.0.0.1:8088/clients
```

Permission note:

- The DB file is typically owned by `pihole:pihole` with mode `640`.
- If you do not run the service as root, grant read access first, e.g.:

```bash
sudo usermod -aG pihole <service-user>
sudo systemctl restart piholestats.service
```

## Configuration

Environment variables:

- `PIHOLE_DB_PATH` (default `/etc/pihole/pihole-FTL.db`)
- `PIHOLESTATS_SNAPSHOT_PATH` (default `/tmp/piholestats/pihole-FTL-copy.db`)
- `PIHOLESTATS_REFRESH_SECONDS` (default `15`)
- `PIHOLESTATS_HOST` (default `127.0.0.1`)
- `PIHOLESTATS_PORT` (default `8088`)

## Repository layout

```text
app/                  FastAPI app and DB query logic
templates/            Jinja2 templates
static/               CSS + JS assets
systemd/              Service unit
tests/                Unit tests
LICENSES/             Third-party notices
```

## License

This project is licensed under the MIT License.
