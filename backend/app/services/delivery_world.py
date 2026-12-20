"""The delivery floor: where the package waits, where it goes, and what is in the way.

Cells are the robot's 5x5 grid (x right, y down, -2..2). Pure data and geometry, no state."""

from __future__ import annotations

from collections import deque

PICKUP = (-2, 2)
DEPOT = PICKUP  # where the robot returns to: the pickup cell, the start of every delivery
DELIVERY = (2, -2)
# The four numbered houses: the doorstep cell of each. Number 3 is the original delivery spot and the default.
HOUSES = {1: (-2, -2), 2: (0, -2), 3: DELIVERY, 4: (2, 2)}
DEFAULT_HOUSE = 3
PICKUP_RADIUS = 1  # "sufficiently close": the pickup cell or one of its neighbours
OBSTACLES = frozenset({(-1, -1), (1, 1), (2, -1), (-2, -1), (1, 2)})  # crates and furniture; the axes stay clear
GRID = 2


def inside(x: int, y: int, grid: int = GRID) -> bool:
    return max(abs(x), abs(y)) <= grid


def free(x: int, y: int, grid: int = GRID) -> bool:
    return inside(x, y, grid) and (x, y) not in OBSTACLES


def near_pickup(x: int, y: int) -> bool:
    return max(abs(x - PICKUP[0]), abs(y - PICKUP[1])) <= PICKUP_RADIUS


def straight_path(start: tuple[int, int], goal: tuple[int, int]) -> list[tuple[int, int]]:
    """Cells the robot drives through going x first, then y (the 'return to centre' route), excluding the start."""
    (x, y), cells = start, []
    while x != goal[0]:
        x += 1 if goal[0] > x else -1
        cells.append((x, y))
    while y != goal[1]:
        y += 1 if goal[1] > y else -1
        cells.append((x, y))
    return cells


def reachable(start: tuple[int, int], goal: tuple[int, int]) -> bool:
    seen, queue = {start}, deque([start])
    while queue:
        x, y = queue.popleft()
        if (x, y) == goal:
            return True
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in seen and free(*n):
                seen.add(n)
                queue.append(n)
    return False


def plan_route(start: tuple[int, int], heading: str, goal: tuple[int, int], grid: int = GRID) -> list[str] | None:
    """The fewest robot actions (forward, rotate, rotate_left, rotate_180) that drive from `start` facing `heading` to
    `goal` through free cells only. [] when already there, None when no clear route exists."""
    ways = ("up", "right", "down", "left")  # clockwise
    steps = {"up": (0, -1), "right": (1, 0), "down": (0, 1), "left": (-1, 0)}
    first = (start, heading)
    came: dict = {first: None}
    queue = deque([first])
    while queue:
        state = queue.popleft()
        (x, y), way = state
        if (x, y) == goal:
            actions: list[str] = []
            while came[state] is not None:
                state, action = came[state]
                actions.append(action)
            return actions[::-1]
        i = ways.index(way)
        dx, dy = steps[way]
        options = [("forward", ((x + dx, y + dy), way)), ("rotate_left", ((x, y), ways[(i - 1) % 4])),
                   ("rotate", ((x, y), ways[(i + 1) % 4])), ("rotate_180", ((x, y), ways[(i + 2) % 4]))]
        for action, nxt in options:
            if nxt not in came and free(*nxt[0], grid):
                came[nxt] = (state, action)
                queue.append(nxt)
    return None
