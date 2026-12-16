"""Loads the model once and remembers how that went."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from app.adapters.recognizer_adapter import RecognizerAdapter, load_e8_adapter
from app.core.exceptions import ModelUnavailable, ModelVerificationFailed
from app.core.logging import log
from app.schemas.model import ModelInfo, Verification
from app.schemas.system import ModelStatus


class ModelService:
    def __init__(self, factory: Callable[[], RecognizerAdapter] = load_e8_adapter):
        self._factory = factory
        self._lock = threading.Lock()
        self._adapter: RecognizerAdapter | None = None
        self._attempted = False
        self.status = ModelStatus.NOT_LOADED
        self.verification = Verification.NOT_VERIFIED

    @property
    def ready(self) -> bool:
        return self._adapter is not None

    def load(self) -> None:
        """Called once at startup. A failure leaves the server running but not ready."""
        with self._lock:
            if self._attempted:
                return
            self._attempted = True
            log("model_loading")
            try:
                self._adapter = self._factory()
            except ModelVerificationFailed:
                self.status = ModelStatus.VERIFICATION_FAILED
                self.verification = Verification.FAILED
                log("model_verification_failed", logging.ERROR, exc_info=True)
            except Exception:
                self.status = ModelStatus.UNAVAILABLE
                log("model_unavailable", logging.ERROR, exc_info=True)
            else:
                self.status, self.verification = ModelStatus.LOADED, Verification.VERIFIED
                details = self._adapter.details
                log("model_verified", name=details.name, version=details.version,
                    trees=details.trees, features=details.input_features)

    def adapter(self) -> RecognizerAdapter:
        if self._adapter is None:
            if self.verification == Verification.FAILED:
                raise ModelVerificationFailed()
            raise ModelUnavailable()
        return self._adapter

    def info(self) -> ModelInfo:
        base = {"status": self.status, "verification": self.verification}
        if self._adapter is None:
            return ModelInfo(**base)
        details = self._adapter.details
        return ModelInfo(**base, **details.model_dump(), class_count=len(details.classes))
