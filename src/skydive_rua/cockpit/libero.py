"""LIBERO runs only in its isolated environment; no model API or benchmark policy."""
from __future__ import annotations

import copy
from pathlib import Path
import numpy as np

from .tasks import LIBERO_TASKS


class LiberoBackend:
    name = "libero"
    hardware = False
    period = .05
    _verified_roots = set()

    def __init__(self, task, seed, root):
        if task not in LIBERO_TASKS:
            raise ValueError("未知 LIBERO 场景")
        self.prepare(root)
        from libero.libero import benchmark
        from libero.libero.envs.env_wrapper import ControlEnv
        from robosuite.utils import transform_utils as transforms
        self.transforms = transforms
        self.task, self.seed = task, seed
        spec = LIBERO_TASKS[task]
        suite = benchmark.get_benchmark_dict()[spec["suite"]](task_order_index=0)
        selected = suite.get_task(spec["task_id"])
        self.language = selected.language
        self.env = ControlEnv(bddl_file_name=suite.get_task_bddl_file_path(spec["task_id"]),
            use_camera_obs=False, has_offscreen_renderer=False, has_renderer=False,
            controller="OSC_POSE", control_freq=20, horizon=1_000_000, ignore_done=True,
            initialization_noise=None)
        self.env.seed(seed)
        self.env.reset()
        states = suite.get_task_init_states(spec["task_id"])
        self.init_index = seed % len(states)
        self.env.set_init_state(np.asarray(states[self.init_index], dtype=float))
        self.robot = self.env.robots[0]
        self.controller = self.robot.controller
        self.controller.use_delta = False
        self._remaining = 0
        self._motion = None
        self._gripper_command = "hold"
        self.sim_seconds = 0.
        self.hold()
        for _ in range(10):
            self.advance(1)
        self.sim_seconds = 0.
        self._success = bool(self.env.check_success())

    @classmethod
    def prepare(cls, root):
        from ..libero_bootstrap import bootstrap
        root = str(Path(root).resolve())
        if root not in cls._verified_roots:
            bootstrap(root, Path(root).parent / "cockpit-libero-config")
            cls._verified_roots.add(root)

    @property
    def busy(self):
        return self._remaining > 0

    def _pose(self):
        self.controller.update(force=True)
        return self.controller.ee_pos.copy(), self.controller.ee_ori_mat.copy()

    def start_action(self, action):
        pos, ori = self._pose()
        target = pos.copy()
        rotation = np.zeros(3)
        gripper_target = None
        if action in {"open", "close", "hold"}:
            if action != "hold":
                gripper_target = np.array([1., -1.]) if action == "open" else np.array([-1., 1.])
            label = {"open": "张开夹爪", "close": "闭合夹爪", "hold": "保持"}[action]
        else:
            parts = action.split("_")
            if len(parts) != 3 or parts[1] not in {"pos", "neg"}:
                raise ValueError("未知动作")
            axis, direction, amount = parts
            if axis in "xyz" and len(axis) == 1 and amount in {"2", "10", "40"}:
                target["xyz".index(axis)] += (1 if direction == "pos" else -1) * int(amount) / 1000
                label = f"{axis.upper()} {'+' if direction == 'pos' else '-'}{amount} mm"
            elif axis in {"rx", "ry", "rz"} and amount == "5":
                rotation["xyz".index(axis[1])] = (1 if direction == "pos" else -1) * np.deg2rad(5)
                label = f"{axis.upper()} {'+' if direction == 'pos' else '-'}5°"
            else:
                raise ValueError("未知动作")
        # A broad workspace guard is not collision avoidance; contacts remain part of the task.
        # Shift both Z limits by the living-room table's height relative to the 0.90 m kitchen table.
        workspace = self.env.env
        dz = workspace.workspace_offset[2] - .90 if workspace.workspace_name == "living_room_table" else 0.
        if np.any(target < [-.6, -.65, .72 + dz]) or np.any(target > [.65, .65, 1.65 + dz]):
            raise ValueError("目标超出 LIBERO 操作空间")
        if gripper_target is not None:
            self.robot.gripper.current_action = gripper_target
            self._gripper_command = action
        self._motion = (pos, ori, target, rotation)
        self._remaining = 10
        return label

    def advance(self, ticks):
        if self._remaining:
            pos, ori, target, rotation = self._motion
            fraction = (11 - self._remaining) / 10
            self._target_pos = pos + (target - pos) * fraction
            self._target_ori = self.transforms.quat2mat(self.transforms.axisangle2quat(rotation * fraction)) @ ori
        axis_angle = self.transforms.quat2axisangle(self.transforms.mat2quat(self._target_ori))
        action = np.r_[self._target_pos, axis_angle, 0.]
        self.env.step(action)
        self.sim_seconds += self.period
        self._success = bool(self.env.check_success())
        if not np.isfinite(self.env.sim.data.qpos).all():
            raise RuntimeError("仿真状态异常")
        if self._remaining:
            self._remaining -= 1
            if not self._remaining:
                # Do not keep pushing an unreachable target after the bounded action ends.
                self._target_pos, self._target_ori = self._pose()
                self._motion = None

    def hold(self):
        self._remaining = 0
        self._motion = None
        self._gripper_command = "hold"
        self._target_pos, self._target_ori = self._pose()
        gripper = self.robot.gripper
        ranges = self.env.sim.model.actuator_ctrlrange[self.robot._ref_joint_gripper_actuator_indexes]
        measured = self.env.sim.data.qpos[self.robot._ref_gripper_joint_pos_indexes]
        if len(measured) == len(ranges):
            gripper.current_action = np.clip(2 * (measured - ranges[:, 0]) / (ranges[:, 1] - ranges[:, 0]) - 1, -1, 1)

    def state(self):
        pos, _ = self._pose()
        fingers = self.env.sim.data.qpos[self.robot._ref_gripper_joint_pos_indexes]
        return {"tcp_m": pos.round(5).tolist(), "gripper_command": self._gripper_command,
                "gripper_width_mm": round(float(np.abs(fingers).sum()) * 1000, 1),
                "finger_contacts": [], "contacts_available": False,
                "sim_seconds": round(self.sim_seconds, 3), "success": self._success}

    def render_input(self):
        return self.env.sim.model._model, copy.copy(self.env.sim.data._data)

    def close(self):
        self.env.close()

    def capabilities(self):
        return {"backend": "libero", "hardware": False, "robot": "Franka Panda / LIBERO",
                "coordinate_frame": "world", "orientation": "world_axis_angle",
                "step_sizes_mm": [2, 10, 40], "rotation_step_deg": 5,
                "tasks": {key: {"name": value["name"], "goal": value["goal"]} for key, value in LIBERO_TASKS.items()},
                "official_task": self.language, "init_index": self.init_index,
                "actions": [f"{axis}_{sign}_{size}" for axis in "xyz" for sign in ("pos", "neg") for size in (2, 10, 40)]
                           + [f"r{axis}_{sign}_5" for axis in "xyz" for sign in ("pos", "neg")]
                           + ["open", "close", "hold"]}
