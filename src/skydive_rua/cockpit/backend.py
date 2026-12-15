from __future__ import annotations

import copy
from typing import Protocol

import numpy as np

from ..actions import incremental_candidates
from ..physics import DT, TASKS, RobotWorld


class RobotBackend(Protocol):
    """Hardware implementations must keep connect, enable and stop semantics explicit."""

    def start_action(self, action: str) -> str: ...
    def advance(self, ticks: int) -> None: ...
    def hold(self) -> None: ...
    def state(self) -> dict: ...
    def render_input(self) -> tuple: ...
    @property
    def busy(self) -> bool: ...


class MujocoBackend:
    name = "mujoco"
    hardware = False

    def __init__(self, task="transfer", seed=0):
        self.world = RobotWorld(task, seed)
        self._motion = None
        self._forbidden = self.world.unsafe_contacts

    @property
    def busy(self):
        return self._motion is not None

    def start_action(self, action):
        world = self.world
        options = {c.id: c for c in incremental_candidates({"tcp": world.position})}
        if action not in options:
            raise ValueError("未知动作")
        selected = options[action]
        if not selected.admitted:
            raise ValueError("目标超出仿真工作区，请反向移动或减小步长")
        q, error = world.solve_ik(selected.target)
        if error > .004:
            raise ValueError("目标不可达，请换方向或减小步长")
        # This checks the existing simulator's table/barrier contacts, not general collision freedom.
        shadow = world.clone()
        before = shadow.unsafe_contacts
        for _ in shadow.motion(selected.target, selected.gripper, selected.seconds, emit=False):
            if shadow.unsafe_contacts > before:
                raise ValueError("预演检测到机械臂与台面或障碍接触，动作已拒绝")
        if selected.gripper is not None:
            world.closed = selected.gripper == "close"
            world.data.ctrl[7] = 0 if world.closed else 255
        self._motion = {"start": world.data.ctrl[:7].copy(), "target": q,
                        "tick": 0, "count": max(1, int(selected.seconds / DT))}
        return selected.label

    def advance(self, ticks):
        for _ in range(ticks):
            motion = self._motion
            if motion is not None:
                motion["tick"] += 1
                t = min(1., motion["tick"] / (motion["count"] * .75))
                blend = t ** 3 * (10 - 15 * t + 6 * t * t)
                self.world.data.ctrl[:7] = motion["start"] + (motion["target"] - motion["start"]) * blend
                if motion["tick"] >= motion["count"]:
                    self._motion = None
            self.world.tick()
            if self.world.unsafe_contacts > self._forbidden:
                self.hold()
                raise RuntimeError("执行中检测到台面或障碍接触；已停止，请重置场景")

    def hold(self):
        self._motion = None
        world = self.world
        world.data.ctrl[:7] = world.data.qpos[world.arm_q]
        address = world.model.jnt_qposadr[world.model.joint("finger_joint1").id]
        world.data.ctrl[7] = np.clip(world.data.qpos[address] / .04 * 255, 0, 255)

    def state(self):
        world = self.world
        fingers, _, _ = world.contacts()
        width = sum(float(world.data.qpos[world.model.jnt_qposadr[world.model.joint(name).id]])
                    for name in ("finger_joint1", "finger_joint2"))
        return {"tcp_m": world.position.round(5).tolist(),
                "gripper_command": "close" if world.closed else "open",
                "gripper_width_mm": round(width * 1000, 1),
                "finger_contacts": sorted(fingers),
                "sim_seconds": round(float(world.data.time) - world.start_time, 3),
                "success": world.success()}

    def render_input(self):
        return self.world.model, copy.copy(self.world.data)


def capabilities():
    return {"backend": "mujoco", "hardware": False, "robot": "Franka Panda",
            "coordinate_frame": "world", "orientation": "fixed_downward",
            "step_sizes_mm": [2, 10, 40],
            "tasks": {key: {"name": value["name"], "goal": value["goal"]} for key, value in TASKS.items()},
            "actions": [c.id for c in incremental_candidates({"tcp": [.38, -.08, .22]})]}
