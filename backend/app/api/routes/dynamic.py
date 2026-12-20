"""Shadow-mode dynamic recognition: read-only status. No route here can send a command."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from fastapi.responses import FileResponse, Response

from app.dependencies import Services, get_services
from gesturecontrol.vision.config import REPOSITORY

LIBRARY = REPOSITORY / "assets" / "media" / "gestures"  # the one shared demonstration library (scripts/build_media_library.py)
EXAMPLES = REPOSITORY / "artifacts" / "results" / "live_shadow" / "class_examples"  # older WebM clips: used only where the library has none

router = APIRouter(prefix="/dynamic", tags=["dynamic"])


@router.get("/status")
async def status(services: Services = Depends(get_services)) -> dict:
    if services.shadow is None:
        return {"shadow": True, "command_enabled": False, "model": "unavailable"}
    return services.shadow.status()


@router.get("/catalogue")
async def catalogue() -> dict:
    """The validated, read-only catalogue of the 27 dynamic gestures (names are provisional). It cannot execute anything."""
    from app.services.gesture_catalogue import load_catalogue
    try:
        return load_catalogue().model_dump()
    except RuntimeError as error:
        raise HTTPException(500, "The gesture catalogue is invalid.") from error


class LiveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


@router.post("/live")
async def set_live(options: LiveRequest, services: Services = Depends(get_services)) -> dict:
    """Switch live listening (experimental, shadow only) on or off. It can never create a robot command."""
    if services.shadow is None:
        raise HTTPException(409, "Dynamic recognition is not available.")
    return services.shadow.set_live(options.enabled)


class InteractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    classes: list[int] = Field(default_factory=list, max_length=27)


@router.get("/interaction")
async def interaction(services: Services = Depends(get_services)) -> dict:
    """Is dynamic command testing on? It is off by default and never survives a camera session."""
    return services.shadow.gate.status() if services.shadow and services.shadow.gate else {"enabled": False, "classes": []}


@router.post("/interaction")
async def set_interaction(options: InteractionRequest, services: Services = Depends(get_services)) -> dict:
    """Opt in (per session) to let the named classes drive the robot from a timed test capture. STOP is unaffected."""
    from app.schemas.session import SessionState
    gate = services.shadow.gate if services.shadow else None
    if gate is None:
        raise HTTPException(409, "Dynamic recognition is not available.")
    if options.enabled and services.session.status().state != SessionState.RUNNING:
        raise HTTPException(409, "Start the camera first.")
    result = gate.configure(options.enabled, options.classes)
    if options.enabled and result["refused"]:
        raise HTTPException(422, f"These gestures cannot be enabled: {result['refused']}")
    return result


def _find(number: int, suffix: str) -> Path | None:
    """The file for a class: the shared library first, the older example folder as a fallback. The number is validated first."""
    if not 1 <= number <= 27:
        return None
    for folder in (LIBRARY, EXAMPLES):
        path = folder / f"class_{number:02d}.{suffix}"
        if path.is_file():
            return path
    return None


def _video(number: int) -> Path | None:
    return _find(number, "mp4") or _find(number, "webm")


@router.get("/examples")
async def examples() -> dict:
    """Which training-video filmstrips exist on this computer (made by scripts/make_class_examples.py)."""
    return {"available": [n for n in range(1, 28) if _find(n, "jpg") is not None],
            "videos": [n for n in range(1, 28) if _video(n) is not None],
            "source": "DHG dataset, Fronteddu, Porcu, Floris, Atzori, University of Cagliari, CC BY 4.0; "
                      "training or validation recordings only"}


@router.get("/examples/{number}")
async def example(number: int) -> FileResponse:
    path = _find(number, "jpg")
    if path is None:  # the number is checked, never joined into a path unchecked
        raise HTTPException(404, "No demonstration for this class on this computer.")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


_POSTERS: dict[int, bytes] = {}


@router.get("/posters/{number}")
def poster(number: int) -> Response:
    """One clean still from the middle of a demonstration clip: the gesture library's thumbnail (no overlays)."""
    still = LIBRARY / f"class_{number:02d}_poster.jpg" if 1 <= number <= 27 else None
    if still is not None and still.is_file():  # made once, when the library was built
        return FileResponse(still, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})
    path = _video(number)
    if path is None:
        raise HTTPException(404, "No demonstration video for this class on this computer.")
    if number not in _POSTERS:
        import cv2  # local: only this route needs it

        capture = cv2.VideoCapture(str(path))
        try:
            frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            capture.set(cv2.CAP_PROP_POS_FRAMES, max(int(frames * 0.45), 0))
            ok, frame = capture.read()
        finally:
            capture.release()
        encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85]) if ok else (False, None)
        if not encoded[0]:
            raise HTTPException(404, "This demonstration video could not be read.")
        _POSTERS[number] = encoded[1].tobytes()
    return Response(_POSTERS[number], media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@router.get("/videos/{number}")
async def video(number: int) -> FileResponse:
    path = _video(number)
    if path is None:
        raise HTTPException(404, "No demonstration video for this class on this computer.")
    return FileResponse(path, media_type="video/mp4" if path.suffix == ".mp4" else "video/webm", headers={"Cache-Control": "private, max-age=3600"})


class CaptureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seconds: float = Field(2.5, ge=1.0, le=6.0)


@router.post("/capture", status_code=202)
async def capture(options: CaptureRequest, services: Services = Depends(get_services)) -> dict:
    """Record the next few seconds and classify them once, without the wrist-movement gate.
    Shadow mode: the result is only reported on `recognition.dynamic`; it can never become a robot command."""
    from app.schemas.session import SessionState  # local: keeps the route module light
    if services.shadow is None or services.session.status().state != SessionState.RUNNING:
        raise HTTPException(409, "Start the camera first.")
    try:
        return services.shadow.begin_capture(options.seconds)
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from error


registry_router = APIRouter(prefix="/gestures", tags=["gestures"])


@registry_router.get("/registry")
async def registry() -> dict:
    """Every static and dynamic gesture with the canonical robot action it refers to. Read-only."""
    from app.services.gesture_registry import build_registry
    try:
        return build_registry()
    except RuntimeError as error:
        raise HTTPException(500, "The gesture registry is invalid.") from error
