from dataclasses import dataclass

import numpy as np


@dataclass
class MotorAction:
    id: str
    label: str
    target: list[float]
    gripper: str | None
    seconds: float
    admitted: bool = True


def incremental_candidates(observation):
    point = np.asarray(observation["tcp"], dtype=float)
    if point.shape != (3,) or not np.isfinite(point).all():
        raise ValueError("TCP must contain three finite coordinates")
    result = []
    for axis, name in enumerate("xyz"):
        for sign, direction in ((1, "pos"), (-1, "neg")):
            for millimetres in (40, 10, 2):
                target = point.copy()
                target[axis] += sign * millimetres / 1000
                result.append(MotorAction(
                    f"{name}_{direction}_{millimetres}",
                    f"{name.upper()} {sign * millimetres:+} mm",
                    target.tolist(), None, .45))
    result.extend([
        MotorAction("open", "张开夹爪", point.tolist(), "open", .65),
        MotorAction("close", "闭合夹爪", point.tolist(), "close", .65),
        MotorAction("hold", "保持当前位姿", point.tolist(), None, .3),
    ])
    for action in result:
        target = np.asarray(action.target)
        action.admitted = bool(np.all(target >= [.20, -.32, .020]) and np.all(target <= [.65, .34, .42]))
    return result
