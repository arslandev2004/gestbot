"""The imitation studio watches recognition without driving the robot; Stop is never switched off."""

from backend.tests.conftest import make_client
from backend.tests.test_robot import HANDS


def test_observing_expires_and_is_off_by_default():
    with make_client() as client:
        recognition = client.app.state.services.recognition
        assert not recognition.observing
        assert client.post("/api/v1/interaction/observe", json={"on": True}).json() == {"observing": True}
        recognition._observe_until = 0.0  # the page stopped asking
        assert not recognition.observing
        client.post("/api/v1/interaction/observe", json={"on": True})
        assert client.post("/api/v1/interaction/observe", json={"on": False}).json() == {"observing": False}


def test_observing_keeps_the_model_answer_and_stops_only_a_busy_robot():
    with make_client() as client:
        services = client.app.state.services
        services.recognition.observe(True)
        services.recognition.process_hands(HANDS, 640, 480)  # the fake model says "stop"
        assert services.robot.status().state == "idle"  # nothing was moving: just a pose to copy
        services.robot.perform("greet", "button")
        services.recognition.observe(True)
        (prediction,) = services.recognition.process_hands(HANDS, 640, 480)
        assert prediction.label == "stop" and services.robot.status().state == "stopped"


def test_the_stop_button_works_while_observing():
    with make_client() as client:
        client.post("/api/v1/interaction/observe", json={"on": True})
        assert client.post("/api/v1/robot/stop").json()["state"] == "stopped"
