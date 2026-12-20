"""The package delivery mission: collisions, pickup, transport, delivery, STOP and reset."""

import pytest

from app.core.exceptions import InvalidStateTransition
from app.schemas.robot import Position
from app.services import delivery_world as world
from app.services.robot_state_service import RobotStateService
from backend.tests.conftest import make_client


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def rig():
    clock = Clock()
    return RobotStateService(clock=clock), clock


def go(robot, clock, *commands):
    for command in commands:
        assert robot.perform(command), robot.status().last_action.message
        clock.t += 10  # the action has finished
        robot.tick()


def at(robot):
    p = robot.status().position
    return (p.x, p.y)


def place(robot, x, y):
    robot._set(robot.status().state, "test", position=Position(x=x, y=y))


# From the centre (facing right): down two, then left two -> the pickup cell, facing left.
TO_PICKUP = ["rotate", "forward", "forward", "rotate", "forward", "forward"]
# From the pickup cell (facing left): up two, right two, up two, right two -> the delivery cell.
TO_DELIVERY = ["rotate", "forward", "forward", "rotate", "forward", "forward", "rotate_left", "forward", "forward",
               "rotate", "forward", "forward"]


def test_both_places_are_reachable_around_the_obstacles():
    assert world.reachable((0, 0), world.PICKUP) and world.reachable((0, 0), world.DELIVERY)
    assert world.PICKUP not in world.OBSTACLES and world.DELIVERY not in world.OBSTACLES
    assert (0, 0) not in world.OBSTACLES and all(world.inside(*o) for o in world.OBSTACLES)


def test_it_starts_ready_with_the_package_waiting():
    m = rig()[0].status().mission
    assert (m.state, m.package, m.commands, m.blocked, m.started_at) == ("ready", "at_pickup", 0, 0, None)
    assert m.obstacles and (m.pickup.x, m.pickup.y) == (-2, 2) and (m.delivery.x, m.delivery.y) == (2, -2)


def test_an_obstacle_blocks_movement_and_is_counted():
    robot, clock = rig()
    place(robot, 0, 2)
    assert robot.status().heading == "right"  # (1,2) is a crate
    assert robot.perform("forward") is False and at(robot) == (0, 2)
    m = robot.status().mission
    assert m.blocked == 1 and m.last_event.kind == "blocked" and not m.last_event.ok
    assert "obstacle" in robot.status().last_action.message
    assert robot.status().state != "moving"  # a refused move does not animate


def test_the_edge_blocks_movement_too():
    robot, clock = rig()
    go(robot, clock, "forward", "forward")
    assert at(robot) == (2, 0)
    assert robot.perform("forward") is False and at(robot) == (2, 0)
    assert robot.status().mission.blocked == 1
    assert "edge" in robot.status().last_action.message


def test_return_to_centre_cannot_drive_through_an_obstacle():
    robot, clock = rig()
    place(robot, 2, 1)  # x first: (1,1) is a crate
    assert robot.perform("home") is False and at(robot) == (2, 1)
    assert robot.status().mission.blocked == 1
    place(robot, 2, 2)  # (1,2) is a crate too
    assert robot.perform("home") is False
    place(robot, -2, 2)  # (-1,2),(0,2),(0,1),(0,0): clear
    assert robot.perform("home") is True and at(robot) == (0, 0)


def test_pickup_far_from_the_package_is_refused_and_does_not_start_the_mission():
    robot, _ = rig()
    assert robot.perform("pickup") is False
    m = robot.status().mission
    assert m.package == "at_pickup" and m.state == "ready" and m.commands == 0 and m.started_at is None
    assert not m.last_event.ok and "Too far" in m.last_event.message


