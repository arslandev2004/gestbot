"""The Testing Lab: guided sessions, dataset tests, results and export."""

from __future__ import annotations

import asyncio
import json
from typing import Literal

from fastapi import APIRouter, Depends, Response

from app.core.exceptions import CameraUnavailable, SessionActive
from app.dependencies import Services, get_services
from app.schemas.common import ErrorResponse
from app.schemas.lab import Confirmation, DatasetRun, GuidedSetup, Purpose
from app.schemas.session import SessionState
from app.services import dataset_service, lab_metrics

router = APIRouter(prefix="/lab", tags=["testing lab"],
                   responses={409: {"model": ErrorResponse}})


@router.get("/guided")
def guided_state(services: Services = Depends(get_services)) -> dict:
    return services.lab.state()


@router.post("/guided")
def create(setup: GuidedSetup, services: Services = Depends(get_services)) -> dict:
    services.lab.create(setup)
    return services.lab.state()


@router.post("/guided/confirm")
def confirm(body: Confirmation, services: Services = Depends(get_services)) -> dict:
    services.lab.confirm(body.performed, body.reason, body.note)
    return services.lab.state()


@router.post("/guided/{action}")
def act(action: Literal["trial", "pause", "resume", "skip", "end"],
        services: Services = Depends(get_services)) -> dict:
    lab = services.lab
    if action == "trial" and services.session.status().state != SessionState.RUNNING:
        raise CameraUnavailable("Start the camera before the trial.")
    {"trial": lab.start_trial, "pause": lab.pause, "resume": lab.resume,
     "skip": lab.skip, "end": lab.end}[action]()
    if action == "end":
        services.commands.reset()
    return lab.state()


@router.get("/results")
def results(purpose: Purpose = "development",
            services: Services = Depends(get_services)) -> dict:
    return lab_metrics.summarize(services.lab.sessions(purpose))


@router.get("/export")
def export(data: Literal["guided", "dataset"] = "guided", format: Literal["csv", "json"] = "csv",
           purpose: Purpose = "development",
           services: Services = Depends(get_services)) -> Response:
    if data == "guided":
        sessions = services.lab.sessions(purpose)
        rows, columns = lab_metrics.trial_rows(sessions), lab_metrics.COLUMNS
        document = {"data_type": "live_guided", "purpose": purpose,
                    "summary": lab_metrics.summarize(sessions), "sessions": sessions}
        name = f"gestro_{purpose}_trials"
    else:
        state = services.dataset.state()
        rows, columns = state["rows"], dataset_service.COLUMNS
        document = {"data_type": f"dataset_{state['partition']}", "summary": state["summary"],
                    "rows": [{k: v for k, v in r.items() if k != "points"} for r in rows]}
        name = f"gestro_dataset_{state['partition']}"
    text = lab_metrics.to_csv(rows, columns) if format == "csv" else json.dumps(document, indent=1)
    return Response(text, media_type="text/csv" if format == "csv" else "application/json",
                    headers={"Content-Disposition": f'attachment; filename="{name}.{format}"'})


@router.get("/dataset")
def dataset_state(services: Services = Depends(get_services)) -> dict:
    return services.dataset.state()


@router.post("/dataset/run", status_code=202)
def dataset_run(request: DatasetRun, services: Services = Depends(get_services)) -> dict:
    # One sandbox at a time: starting one refreshes the files the other uses.
    if services.session.active:
        raise SessionActive("Stop the camera before running a dataset test.")
    return services.dataset.start(request)


@router.post("/dataset/stop")
async def dataset_stop(services: Services = Depends(get_services)) -> dict:
    return await asyncio.to_thread(services.dataset.stop)


@router.get("/verification")
def verification() -> list[dict]:
    return lab_metrics.verify_mappings()
