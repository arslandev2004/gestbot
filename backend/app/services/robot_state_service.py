"""The only place the robot's state changes. Independent of the AI model.

Idle and active robots accept actions. An action (moving, rotating, an emotion,
attention) ends by itself and returns to active; with no valid gesture for a
while, the robot goes to idle. Pause freezes an action and Resume continues it.

Stopped (and disconnected) is latched: every command is refused and only
`resume`, the on-screen button, leaves it. It goes to idle, so the robot never
starts moving by itself.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from app.core.behaviour import Behaviour, load_behaviour
from app.core.exceptions import InvalidStateTransition
from app.core.logging import log
from app.schemas.common import utcnow
from app.schemas.robot import (ENGAGED, HALTED, House, LastAction, MissionEvent, MissionStatus, Position, RobotState,
                               RobotStatus)
from app.services import delivery_world as world

HEADINGS = ("up", "right", "down", "left")  # clockwise
STEPS = {"up": (0, -1), "right": (1, 0), "down": (0, 1), "left": (-1, 0)}
NAMES = {"start": "Start", "pause": "Pause", "resume_pause": "Continue",
         "forward": "Go forward", "backward": "Go backward", "rotate": "Turn right",
         "rotate_left": "Turn left", "rotate_180": "Turn around", "return_depot": "Return to depot",
         "home": "Return to centre", "faster": "Speed up",
         "slower": "Slow down", "mute": "Mute", "greet": "Say hello", "happy": "Happy",
         "disappointed": "Sad", "celebrate": "Celebrate", "dance": "Dance", "confirm": "Nod yes",
         "attention": "Pay attention", "stop": "Stop", "pickup": "Pick up", "deliver": "Deliver",
         "walk_up": "Walk forward", "walk_down": "Walk backward", "walk_left": "Walk left", "walk_right": "Walk right",
         "confirm_action": "Confirm", "change_destination": "Choose house again",
         **{f"select_{n}": f"House {n}" for n in world.HOUSES}}
SYSTEM = frozenset({"start", "pause", "resume_pause", "stop"})  # not counted as mission commands
PICKUP_MS, DELIVER_MS = 900, 900
WALKS = {f"walk_{way}": way for way in HEADINGS}  # turn that way and take one step
SELECTS = {f"select_{n}": n for n in world.HOUSES}
MENU = frozenset({*SELECTS, "change_destination", "confirm_action"})  # choosing a house is not a mission command
EXPRESSIONS = {"greet": RobotState.GREETING, "happy": RobotState.HAPPY,
               "disappointed": RobotState.DISAPPOINTED, "celebrate": RobotState.CELEBRATING,
               "dance": RobotState.DANCING, "attention": RobotState.ATTENTION,
               "confirm": RobotState.ACTIVE}


class RobotStateService:
    def __init__(self, behaviour: Behaviour | None = None,
                 clock: Callable[[], float] = time.monotonic):
        self.behaviour = behaviour or load_behaviour()
        self._clock = clock
        self._lock = threading.RLock()  # the recognition thread and requests both call in
        self._listeners: list[Callable[[RobotStatus], None]] = []
        self._ends_at: float | None = None  # when the current action finishes
        self._remaining: tuple[RobotState, str | None, float] | None = None  # while paused
        self._last_input = clock()
        self._status = RobotStatus(state=RobotState.IDLE, latched=False, reason="startup",
                                   revision=0, updated_at=utcnow(),
                                   speed=self.behaviour.speed.default)
        self._motion: tuple[Position, str] | None = None  # where the pending movement started (STOP rewinds to it)
        self._destination = world.DEFAULT_HOUSE  # the choice survives a mission reset
        self._clear_mission()
        self._status = self._status.model_copy(update={"mission": self._mission_view(Position())})

    # ---- the delivery mission (state lives here, the browser only draws it)
    def _clear_mission(self) -> None:
        self._pkg = "at_pickup"
        self._moved = False  # moved since the package was collected
        self._began: float | None = None
        self._began_at = self._finished_at = None
        self._elapsed: float | None = None
        self._commands = self._blocked = self._event_seq = 0
        self._event: MissionEvent | None = None
        self._motion = None
        self._route: list[str] = []  # the actions still to do on the way back to the depot
        self._returning = False  # driving back to the depot, until its last action has finished
        self._chosen, self._preview = False, None

    def _selecting(self) -> bool:
        return not self._chosen and self._pkg != "delivered"

    def _moving(self) -> bool:
        return self._motion is not None and (
            self._remaining is not None or (self._ends_at is not None and self._clock() < self._ends_at))

    def _note(self, kind: str, ok: bool, message: str) -> None:
        self._event_seq += 1
        self._event = MissionEvent(kind=kind, ok=ok, message=message, seq=self._event_seq)

    def _begin(self) -> None:
        self._chosen = True  # driving off (by button) keeps the current house
        if self._began is None:
            self._began, self._began_at = self._clock(), utcnow()

    def _mission_view(self, pos: Position) -> MissionStatus:
        here = (pos.x, pos.y)
        can_pickup = self._pkg == "at_pickup" and world.near_pickup(*here) and not self._moving()
        target = world.HOUSES[self._destination]
        can_deliver = self._pkg == "on_robot" and here == target and not self._moving()
        if self._pkg == "delivered":
            state, objective = "delivery_completed", "Delivery completed"
        elif self._pkg == "on_robot":
            state = "transporting" if self._moved else "package_collected"
            objective = ("Press Deliver" if can_deliver else f"Take the package to house {self._destination}, on the orange delivery spot")
        else:
            state = "navigate_to_pickup" if self._began is not None else "ready"
            objective = "Press Pick up" if can_pickup else "Drive to the teal pickup zone"
        can_return = (self._pkg != "on_robot" and here != world.DEPOT and not self._returning
                      and world.reachable(here, world.DEPOT) and not self._status.latched)
        return MissionStatus(
            can_return=can_return, returning=self._returning, depot=Position(x=world.DEPOT[0], y=world.DEPOT[1]),
            state=state, package=self._pkg, objective=objective, commands=self._commands, blocked=self._blocked,
            started_at=self._began_at, finished_at=self._finished_at, elapsed_s=self._elapsed,
            can_pickup=can_pickup, can_deliver=can_deliver, pickup=Position(x=world.PICKUP[0], y=world.PICKUP[1]),
            delivery=Position(x=target[0], y=target[1]), destination=self._destination,
            houses=[House(number=n, x=x, y=y) for n, (x, y) in world.HOUSES.items()], pickup_radius=world.PICKUP_RADIUS,
            grid=self.behaviour.grid, obstacles=[Position(x=x, y=y) for x, y in sorted(world.OBSTACLES)],
            last_event=self._event, selecting=self._selecting(), preview=self._preview if self._selecting() else None)

    def _cancel_motion(self) -> dict:
        """STOP: a movement still under way is cancelled, so the robot is back where it was, and nothing is queued
        to replay when it is resumed."""
        origin, pending = self._motion, self._moving()
        self._motion = None
        if origin and pending:
            position, heading = origin
            if (position, heading) != (self._status.position, self._status.heading):
                self._note("stopped", True, "Stopped. The movement in progress was cancelled.")
                return {"position": position, "heading": heading}
        return {}

    def _block(self, message: str) -> tuple[bool, str]:
        if self._finished_at is None:
            self._begin()
            self._blocked += 1
        self._note("blocked", False, message)
        return False, message

    def subscribe(self, listener: Callable[[RobotStatus], None]) -> None:
        self._listeners.append(listener)

    def status(self) -> RobotStatus:
        return self._status

    def _set(self, state: RobotState, reason: str, **changes) -> bool:
        before = self._status
        changes = {k: v for k, v in changes.items() if getattr(before, k) != v}
        mission = self._mission_view(changes.get("position", before.position))
        if mission != before.mission:
            changes["mission"] = mission
        if state == before.state and not changes:
            return False
        self._status = before.model_copy(update={
            **changes, "state": state, "latched": state in HALTED, "reason": reason,
            "revision": before.revision + 1, "updated_at": utcnow()})
        if state != before.state:
            log("robot_state", previous=str(before.state), state=str(state), reason=reason)
        for listener in self._listeners:
            try:
                listener(self._status)
            except Exception:  # telling others must never undo or block a stop
                log("robot_listener_failed", logging.ERROR, exc_info=True)
        return True

    def stop(self, reason: str, **changes) -> bool:
        """Always succeeds; repeating it changes nothing."""
        with self._lock:
            undone = self._cancel_motion()
            self._route, self._returning = [], False  # a stop also ends the drive back to the depot
            self._ends_at = self._remaining = self._preview = None
            if self._status.state == RobotState.STOPPED:
                return False
            return self._set(RobotState.STOPPED, reason, action=None, **{**undone, **changes})

    def resume(self, reason: str = "resume_button") -> bool:
        with self._lock:
            state = self._status.state
            if state in HALTED:
                return self._set(RobotState.IDLE, reason, action=None)
            if state == RobotState.PAUSED:
                self._last_input = self._clock()
                then, action, left = self._remaining or (RobotState.ACTIVE, None, 0.0)
                self._remaining = None
                self._ends_at = self._clock() + left if left else None
                return self._set(then, reason, action=action)
            raise InvalidStateTransition("There is nothing to resume.", {"state": str(state)})

    def reset(self, reason: str = "reset_button") -> bool:
        """Back to the start: centre, facing right, default speed, sound on, idle. A stop is NOT released by this
        (only Resume releases it), so a reset can never make a stopped robot move."""
        with self._lock:
            if self._status.latched:
                raise InvalidStateTransition("The robot is stopped. Press Resume robot first.",
                                             {"state": str(self._status.state)})
            self._ends_at = self._remaining = None
            self._last_input = self._clock()
            self._clear_mission()  # also forgets any drive back to the depot
            self._note("reset", True, "Mission reset: robot, package and counters are back at the start.")
            return self._set(RobotState.IDLE, reason, action=None, position=Position(), heading="right",
                             speed=self.behaviour.speed.default, muted=False)

    def set_destination(self, house: int) -> bool:
        """Which house the package goes to. Never moves the robot; refused while stopped or after delivery."""
        with self._lock:
            if self._status.latched:
                raise InvalidStateTransition("The robot is stopped. Press Resume robot first.",
                                             {"state": str(self._status.state)})
            if self._pkg == "delivered":
                raise InvalidStateTransition("The package is already delivered. Reset the mission first.")
            if house == self._destination and self._chosen:
                return False
            self._destination, self._chosen, self._preview = house, True, None
            self._note("destination", True, f"Destination: house {house}.")
            return self._set(self._status.state, self._status.reason)

    def activate(self, reason: str) -> bool:
        with self._lock:
            state = self._status.state
            if state not in (RobotState.IDLE, RobotState.ACTIVE):
                raise InvalidStateTransition(details={"state": str(state)})
            self._last_input = self._clock()
            return self._set(RobotState.ACTIVE, reason)

    def pause(self, reason: str) -> bool:
        with self._lock:
            state = self._status.state
            if state not in ENGAGED:
                raise InvalidStateTransition(details={"state": str(state)})
            if state != RobotState.PAUSED:
                left = max(0.0, self._ends_at - self._clock()) if self._ends_at else 0.0
                self._remaining = (state, self._status.action, left)
                self._ends_at = None
            return self._set(RobotState.PAUSED, reason)

    def connection_lost(self) -> bool:
        with self._lock:
            if self._status.state not in ENGAGED:
                return False  # nothing is moving
            undone = self._cancel_motion()
            self._route, self._returning = [], False
            self._ends_at = self._remaining = None
            return self._set(RobotState.DISCONNECTED, "client_disconnected", action=None, **undone)

    def keep_alive(self) -> None:
        """A valid gesture is in view: not idle yet."""
        self._last_input = self._clock()

    def tick(self) -> None:
        """Ends finished actions, and goes idle when nothing has happened for a while."""
        with self._lock:
            now = self._clock()
            state = self._status.state
            if state not in ENGAGED or state == RobotState.PAUSED:
                return
            if self._ends_at is not None:
                if now >= self._ends_at:
                    self._ends_at = self._motion = None
                    self._last_input = now  # the idle wait starts after the action
                    if self._route and self._next_route_step():
                        return  # the next action of the drive back to the depot has begun
                    if self._returning:
                        self._returning = False
                        if not self._route:
                            self._note("return", True, "Back at the depot.")
                    self._set(RobotState.ACTIVE, "action_finished", action=None)
            elif now - self._last_input >= self.behaviour.idle_after_s:
                self._set(RobotState.IDLE, "no_gesture_timeout", action=None)

    def perform(self, command: str, source: str = "button", gesture: str | None = None) -> bool:
        """Carry out one command, or record why not. True when it was carried out."""
        with self._lock:
            open_mission = self._finished_at is None
            if command == "confirm_action" and not self._selecting():  # thumbs up means what fits the stage
                command = "pickup" if self._pkg == "at_pickup" else "deliver"
            done, message = self._apply(command, f"{source}:{gesture or command}")
            if done and open_mission and command not in SYSTEM | MENU:
                self._begin()
                self._commands += 1
            record = LastAction(command=command, source=source, gesture=gesture, accepted=done,
                                message=message, at=utcnow())
            self._set(self._status.state, self._status.reason, last_action=record)
            return done

    def _apply(self, command: str, reason: str, internal: bool = False) -> tuple[bool, str]:
        behaviour, status = self.behaviour, self._status
        name = NAMES[command]
        if command == "stop":
            self.stop(reason)
            return True, "Stopped. Only the Resume button releases it."
        if status.latched:
            return False, f"{name} ignored: the robot is stopped. Press Resume robot."
        self._last_input = self._clock()
        if command == "mute":
            self._set(status.state, reason, muted=not status.muted)
            return True, "Muted" if self._status.muted else "Sound on"
        if command in ("faster", "slower"):
            speed = status.speed + (1 if command == "faster" else -1)
            if not behaviour.speed.min <= speed <= behaviour.speed.max:
                return False, f"{name} ignored: speed {status.speed} is the limit"
            self._set(status.state, reason, speed=speed)
            return True, f"Speed {speed} of {behaviour.speed.max}"
        if command == "resume_pause":
            if status.state != RobotState.PAUSED:
                return False, "Continue ignored: the robot is not paused"
            self.resume(reason)
            return True, "Continuing"
        if command == "pause":
            if status.state not in ENGAGED or status.state == RobotState.PAUSED:
                return False, "Pause ignored: there is nothing to pause"
            self.pause(reason)
            return True, "Paused"
        if status.state == RobotState.PAUSED:
            return False, f"{name} ignored: the robot is paused. Press Continue."
        if self._returning and not internal and command != "start":
            return False, f"{name} ignored: the robot is driving back to the depot. Show an open hand to stop it."
        if command == "start":
            self._ends_at = None
            self._set(RobotState.ACTIVE, reason, action=None)
            return True, "Started"
        if command in MENU:
            return self._menu(command, reason)
        if command in ("pickup", "deliver"):
            return self._handle(command, reason)
        if command == "return_depot":
            return self._return_to_depot(reason)
        level = status.speed - 1
        if command in WALKS:
            way = WALKS[command]
            dx, dy = STEPS[way]
            x, y = status.position.x + dx, status.position.y + dy
            if not world.inside(x, y, behaviour.grid):
                return self._block(f"{name} blocked: that is the edge of the area")
            if (x, y) in world.OBSTACLES:
                return self._block(f"{name} blocked: an obstacle is in the way")
            if not self._moving():
                self._motion = (status.position, status.heading)
            self._moved = self._moved or self._pkg == "on_robot"
            duration, state, changes = behaviour.move_ms[level], RobotState.MOVING, {
                "position": Position(x=x, y=y), "heading": way}
            message = name
        elif command in ("forward", "backward"):
            way = 1 if command == "forward" else -1  # backward keeps facing the same way
            dx, dy = (way * step for step in STEPS[status.heading])
            x, y = status.position.x + dx, status.position.y + dy
            if not world.inside(x, y, behaviour.grid):
                return self._block(f"{name} blocked: that is the edge of the area")
            if (x, y) in world.OBSTACLES:
                return self._block(f"{name} blocked: an obstacle is in the way")
            if not self._moving():
                self._motion = (status.position, status.heading)
            self._moved = self._moved or self._pkg == "on_robot"
            duration, state, changes = behaviour.move_ms[level], RobotState.MOVING, {
                "position": Position(x=x, y=y)}
            message = f"Stepping back, still facing {status.heading}" if way < 0 \
                else f"Moving one step {status.heading}"
        elif command == "home":
            if status.position == Position():
                return False, "Return ignored: already at the centre"
            here = (status.position.x, status.position.y)
            if any(c in world.OBSTACLES for c in world.straight_path(here, (0, 0))):
                return self._block("Return to centre blocked: an obstacle is on the way")
            if not self._moving():
                self._motion = (status.position, status.heading)
            self._moved = self._moved or self._pkg == "on_robot"
            duration, state, changes = behaviour.move_ms[level], RobotState.MOVING, {
                "position": Position()}
            message = "Going back to the centre"
        elif command in ("rotate", "rotate_left", "rotate_180"):
            turn = {"rotate": 1, "rotate_left": -1, "rotate_180": 2}[command]
            heading = HEADINGS[(HEADINGS.index(status.heading) + turn) % 4]
            if not self._moving():
                self._motion = (status.position, status.heading)
            duration, state, changes = behaviour.rotate_ms[level] * (2 if turn == 2 else 1), RobotState.ROTATING, {
                "heading": heading}
            message = f"Turned around to face {heading}" if turn == 2 else f"Turned to face {heading}"
        else:
            state, changes, message = EXPRESSIONS[command], {}, name
            duration = {"attention": behaviour.attention_ms,
                        "confirm": behaviour.confirm_ms}.get(command, behaviour.emotion_ms)
        self._ends_at = self._clock() + duration / 1000
        self._set(state, reason, action=command, **changes)
        return True, message

    def _return_to_depot(self, reason: str) -> tuple[bool, str]:
        """Drive back to the depot (the pickup cell) around the obstacles, one ordinary action at a time. Only while
        the package is not on the tray: a carried package is delivered first. STOP ends it at once."""
        status = self._status
        here = (status.position.x, status.position.y)
        why = None
        if self._pkg == "on_robot":
            why = f"Return to depot refused: the package is on the tray. Deliver it to house {self._destination} first."
        elif here == world.DEPOT:
            why = "Already at the depot."
        elif self._returning:
            why = "Already driving back to the depot."
        elif self._moving():
            why = "Wait until the robot has stopped moving."
        if why:
            self._note("return", False, why)
            return False, why
        plan = world.plan_route(here, status.heading, world.DEPOT, self.behaviour.grid)
        if plan is None:
            return self._block("Return to depot blocked: obstacles leave no clear route")
        self._route, self._returning = plan[1:], True
        done, message = self._apply(plan[0], reason, internal=True)
        if not done:
            self._route, self._returning = [], False
            self._note("return", False, f"Return to depot stopped: {message}")
            return False, message
        message = f"Returning to the depot ({len(plan)} actions). Show an open hand to stop."
        self._note("return", True, message)
        return True, message

    def _next_route_step(self) -> bool:
        """The previous action of the drive back has finished: begin the next one. False ends the drive."""
        command = self._route.pop(0)
        done, message = self._apply(command, "route:return_depot", internal=True)
        if not done:
            self._route, self._returning = [], False
            self._note("return", False, f"Return to depot stopped: {message}")
        return done

    def _menu(self, command: str, reason: str) -> tuple[bool, str]:
        """Choosing the house by hand. Nothing here moves the robot."""
        if self._pkg == "delivered":
            return False, "The package is already delivered. Reset the mission to play again."
        if command == "change_destination":
            self._chosen, self._preview = False, None
            message = "Choose a house: raise 1 to 4 fingers."
        elif not self._selecting():
            return False, "A house is already chosen. Thumbs down changes it."
        elif command in SELECTS:
            self._preview = SELECTS[command]
            message = f"House {self._preview}? Thumbs up to confirm."
        elif self._preview is None:
            return False, "Raise 1 to 4 fingers first, then thumbs up."
        else:
            self._destination, self._chosen, self._preview = self._preview, True, None
            message = f"Destination: house {self._destination}."
        self._note("destination", True, message)
        self._set(self._status.state, reason)
        return True, message

    def _handle(self, command: str, reason: str) -> tuple[bool, str]:
        """Pick up or deliver the package: only at the right place, only once, never while still moving."""
        pos = self._status.position
        why = None
        if self._pkg == "delivered":
            why = "The package is already delivered. Reset the mission to play again."
        elif command == "pickup" and self._pkg == "on_robot":
            why = "The package is already on the tray."
        elif command == "deliver" and self._pkg != "on_robot":
            why = "There is no package on the tray to deliver."
        elif self._moving():
            why = "Wait until the robot has stopped moving."
        elif command == "pickup" and not world.near_pickup(pos.x, pos.y):
            why = "Too far from the package. Drive into the teal pickup zone first."
        elif command == "deliver" and (pos.x, pos.y) != world.HOUSES[self._destination]:
            why = "Not at the delivery spot. Drive onto the orange cell first."
        if why:
            self._note(command, False, why)
            return False, why
        if command == "pickup":
            self._pkg, self._moved, message = "on_robot", False, "Package collected. Take it to the orange delivery spot."
        else:
            self._pkg, message = "delivered", "Package delivered."
        self._begin()
        if command == "deliver":
            self._finished_at = utcnow()
            self._elapsed = round(self._clock() - (self._began or self._clock()), 2)
        self._note(command, True, message)
        self._ends_at = self._clock() + (PICKUP_MS if command == "pickup" else DELIVER_MS) / 1000
        self._set(RobotState.ACTIVE, reason, action=command)
        return True, message
