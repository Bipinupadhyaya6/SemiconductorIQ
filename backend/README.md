# SemiconductorIQ — Backend

FastAPI backend for the SemiconductorIQ platform. Currently implements the health check endpoint. Prediction and investigation endpoints will be added once the trained model artifact is available from the ML module.

**Owner:** Dinesh

## Status

| Endpoint | Status |
|---|---|
| `GET /health` | ✅ Implemented |
| `GET /api/v1/quality/summary` | 🔜 Pending dataset |
| `POST /api/v1/predict` | 🔜 Pending trained model |
| `POST /api/v1/investigations` | 🔜 Later phase |

## Setup

Python 3.11 or later required.

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

## Run

```bash
uvicorn main:app --reload
```

Server starts at `http://localhost:8000`. Interactive API docs at `http://localhost:8000/docs`.

## Verify

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

See [API contract](../docs/api-contract.md) for full endpoint specifications.
