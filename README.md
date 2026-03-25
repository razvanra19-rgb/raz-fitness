# raz-fitness

Personal health dashboard data ingestion pipeline. Pulls daily data from four sources into a local SQLite database:

- **Oura Ring** -- sleep, activity, and readiness scores via the Oura API v2
- **Garmin Connect** -- running activities via the garminconnect library
- **RepCount** -- strength workouts via CSV export (Premium feature)
- **Function Health** -- blood work biomarkers via MCP server or JSON import

## Prerequisites

- Python 3.11+
- API credentials for each data source (see Configuration below)

## Installation

```bash
git clone https://github.com/razvanra19-rgb/raz-fitness.git
cd raz-fitness
pip install -e ".[dev]"
```

## Configuration

Copy the example env file and fill in your credentials:

```bash
cp .env.example .env
```

### Oura Ring

1. Go to https://cloud.ouraring.com/personal-access-tokens
2. Create a Personal Access Token
3. Set `OURA_ACCESS_TOKEN` in `.env`
4. For OAuth2 refresh flow, also set `OURA_CLIENT_ID`, `OURA_CLIENT_SECRET`, and `OURA_REFRESH_TOKEN`

### Garmin Connect

Set `GARMIN_EMAIL` and `GARMIN_PASSWORD` in `.env` with your Garmin account credentials.

### RepCount

1. Open RepCount on your phone (requires Premium)
2. Export workout data as CSV
3. Place the CSV file in `data/repcount/`
4. The sync will automatically pick up unprocessed CSV files

### Function Health

The pipeline first tries the community MCP server (`function-health-mcp`), then falls back to reading `data/function_health_latest.json`. Set `FUNCTION_HEALTH_EMAIL` and `FUNCTION_HEALTH_PASSWORD` for MCP access.

## Usage

### Daily sync (defaults to yesterday's data)

```bash
python -m raz_fitness
```

### Backfill a date range

```bash
python -m raz_fitness --start-date 2025-01-01 --end-date 2025-03-01
```

Date range backfill applies to Oura and Garmin. RepCount processes any unprocessed CSVs regardless of dates, and Function Health fetches all available biomarkers.

### CLI help

```bash
python -m raz_fitness --help
```

## Data Storage

All data is stored in a local SQLite database at `data/raz_fitness.db` (configurable via `DATABASE_PATH` env var).

### Tables

| Table | Source | Key |
|-------|--------|-----|
| `oura_sleep` | Oura Ring | date (unique) |
| `oura_activity` | Oura Ring | date (unique) |
| `oura_readiness` | Oura Ring | date (unique) |
| `garmin_activity` | Garmin Connect | activity_id (unique) |
| `repcount_workout` | RepCount | date + exercise + set_number (composite) |
| `function_health_biomarker` | Function Health | test_date + biomarker_name (composite) |
| `sync_log` | System | auto-increment |

All records are upserted (insert or update) to ensure idempotency on re-runs.

## Architecture

```
python -m raz_fitness
    |
    v
sync.py (orchestrator)
    |-- oura.py       --> Oura API v2 (httpx) --> oura_sleep/activity/readiness tables
    |-- garmin.py     --> Garmin Connect API   --> garmin_activity table
    |-- repcount.py   --> CSV files in data/   --> repcount_workout table
    |-- function_health.py --> MCP server / JSON --> function_health_biomarker table
    |
    v
db.py (SQLAlchemy + SQLite)
```

Each source runs independently. If one fails, the others continue and results are logged to `sync_log`.

## Dashboard

The project includes a Streamlit dashboard for visualizing your health data.

### Run locally

```bash
streamlit run src/raz_fitness/dashboard/app.py
```

This opens the dashboard at `http://localhost:8501` with four pages:

- **Oura Ring** — sleep duration/stages, efficiency, HR/HRV, activity scores, readiness trends
- **Garmin Runs** — distance, pace, heart rate, elevation, VO2 max over time
- **RepCount** — workout log with volume and max weight progression per exercise
- **Function Health** — biomarker values with reference range bands, filterable by category

The dashboard reads directly from the SQLite database, so run a sync first to populate data.

## GitHub Actions

A daily cron workflow runs at 8 AM UTC (`.github/workflows/daily_sync.yml`). Configure the required secrets in your repository settings. The SQLite database is uploaded as a build artifact with 90-day retention.

Manual runs are available via `workflow_dispatch`.

## Development

### Run tests

```bash
pytest --cov=raz_fitness --cov-report=term-missing
```

### Lint

```bash
ruff check src/ tests/
```
