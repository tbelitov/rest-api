# US State Population API

A REST API that aggregates US county-level population data from ArcGIS services into state-level totals, with automated background sync and structured error logging.

Built with FastAPI and SQLAlchemy, the API fetches paginated data from Esri's ArcGIS FeatureServer, processes and stores it locally, and keeps it updated automatically every 60 minutes via a background scheduler.

## What it does

- Fetches county population data from the **Esri ArcGIS FeatureServer** with paginated requests
- Aggregates county figures into **state-level population totals**
- Stores and updates results in a local **SQLite database** via SQLAlchemy ORM
- Syncs automatically every **60 minutes** via a background scheduler
- Logs all errors (fetch, processing, HTTP) to a typed enum log table
- Exposes data through a clean **FastAPI REST interface**

## Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/states` | Returns all states with population and last updated timestamp |
| GET | `/states/{state_name}` | Returns a specific state by name (case-insensitive) |

## Tech Stack

- **FastAPI** — REST API framework
- **SQLAlchemy** — ORM and database management
- **APScheduler** — Background job scheduling
- **SQLite** — Local data store
- **Requests** — External API consumption

## Setup

**Install dependencies:**
```bash
pip install -r requirements.txt
```

**Run the server:**
```bash
uvicorn main:app --reload
```

The API will be available at `http://localhost:8000`.

On startup, the API immediately fetches and stores current data, then continues syncing every 60 minutes in the background.

## Data Source

Population data is sourced from the [Esri USA Census Counties FeatureServer](https://services.arcgis.com/P3ePLMYs2RVChkJx/ArcGIS/rest/services/USA_Census_Counties/FeatureServer).