def test_a_full_mission_in_order():
    robot, clock = rig()
    go(robot, clock, *TO_PICKUP)
    assert at(robot) == (-2, 2)
    m = robot.status().mission
    assert m.state == "navigate_to_pickup" and m.can_pickup and m.started_at is not None
    go(robot, clock, "pickup")
    m = robot.status().mission
    assert (m.state, m.package) == ("package_collected", "on_robot")
    go(robot, clock, "rotate")  # turning is not yet moving off with the package
    assert robot.status().mission.state == "package_collected"
    go(robot, clock, *TO_DELIVERY[1:])
    assert at(robot) == (2, -2)
    m = robot.status().mission
    assert m.state == "transporting" and m.can_deliver and not m.finished_at
    go(robot, clock, "deliver")
    m = robot.status().mission
    assert (m.state, m.package) == ("delivery_completed", "delivered") and m.finished_at and m.elapsed_s > 0
    assert m.commands == len(TO_PICKUP) + 1 + 1 + len(TO_DELIVERY[1:]) + 1 and m.blocked == 0


def test_pickup_works_from_a_cell_next_to_the_zone_but_not_two_away():
    robot, _ = rig()
    place(robot, -1, 1)
    assert robot.perform("pickup") is True
    robot2, _ = rig()
    place(robot2, 0, 2)
    assert robot2.perform("pickup") is False


def test_no_double_pickup_and_the_package_travels_with_the_robot():
    robot, clock = rig()
    place(robot, -2, 2)
    go(robot, clock, "pickup")
    assert robot.perform("pickup") is False
    assert "already on the tray" in robot.status().last_action.message
    go(robot, clock, "rotate_left", "forward")
    assert robot.status().mission.package == "on_robot" and robot.status().mission.state == "transporting"


def test_delivery_only_on_the_delivery_cell_and_only_with_the_package():
    robot, clock = rig()
    place(robot, 2, -2)
    assert robot.perform("deliver") is False and "no package" in robot.status().last_action.message
    place(robot, -2, 2)
    go(robot, clock, "pickup")
    place(robot, 2, -1)  # next to it is not enough
    assert robot.perform("deliver") is False and "delivery spot" in robot.status().last_action.message
    assert robot.status().mission.package == "on_robot"
    place(robot, 2, -2)
    go(robot, clock, "deliver")
    assert robot.perform("deliver") is False  # no double delivery
    assert robot.perform("pickup") is False and robot.status().mission.package == "delivered"


def test_nothing_is_picked_up_or_delivered_while_still_moving():
    robot, clock = rig()
    place(robot, -2, 2)
    assert robot.perform("forward") is True  # one step, still under way
    assert robot.perform("pickup") is False and "stopped moving" in robot.status().last_action.message
    clock.t += 10
    robot.tick()
    assert robot.perform("pickup") is True


def test_counters_freeze_after_the_delivery():
    robot, clock = rig()
    place(robot, -2, 2)
    go(robot, clock, "pickup")
    place(robot, 2, -2)
    go(robot, clock, "deliver")
    before = robot.status().mission
    go(robot, clock, "rotate")
    after = robot.status().mission
    assert (after.commands, after.blocked, after.elapsed_s) == (before.commands, before.blocked, before.elapsed_s)


def test_stop_cancels_the_movement_in_progress_and_resume_does_not_replay_it():
    robot, clock = rig()
    go(robot, clock, "rotate")  # down
    assert robot.perform("forward") and at(robot) == (0, 1) and robot.status().state == "moving"
    assert robot.perform("forward") and at(robot) == (0, 2)
    robot.stop("button")
    assert at(robot) == (0, 0)  # back where the first movement began
    assert robot.status().mission.last_event.kind == "stopped"
    assert robot.perform("forward") is False  # still stopped
    robot.resume()
    clock.t += 30
    robot.tick()
    assert at(robot) == (0, 0) and robot.status().state == "idle" and robot.status().action is None


def test_stop_after_the_action_finished_changes_no_position():
    robot, clock = rig()
    go(robot, clock, "forward")
    robot.stop("button")
    assert at(robot) == (1, 0)


