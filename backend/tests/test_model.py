"""Model integration. The stand-in forest is trained here from random numbers."""

import numpy as np
import pytest

from app.adapters.recognizer_adapter import load_e8_adapter
from app.core.exceptions import ModelUnavailable, ModelVerificationFailed
from app.schemas.system import ModelStatus
from app.services.model_service import ModelService
from backend.tests.conftest import AUTH, FakeRecognizer, make_client
from gesturecontrol.features import normalization as nz
from gesturecontrol.features.synthetic import as_landmarks, hand as synthetic_hand
from gesturecontrol.models import experiments as ex
from gesturecontrol.models import random_forest as rf
from gesturecontrol.models.recognizer import load_settings
from gesturecontrol.vision.config import REPOSITORY, load_config
from gesturecontrol.vision.hand_landmarker import DetectedHand

CLASSES = ["fist", "no_gesture", "palm"]


def test_selected_model_settings_are_unchanged():
    settings = load_settings()
    assert settings["model"] == "random_forest_exp_e8_v1"
    assert (settings["threshold"], settings["trees"], settings["input_features"],
            len(settings["classes"])) == (0.8, 100, 96, 19)


@pytest.fixture
def stand_in(tmp_path):
    """A small saved model with the E8 transformation, and settings that select it."""
    y = np.array(CLASSES * 20)
    X = (np.random.default_rng(0).normal(0, 0.5, (len(y), 63))
         + np.array([CLASSES.index(v) for v in y])[:, None]).astype(np.float32)
    transform = ex.full_transform({"geometry": True, "mirror_left": True})
    config = rf.load_training_config(REPOSITORY / "configs/random_forest.json")
    config.update(labels=CLASSES, name="stand_in", version="v1")
    config["params"] = {**config["params"], "n_estimators": 5}
    forest = rf.train(ex.apply(X, np.resize(["Left", "Right"], len(y)), transform), y,
                      config["params"], 1)
    record = {"inputs": {}, "partition_fingerprints": {"train": "t"}, "algorithm": "a",
              "config": {}}
    metadata = rf.save_model(forest, tmp_path, config, nz.feature_metadata(*load_config()),
                             record, {}, ex.transform_metadata(transform))
    settings = {**load_settings(), "model": "stand_in_v1", "classes": CLASSES, "trees": 5,
                "model_sha256": metadata["model_sha256"],
                "transform_fingerprint": metadata["transform_fingerprint"]}
    return tmp_path, settings


def test_adapter_verifies_loads_and_predicts(stand_in):
    folder, settings = stand_in
    adapter = load_e8_adapter(settings, folder)
    assert adapter.details.model_dump() == {
        "name": "stand_in", "version": "v1", "trees": 5, "input_features": 96,
        "classes": tuple(CLASSES), "threshold": 0.8}  # class order is preserved
    landmarks = as_landmarks(synthetic_hand(), 640, 480).astype(np.float32)
    (result,) = adapter.recognize([DetectedHand("Right", 0.9, landmarks, None)], 640, 480)
    assert result.label in CLASSES and 0 <= result.score <= 1


@pytest.mark.parametrize("change", [
    {"model_sha256": "0" * 64}, {"transform_fingerprint": "other"}, {"input_features": 63},
    {"trees": 99}, {"classes": CLASSES[::-1]}])
def test_a_mismatch_fails_verification(stand_in, change):
    folder, settings = stand_in
    with pytest.raises(ModelVerificationFailed):
        load_e8_adapter({**settings, **change}, folder)


def test_a_changed_model_file_fails_the_checksum(stand_in):
    folder, settings = stand_in
    with open(folder / "stand_in_v1.joblib", "ab") as file:
        file.write(b"tampered")
    with pytest.raises(ModelVerificationFailed):
        load_e8_adapter(settings, folder)


def test_a_missing_model_is_unavailable(tmp_path):
    with pytest.raises(ModelUnavailable):
        load_e8_adapter(load_settings(), tmp_path)


def test_the_model_is_loaded_once():
    built = []

    def factory():
        built.append(1)
        return FakeRecognizer()

    service = ModelService(factory)
    service.load()
    service.load()
    assert built == [1] and service.adapter() is service.adapter()


def test_info_shows_safe_facts_only(client):
    response = client.get("/api/v1/model/info", headers=AUTH)
    info = response.json()
    assert (info["status"], info["verification"]) == ("loaded", "verified")
    assert (info["trees"], info["input_features"], info["class_count"], info["threshold"]) == \
        (100, 96, 4, 0.8)
    assert "calibrated" in info["score_meaning"]
    for private in ("sha256", "fingerprint", "joblib", "artifacts", ":\\"):
        assert private not in response.text


def test_info_after_failed_verification():
    def bad():
        raise ModelVerificationFailed()

    with make_client(ModelService(bad)) as client:
        info = client.get("/api/v1/model/info", headers=AUTH).json()
        assert (info["status"], info["verification"], info["name"]) == \
            (ModelStatus.VERIFICATION_FAILED, "failed", None)
        with pytest.raises(ModelVerificationFailed):
            client.app.state.services.model.adapter()
