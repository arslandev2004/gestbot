"""Runtime diagnostics: frame timing, hand detection and recognition status.

Standalone: it imports nothing from E8, movement detection, the command engine or the backend.
"""

from .monitor import Diagnostics, DiagnosticsSnapshot, RecognitionMode, percentile

__all__ = ["Diagnostics", "DiagnosticsSnapshot", "RecognitionMode", "percentile"]
