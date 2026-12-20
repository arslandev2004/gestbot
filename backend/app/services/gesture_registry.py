"""One registry of every gesture and the canonical robot action it refers to (static and dynamic).

It is assembled from the existing sources, so nothing is duplicated: the static mapping comes from
`configs/gesture_commands.json` (the command engine's own file), the dynamic gestures from the validated
catalogue, and the actions from `configs/robot_actions.json`. Read-only: it never executes anything.
A future voice command would reference the same action ids.
"""

from __future__ import annotations

from app.core.behaviour import load_behaviour
from app.services.gesture_catalogue import Catalogue, load_catalogue, robot_actions
from app.services.robot_state_service import NAMES


def validate_actions() -> None:
    """The action file and the robot must agree exactly: no invented capability, none left out."""
    ids = set(robot_actions()["actions"])
    if ids != set(NAMES):
        raise RuntimeError(f"robot_actions.json and the robot differ: {sorted(ids ^ set(NAMES))}")


def build_registry(catalogue: Catalogue | None = None) -> dict:
    validate_actions()
    catalogue = catalogue or load_catalogue()
    actions = robot_actions()
    behaviour = load_behaviour()
    static = []
    for label, action in behaviour.mapping.items():
        if action is None:
            continue
        info = actions["actions"][action]
        static.append({"label": label, "model": "pointing_rule" if label.startswith("point_") else "static_e8", "action": action, "functional_name": info["name"],
                       "category": info["category"], "mapping_state": "enabled",
                       "instant_stop": label in behaviour.instant_stop})
    dynamic = []
    for g in catalogue.gestures:
        entry = g.model_dump()
        entry["action_name"] = actions["actions"][g.robot.action]["name"] if g.robot.action else None
        entry["robot_response"] = actions["actions"][g.robot.action]["response"] if g.robot.action else None
        entry["robot_supports_intent"] = bool(g.robot.action or g.robot.candidate_action)
        dynamic.append(entry)
    return {"actions": actions["actions"], "command_sources": actions["command_sources"],
            "implemented_sources": actions["implemented_sources"], "threshold_dynamic": catalogue.threshold,
            "static": static, "dynamic": dynamic}
