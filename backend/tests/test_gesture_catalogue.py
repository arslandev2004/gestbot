"""The 27-class dynamic gesture catalogue: valid, unique, read-only, and unable to move the robot."""

from __future__ import annotations

import copy
import json

import pytest
from pydantic import ValidationError

from app.services import gesture_catalogue as gc
from gesturecontrol.vision.config import REPOSITORY


@pytest.fixture(scope="module")
def raw():
    return json.loads(gc.CATALOGUE_PATH.read_text(encoding="utf-8"))


def test_all_27_classes_load_with_unique_ids_and_names():
    cat = gc.load_catalogue()
    assert [g.class_id for g in cat.gestures] == list(range(1, 28))
    assert len({g.name.casefold() for g in cat.gestures}) == 27
    assert all(g.name_status == "provisional" and g.verification != "verified" for g in cat.gestures)


def test_validation_rejects_bad_data(raw):
    for mutate in (
        lambda d: d["gestures"].pop(),
        lambda d: d["gestures"][1].__setitem__("name", d["gestures"][0]["name"]),
        lambda d: d["gestures"][1].__setitem__("functional_name", d["gestures"][0]["functional_name"]),
        lambda d: d["gestures"][0]["robot"].update(state="proposed", action="levitate"),
        lambda d: d["gestures"][0].__setitem__("category", "magic"),
        lambda d: d["gestures"][0]["robot"].update(state="enabled"),
        lambda d: d["gestures"][0].__setitem__("class_id", 28),
        lambda d: d["gestures"][0].__setitem__("summary", ""),
        lambda d: d["gestures"][0]["robot"].update(state="proposed", action=None),
        lambda d: d["gestures"][0].__setitem__("min_confidence", 0.5),
    ):
        broken = copy.deepcopy(raw)
        mutate(broken)
        with pytest.raises(ValidationError):
            gc.parse(broken)


def test_stop_can_never_be_linked(raw):
    broken = copy.deepcopy(raw)
    broken["gestures"][0]["robot"].update(state="approved", action="stop")
    with pytest.raises(ValidationError):
        gc.parse(broken)


def test_unknown_class_gets_a_safe_fallback():
    for unknown in (None, 0, 28, -3):
        entry = gc.describe(unknown)
        assert entry["name"] == "Unknown gesture" and entry["robot"]["state"] == "disabled"
        assert gc.executable_action(unknown) is None


def test_proposed_and_disabled_mappings_cannot_execute(raw):
    cat = gc.load_catalogue()
    assert {g.class_id for g in cat.gestures if g.robot.state == "proposed"} == {9, 12, 23}
    assert not [g for g in cat.gestures if g.robot.state == "approved"]  # nothing is approved in this release
    assert all(gc.executable_action(n) is None for n in range(1, 28))
    approved = copy.deepcopy(raw)
    approved["gestures"][11]["robot"]["state"] = "approved"
    assert gc.executable_action(12, gc.parse(approved)) == "greet"  # only an explicit approval would ever count


def test_unreliable_and_overlapping_classes_get_no_mapping():
    cat = {g.class_id: g for g in gc.load_catalogue().gestures}
    for n in (7, 8, 20, 21, 27, 13, 14, 15, 24, 25, 2):
        assert cat[n].robot.state == "disabled" and cat[n].robot.action is None or n in (1, 2) and cat[n].robot.state == "disabled"
    assert all(cat[n].category == "experimental" for n in (13, 14, 15, 24, 25, 20, 21))


def test_command_configuration_is_untouched():
    assert json.loads((REPOSITORY / "configs" / "dynamic_commands.json").read_text())["mapping"] == {}


def test_catalogue_endpoint_is_read_only(client):
    response = client.get("/api/v1/dynamic/catalogue")
    assert response.status_code == 200 and len(response.json()["gestures"]) == 27
    assert client.post("/api/v1/dynamic/catalogue", json={}).status_code == 405
    assert client.put("/api/v1/dynamic/catalogue", json={}).status_code == 405


def test_threshold_is_unchanged():
    assert gc.load_catalogue().threshold == 0.647685


def test_catalogue_labels_match_the_shadow_classes_and_shadow_cannot_command():
    """Class identity -> catalogue: every label the shadow service can report has an entry, and the shadow router has no mapping."""
    from app.services.dynamic_shadow import class_label
    cat = gc.load_catalogue()
    assert {g.label for g in cat.gestures} == {class_label(n) for n in range(1, 28)}
    source = (REPOSITORY / "backend" / "app" / "services" / "dynamic_shadow.py").read_text(encoding="utf-8")
    assert "mapping={}" in source.replace(" ", "")  # the shadow router is built with an empty mapping
    assert "gesture_catalogue" not in source  # the shadow service never consults the catalogue for commands
