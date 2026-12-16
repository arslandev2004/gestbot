# Gestro backend

A FastAPI server on `127.0.0.1` that loads the recognition model, holds the virtual robot's state and sends events to the interface.

**Not in this version:** the camera, hand detection, preview frames, the full command mapping and the React app.

## Start it (PowerShell, from the repository root)

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c requirements.lock.txt
.\.venv\Scripts\python.exe backend\run.py
```

There is no access token. In a second PowerShell window:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/system/status
Invoke-RestMethod http://127.0.0.1:8000/api/v1/robot/stop -Method Post
Invoke-RestMethod http://127.0.0.1:8000/api/v1/robot/resume -Method Post
```

Stop the server with Ctrl+C.

## Settings (environment variables)

| Variable | Default | Notes |
|---|---|---|
| `GESTRO_PORT` | 8000 | |
| `GESTRO_HOST` | 127.0.0.1 | no other value is accepted |
| `GESTRO_ALLOWED_ORIGINS` | none | extra local origins, comma separated, for example `http://localhost:5173` |
| `GESTRO_LOG_LEVEL` | INFO | DEBUG, INFO, WARNING, ERROR |
| `GESTRO_WS_QUEUE_SIZE` | 32 | events waiting per client |
| `GESTRO_WS_MAX_CLIENTS` | 8 | |

There is no `.env` loading.

## The model

The server needs the private files `artifacts/models/experiments/random_forest_exp_e8_v1.joblib` and `.json`. Without them it still starts, but `/api/v1/ready` answers 503.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests
```

No camera, MediaPipe or private model is needed. One test also checks the real E8 model when it is present. `scripts\run_tests_isolated.py` does **not** run these: the sandbox exists for MediaPipe and has no web packages.

## More

[Architecture](../docs/backend_architecture.md), [API contract](../docs/backend_api_contract.md), [security](../docs/backend_security.md).
