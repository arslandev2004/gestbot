import numpy as np
import pytest

from app.services.pointing import pointing


class Hand:
    def __init__(self, degrees=0.0, open_others=False):
        """A right-angle hand: wrist at the middle, index finger at `degrees` in the image (0 = image right)."""
        points = np.full((21, 3), 0.5)
        way = np.array([np.cos(np.radians(degrees)), np.sin(np.radians(degrees))])
        wrist = np.array([0.5, 0.5])
        points[0, :2] = wrist
        for i, joint in enumerate((5, 6, 7, 8)):
            points[joint, :2] = wrist + way * (0.1 + 0.04 * i)
        for mcp in (9, 13, 17):
            reach = (0.1, 0.14, 0.18, 0.22) if open_others else (0.1, 0.12, 0.09, 0.07)
            for i, distance in enumerate(reach):
                points[mcp + i, :2] = wrist + way * distance
        self.landmarks = points


@pytest.mark.parametrize("degrees, label", [
    (180, "point_right"), (160, "point_right"), (0, "point_left"), (-25, "point_left"),
    (-90, "point_up"), (-70, "point_up"), (90, "point_down"), (110, "point_down"),
])
def test_points_are_read_from_the_persons_side(degrees, label):
    assert pointing(Hand(degrees), 640, 640)[0] == label


@pytest.mark.parametrize("hand", [Hand(-45), Hand(45), Hand(135), Hand(-135), Hand(0, open_others=True), object()])
def test_other_hands_are_not_a_point(hand):
    assert pointing(hand, 640, 640) is None
