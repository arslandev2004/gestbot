"""Events: authentication, format, several clients, disconnects and slow clients."""

import asyncio
import json
import time
from types import SimpleNamespace

import pytest
from starlette.websockets import WebSocketDisconnect

from app.api.websocket.events import events_socket
from app.api.websocket.manager import EventManager
from app.dependencies import build_services
from app.schemas.events import EventType
from app.services.model_service import ModelService
from app.services.robot_state_service import RobotStateService
from backend.tests.conftest import (AUTH, TOKEN, FakeRecognizer, authenticate, connect,
                                    make_client, make_settings)

ENVELOPE = {"event_id", "type", "timestamp", "schema_version", "sequence", "payload"}


def closed_with(socket) -> int:
    with pytest.raises(WebSocketDisconnect) as closed:
        socket.receive_json()
    return closed.value.code


def wait_until(condition) -> None:
    deadline = time.time() + 2
    while not condition():
        assert time.time() < deadline, "condition not reached"
        time.sleep(0.01)


def test_authenticated_client_gets_a_snapshot(client):
    with connect(client) as socket:
        events = authenticate(socket)
    assert [e["type"] for e in events] == ["system.status", "model.status", "robot.state"]
    assert all(set(e) == ENVELOPE and e["schema_version"] == 1 for e in events)
    assert len({e["event_id"] for e in events}) == 3


@pytest.mark.parametrize("message", [
    {"type": "auth", "token": "wrong" * 10}, {"type": "auth"}, {"type": "hello"},
    {"token": TOKEN}, "not json", [1, 2], {"type": "auth", "token": 5}])
def test_bad_authentication_closes_without_data(client, services, message):
    with connect(client) as socket:
        socket.send_text(message) if isinstance(message, str) else socket.send_json(message)
        assert closed_with(socket) == 1008
    assert not services.events.clients


def test_silence_is_not_authentication(client):
    with connect(client) as socket:
        assert closed_with(socket) == 1008


def test_nothing_is_sent_before_authentication(client, services):
    with connect(client) as socket:
        services.robot.stop("test")  # published while this client is not authenticated
        assert authenticate(socket)[2]["payload"]["state"] == "stopped"


def test_several_clients_receive_the_same_event(client, services):
    with connect(client) as first, connect(client) as second:
        authenticate(first), authenticate(second)
        client.post("/api/v1/robot/stop", headers=AUTH)
        received = [first.receive_json(), second.receive_json()]
        assert [e["type"] for e in received] == ["robot.state"] * 2
        assert received[0]["event_id"] == received[1]["event_id"]
        assert first.receive_json()["type"] == "robot.command"
        client.post("/api/v1/robot/stop", headers=AUTH)  # nothing changes
        client.post("/api/v1/robot/resume", headers=AUTH)
        assert first.receive_json()["payload"]["state"] == "idle"  # no duplicate before it


def test_events_published_from_another_thread_arrive(client, services):
    with connect(client) as socket:
        authenticate(socket)
        services.recognition.process_hands([], 640, 480)  # this test thread is not the loop
        event = socket.receive_json()
        assert event["type"] == "recognition.prediction"
        assert event["payload"]["predictions"][0]["status"] == "no_hand"


def test_the_robot_halts_when_the_last_client_leaves(client, services):
    services.robot.activate("test")
    with connect(client) as first:
        authenticate(first)
        with connect(client) as second:
            authenticate(second)
        wait_until(lambda: len(services.events.clients) == 1)
        assert services.robot.status().state == "active"  # someone is still watching
    wait_until(lambda: not services.events.clients)
    wait_until(lambda: services.robot.status().state == "disconnected")
    with connect(client) as again:  # reconnecting does not resume
        assert authenticate(again)[2]["payload"]["state"] == "disconnected"


def test_client_limit():
    with make_client(ws_max_clients=1) as client:
        with connect(client) as first:
            authenticate(first)
            with connect(client) as second:
                assert closed_with(second) == 1013


def test_oversized_message_disconnects(client, services):
    with connect(client) as socket:
        authenticate(socket)
        socket.send_text("x" * 5000)
        assert closed_with(socket) == 1000
    wait_until(lambda: not services.events.clients)


class Stuck:
    """A client that never finishes receiving."""

    async def send_json(self, data):
        await asyncio.sleep(60)


def test_a_slow_client_delays_nothing_and_is_dropped():
    async def scenario():
        manager = EventManager(queue_size=4, send_timeout=0.2)
        manager.bind(asyncio.get_running_loop())
        client = manager.add(Stuck())
        sender = asyncio.create_task(manager.send_pending(client))
        robot = RobotStateService()
        robot.subscribe(lambda s: manager.publish(EventType.ROBOT_STATE, {"state": s.state}))
        start = time.perf_counter()
        for number in range(500):
            manager.publish(EventType.PREDICTION, {"n": number})
        robot.stop("button")  # must not wait for the client
        elapsed = time.perf_counter() - start
        queued = [(e.type, e.payload) for e in client.pending]
        await asyncio.wait_for(sender, 2)  # the stalled send gives up
        return elapsed, queued, client.close_code, robot.status().state

    elapsed, queued, code, state = asyncio.run(scenario())
    assert elapsed < 0.5 and state == "stopped" and code == 1011
    assert [kind for kind, _ in queued] == ["recognition.prediction", "robot.state"]
    assert queued[0][1] == {"n": 499}  # only the newest prediction is kept


def test_a_queue_full_of_important_events_disconnects():
    async def scenario():
        manager = EventManager(queue_size=4)
        manager.bind(asyncio.get_running_loop())
        client = manager.add(Stuck())
        manager.publish(EventType.METRICS, {})
        for _ in range(4):
            manager.publish(EventType.ERROR, {})
        kinds = {e.type for e in client.pending}
        manager.publish(EventType.ERROR, {})
        return kinds, client.close_code, len(client.pending)

    kinds, code, left = asyncio.run(scenario())
    assert kinds == {"application.error"}  # the droppable one went first
    assert code == 1013 and left == 0


def test_a_cancelled_handler_still_halts_the_robot():
    """A server shutting down cancels the handler; the safety cleanup must still run."""
    async def scenario():
        services = build_services(make_settings(), ModelService(FakeRecognizer))
        services.model.load()
        services.events.bind(asyncio.get_running_loop())
        services.robot.activate("test")
        socket = Silent(services)
        handler = asyncio.create_task(events_socket(socket))
        while not services.events.clients:
            await asyncio.sleep(0.01)
        handler.cancel()
        await asyncio.gather(handler, return_exceptions=True)
        return len(services.events.clients), services.robot.status().state

    assert asyncio.run(scenario()) == (0, "disconnected")


class Silent:
    """Authenticates, then says and reads nothing more."""

    def __init__(self, services):
        self.app = SimpleNamespace(state=SimpleNamespace(services=services))
        self.messages = [json.dumps({"type": "auth", "token": TOKEN})]

    async def accept(self):
        pass

    async def receive_text(self):
        if self.messages:
            return self.messages.pop()
        await asyncio.sleep(60)

    async def send_json(self, data):
        pass

    async def close(self, code=1000):
        pass
