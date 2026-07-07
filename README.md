# AargauGPT KPI

> **⚠️ Öffentliche Version / Public Version**
>
> Dies ist die öffentliche Version dieses Repositories. Sämtliche Verweise auf Secrets, interne Hostnamen, Proxy-Adressen, Zertifikatspfade und sonstige Infrastruktur des Kantons Aargau wurden durch `#[.....]` ersetzt.
>
> This is the public version of this repository. All references to secrets, internal hostnames, proxy addresses, certificate paths, and other infrastructure of the Canton of Aargau have been replaced with `#[.....]`.

---

ETL script that extracts daily usage statistics from an [Open WebUI](https://github.com/open-webui/open-webui) PostgreSQL database and stores them in a separate analytics database. Designed to run as a Kubernetes CronJob.

## Tracked Metrics

- Total file, chat, user, and API key counts
- Daily active users and their activity (chats, messages)
- Active API key usage
- Batch execution tracking (start, end, duration, exit code)

## Project Structure

```
├── main.py              # Entry point – creates tables, then runs ETL
├── create_db.py         # Creates analytics DB schema (tables & indexes)
├── etl.py               # Core ETL logic (extract from source, load into target)
├── pyproject.toml       # Project metadata & dependencies (uv/pip)
├── Dockerfile           # Container image build
├── k8s/
│   ├── cronjob.yaml     # Kubernetes CronJob manifest
│   └── secret.yaml      # Kubernetes Secret manifest (populated by CI/CD)
├── env/
│   └── update_gitlab_variables.py  # Helper to push .env/kubeconfig to GitLab CI/CD
└── tests/               # Unit tests (pytest, mocked DB connections)
```

## Usage

```bash
python main.py [YYYY-MM-DD]
```

If no date is provided, it defaults to yesterday.

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SOURCE_DB_HOST` | Source database host (Open WebUI) | `localhost` |
| `SOURCE_DB_PORT` | Source database port | `5432` |
| `SOURCE_DB_NAME` | Source database name | `source_db_name_env` |
| `SOURCE_DB_USER` | Source database user | (required) |
| `SOURCE_DB_PASSWORD` | Source database password | (required) |
| `TARGET_DB_HOST` | Target database host (analytics) | `localhost` |
| `TARGET_DB_PORT` | Target database port | `5432` |
| `TARGET_DB_NAME` | Target database name | `target_db_name_dev` |
| `TARGET_DB_USER` | Target database user | (required) |
| `TARGET_DB_PASSWORD` | Target database password | (required) |
| `DATA_RETENTION_DAYS` | Days to keep detailed user/API key data (0 = disabled) | `365` |

### Data Retention

The `DATA_RETENTION_DAYS` setting controls automatic cleanup of detailed user activity data from `kpi_active_users` and `kpi_active_api_keys` tables. After each ETL run, records older than the specified number of days are automatically deleted.

- Set to `365` (default): Keep 1 year of detailed data
- Set to `0`: Disable automatic cleanup

**Note:** Aggregated daily statistics in `kpi_daily_figures` are preserved regardless of this setting.

## Database Schema

The ETL creates the following tables in the target database:

| Table | Purpose |
|-------|---------|
| `kpi_batch_execution` | Tracks each ETL run (start, end, duration, exit code) |
| `kpi_daily_figures` | Aggregated daily statistics |
| `kpi_active_users` | Per-user daily activity (subject to retention) |
| `kpi_active_api_keys` | Per-API-key daily activity (subject to retention) |

## Development

### Prerequisites

- Python ≥ 3.14
- [uv](https://github.com/astral-sh/uv) (recommended) or pip

### Install dependencies

```bash
uv sync
```

### Run tests

```bash
uv run pytest
```

## Deployment

The application is containerized and deployed as a Kubernetes CronJob.

- **Stage**: Automatically built and deployed via CI/CD
- **Production**: Automatically built, but deployment must be triggered manually

### Container

```bash
docker build -t aargaugpt-kpi .
```

## License

Kanton Aargau – Departement Finanzen und Ressourcen
