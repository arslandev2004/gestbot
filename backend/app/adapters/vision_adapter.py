"""The existing camera, sandboxed detector and skeleton drawing.

Tests replace these. Nothing here imports MediaPipe: it runs only in the
no-network sandbox that IsolatedVideoLandmarker starts, and there is no other
way to run it.
"""

from __future__ import annotations


def open_landmarker():
    from gesturecontrol.vision.isolated_client import IsolatedVideoLandmarker

    return IsolatedVideoLandmarker()  # raises if the network cannot be blocked


def open_camera():
    """A context manager; entering it opens the configured camera."""
    from gesturecontrol.vision.camera import Camera, load_camera_settings

    return Camera(load_camera_settings())


def mirrored() -> bool:
    from gesturecontrol.vision.camera import load_camera_settings

    return load_camera_settings().mirror_preview


def render_preview(frame, hands: list, mirror: bool, skeleton: bool) -> bytes:
    """A JPEG of the frame with its own skeletons. Kept in memory only."""
    import cv2

    from gesturecontrol.vision.drawing import draw_hands
    from gesturecontrol.vision.preview import make_display_frame

    display = make_display_frame(frame, mirror)
    if skeleton:
        draw_hands(display, hands, mirror)
    done, encoded = cv2.imencode(".jpg", display, [cv2.IMWRITE_JPEG_QUALITY, 75])
    if not done:
        raise ValueError("The preview frame could not be encoded")
    return encoded.tobytes()