def test_stop_while_paused_also_cancels_the_movement():
    robot, clock = rig()
    robot.perform("forward")
    robot.pause("button")
    robot.stop("button")
    assert at(robot) == (0, 0)


def test_losing_the_connection_cancels_the_movement_as_well():
    robot, _ = rig()
    robot.perform("forward")
    robot.connection_lost()
    assert at(robot) == (0, 0) and robot.status().state == "disconnected"


def test_reset_restores_the_robot_the_package_and_the_counters():
    robot, clock = rig()
    place(robot, -2, 2)
    go(robot, clock, "pickup")
    place(robot, 2, -2)
    go(robot, clock, "deliver")
    robot.reset()
    s = robot.status()
    assert at(robot) == (0, 0) and s.heading == "right" and s.state == "idle"
    m = s.mission
    assert (m.state, m.package, m.commands, m.blocked, m.started_at, m.finished_at, m.elapsed_s) == \
        ("ready", "at_pickup", 0, 0, None, None, None)
    assert m.last_event.kind == "reset"
    go(robot, clock, "rotate")
    assert robot.status().mission.commands == 1


def test_reset_is_refused_while_stopped():
    robot, _ = rig()
    robot.stop("button")
    with pytest.raises(InvalidStateTransition):
        robot.reset()


def test_a_complete_delivery_through_the_http_command_path():
    with make_client() as client:
        def send(command):
            r = client.post("/api/v1/robot/command", json={"command": command})
            assert r.status_code == 200, r.text
            return r.json()

        clock = Clock()
        robot = client.app.state.services.robot
        robot._clock = clock  # actions finish when we say so
        for command in [*TO_PICKUP, "pickup", *TO_DELIVERY, "deliver"]:
            result = send(command)
            assert result["last_action"]["accepted"], (command, result["last_action"])
            clock.t += 10
            robot.tick()
        state = client.get("/api/v1/robot/state").json()
        assert state["position"] == {"x": 2, "y": -2}
        m = state["mission"]
        assert m["state"] == "delivery_completed" and m["package"] == "delivered" and m["blocked"] == 0
        assert m["commands"] == len(TO_PICKUP) + len(TO_DELIVERY) + 2
        assert client.post("/api/v1/robot/command", json={"command": "deliver"}).json()["mission"]["package"] == "delivered"
        assert client.post("/api/v1/robot/reset").json()["mission"]["state"] == "ready"


def test_four_reachable_houses_and_the_default_is_the_original_spot():
    assert sorted(world.HOUSES) == [1, 2, 3, 4] and world.HOUSES[world.DEFAULT_HOUSE] == world.DELIVERY
    for cell in world.HOUSES.values():
        assert cell not in world.OBSTACLES and world.reachable((0, 0), cell) and cell != world.PICKUP


def test_the_package_is_only_accepted_at_the_chosen_house():
    robot, clock = rig()
    assert robot.set_destination(4)
    go(robot, clock, *TO_PICKUP, "pickup")
    place(robot, *world.DELIVERY)
    assert not robot.perform("deliver")  # house 3 is no longer the destination
    place(robot, *world.HOUSES[4])
    assert robot.perform("deliver") and robot.status().mission.package == "delivered"
    with pytest.raises(InvalidStateTransition):
        robot.set_destination(1)


def test_choosing_a_house_never_moves_and_never_releases_a_stop():
    robot, _ = rig()
    before = robot.status().position
    robot.set_destination(1)
    assert robot.status().position == before and robot.status().mission.delivery.x == -2
    robot.stop("test")
    with pytest.raises(InvalidStateTransition):
        robot.set_destination(2)
    assert robot.status().state == "stopped"


def test_destination_endpoint(client):
    body = client.post("/api/v1/robot/destination", json={"house": 2}).json()
    assert body["changed"] and body["mission"]["destination"] == 2 and len(body["mission"]["houses"]) == 4
    assert client.post("/api/v1/robot/destination", json={"house": 5}).status_code == 422
