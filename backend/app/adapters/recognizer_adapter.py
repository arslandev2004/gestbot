"""The existing E8 Recognizer behind a small interface that tests can replace.

All verification (checksum, feature fingerprint and count, class order, trees,
threshold) is done by the existing code against configs/live_recognition.json.
Nothing here imports MediaPipe.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.core.exceptions import ModelUnavailable, ModelVerificationFailed
from app.schemas.model import ModelDetails


class RecognizerAdapter(Protocol):
    details: ModelDetails

    def recognize(self, hands: list, width: int, height: int) -> list:
        """One gesturecontrol Recognition per detected hand, in the same order."""
        ...


class E8Adapter:
    def __init__(self, recognizer, details: ModelDetails):
        self._recognizer, self.details = recognizer, details

    def recognize(self, hands: list, width: int, height: int) -> list:
        return self._recognizer.recognize(hands, width, height)


def load_e8_adapter(settings: dict | None = None, folder: Path | None = None) -> E8Adapter:
    # Imported here so that importing the application stays cheap.
    from gesturecontrol.features import normalization as nz
    from gesturecontrol.models import random_forest as rf
    from gesturecontrol.models.recognizer import Recognizer, load_settings
    from gesturecontrol.vision.config import REPOSITORY, load_config

    try:
        settings = settings or load_settings()
        stem = settings["model"]
        folder = Path(folder) if folder else REPOSITORY / settings["model_folder"]
        if not all((folder / f"{stem}{suffix}").is_file() for suffix in (".json", ".joblib")):
            raise ModelUnavailable()
        current = nz.feature_metadata(*load_config())
        recognizer = Recognizer(settings, current, folder)
        trees = len(recognizer.model.estimators_)
        features = int(recognizer.model.n_features_in_)
        if features != settings["input_features"] or trees != settings["trees"]:
            raise ModelVerificationFailed()
        name, _, version = stem.rpartition("_")
        details = ModelDetails(name=name, version=version, trees=trees, input_features=features,
                               classes=tuple(recognizer.classes), threshold=recognizer.threshold)
    except (rf.ModelError, nz.SchemaMismatchError, ValueError, KeyError) as error:
        raise ModelVerificationFailed() from error  # the reason goes to the server log only
    return E8Adapter(recognizer, details)
