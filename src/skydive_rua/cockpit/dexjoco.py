"""Interactive Panda-Allegro control, loaded only inside the isolated DexJoCo runtime."""
from __future__ import annotations

import copy
import hashlib
import importlib
import json
from pathlib import Path
import sys

import numpy as np

from .dexjoco_tasks import DEXJOCO_REVISION, DEXJOCO_TASKS, FINGERS, HAND_JOINTS


class DexjocoBackend:
    name = "dexjoco"
    hardware = False
    period = .02
    sides = ("right", "left")
    _verified_roots = set()

    @classmethod
    def prepare(cls, root):
        root = Path(root).resolve()
        if str(root) in cls._verified_roots:
            return
        manifest = json.loads((root / ".dexjoco-source.json").read_text())
        if manifest.get("revision") != DEXJOCO_REVISION or manifest.get("status") != "ready" or not manifest.get("files"):
            raise ValueError("DexJoCo 版本不匹配，请重新运行 scripts/setup_dexjoco.py")
        for item in manifest["files"]:
            path = (root / item["path"]).resolve()
            path.relative_to(root)
            data = path.read_bytes()
            digest = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if digest != item["sha"]:
                raise ValueError("DexJoCo 源码/资产校验失败：" + item["path"])
        source = root / "dexjoco1/src"
        if not (source / "dexjoco/envs/bimanual_microwave_cook.py").is_file():
            raise ValueError("缺少 DexJoCo 环境源码")
        sys.path.insert(0, str(source))
        cls._verified_roots.add(str(root))

    def __init__(self, task, seed, root):
        if task not in DEXJOCO_TASKS:
            raise ValueError("未知 DexJoCo 场景")
        self.prepare(root)
        from scipy.spatial.transform import Rotation
        self.rotation = Rotation
        spec = DEXJOCO_TASKS[task]
        module = importlib.import_module("dexjoco.envs." + spec["module"])
        self.env = getattr(module, spec["class"])(render_mode="none", action_format="quaternion", seed=seed)
        self.task, self.seed = task, seed
        try:
            self.env.reset(seed=seed)
            self.env.model.vis.global_.offwidth = max(640, self.env.model.vis.global_.offwidth)
            self.env.model.vis.global_.offheight = max(480, self.env.model.vis.global_.offheight)
            self._maps = {}
            self._limits = {}
            for side_index, side in enumerate(self.sides):
                raw_names = [self.env.model.joint(int(j)).name
                             for j in self.env.finger_joint_ids[side_index * 16:(side_index + 1) * 16]]
                mapping = np.array([raw_names.index(f"{prefix}j{j}_{side}")
                                    for _, _, prefix in FINGERS for j in range(4)])
                self._maps[side] = mapping
                actuator_ids = self.env.finger_actuator_ids[side_index * 16:(side_index + 1) * 16]
                self._limits[side] = self.env.model.actuator_ctrlrange[actuator_ids][mapping].copy()
            self._remaining = 0
            self._motion = None
            self._success = False
            self._time_limit_reached = False
            self._terminal_failure = False
            self.sim_seconds = 0.
            self._hand_commands = {side: "hold" for side in self.sides}
            self.hold()
        except Exception:
            self.env.close()
            raise

    @property
    def busy(self):
        return self._remaining > 0

    def _measured(self, side):
        index = self.sides.index(side)
        fingers = self.env.data.qpos[self.env.finger_qpos_ids[index * 16:(index + 1) * 16]][self._maps[side]]
        return np.r_[self.env.data.sensor(f"franka/flange_pos_{side}").data,
                     self.env.data.sensor(f"franka/flange_quat_{side}").data, fingers]

    def _preset(self, side, closed):
        # Fixed joint targets are hand shapes, not object-aware grasp skills.
        values = np.array(([0., .7, .9, .7] * 3 + [1., .5, .5, .5]) if closed
                          else ([0.] * 12 + [.263, 0., 0., 0.]))
        limits = self._limits[side]
        return np.clip(values, limits[:, 0], limits[:, 1])

    def start_action(self, action):
        if self.busy:
            raise ValueError("上一个动作尚未完成")
        if self._terminal_failure:
            raise ValueError("原环境已判定失败，请导出后重置")
        side, separator, operation = action.partition("_")
        if not separator or side not in self.sides:
            raise ValueError("动作必须明确选择左手或右手")
        start = self._targets[side].copy()
        start[:7] = self._measured(side)[:7]
        target = start.copy()
        rotation = np.zeros(3)
        hand_command = None
        parts = operation.split("_")
        if len(parts) == 3 and parts[0] in {"x", "y", "z", "rx", "ry", "rz"} and parts[1] in {"pos", "neg"}:
            axis, sign, amount = parts
            direction = 1 if sign == "pos" else -1
            if axis in {"x", "y", "z"} and amount in {"2", "10", "40"}:
                target["xyz".index(axis)] += direction * int(amount) / 1000
                label = f"{axis.upper()} {direction * int(amount):+} mm"
            elif axis in {"rx", "ry", "rz"} and amount == "5":
                rotation["xyz".index(axis[1])] = direction * np.deg2rad(5)
                label = f"{axis.upper()} {direction * 5:+}°"
            else:
                raise ValueError("不支持的点动幅度")
        elif operation in {"hand_open", "hand_close"}:
            target[7:] = self._preset(side, operation == "hand_close")
            hand_command = operation
            label = "预设手型：" + ("张开" if operation == "hand_open" else "收拢")
        elif len(parts) == 2 and parts[0] in {f[0] for f in FINGERS} and parts[1] in {"pos", "neg"}:
            finger = [f[0] for f in FINGERS].index(parts[0])
            direction = 1 if parts[1] == "pos" else -1
            indices = np.arange(finger * 4 + 1, finger * 4 + 4)
            target[7 + indices] += direction * np.deg2rad(5)
            hand_command = operation
            label = FINGERS[finger][1] + ("屈曲 +5°" if direction > 0 else "伸展 −5°")
        elif len(parts) == 3 and parts[0] == "joint" and parts[1].isdigit() and parts[2] in {"pos", "neg"}:
            joint = int(parts[1])
            if not 0 <= joint < 16:
                raise ValueError("手指关节编号必须在0至15之间")
            target[7 + joint] += (1 if parts[2] == "pos" else -1) * np.deg2rad(5)
            hand_command = operation
            label = HAND_JOINTS[joint]["name"] + (" +5°" if parts[2] == "pos" else " −5°")
        else:
            raise ValueError("未知灵巧手动作")
        limits = self._limits[side]
        if np.any(target[7:] < limits[:, 0] - 1e-6) or np.any(target[7:] > limits[:, 1] + 1e-6):
            raise ValueError("手指目标超过关节范围，请反向调整")
        offset = self.sides.index(side) * 23
        if (np.any(target[:3] < self.env.action_space.low[offset:offset + 3])
                or np.any(target[:3] > self.env.action_space.high[offset:offset + 3])):
            raise ValueError("末端目标超出原环境工作空间")
        self._motion = (side, start, target, rotation)
        self._remaining = 25
        if hand_command:
            self._hand_commands[side] = hand_command
        return ("右手 " if side == "right" else "左手 ") + label

    def _action(self):
        blocks = []
        for side in self.sides:
            value = self._targets[side]
            raw_fingers = np.empty(16)
            raw_fingers[self._maps[side]] = value[7:]
            blocks.append(np.r_[value[:7], raw_fingers])
        return np.concatenate(blocks)

    def advance(self, ticks):
        if self._remaining:
            side, start, target, rotation = self._motion
            fraction = (26 - self._remaining) / 25
            current = start + (target - start) * fraction
            orientation = self.rotation.from_rotvec(rotation * fraction) * self.rotation.from_quat(start[3:7], scalar_first=True)
            current[3:7] = orientation.as_quat(scalar_first=True)
            self._targets[side] = current
        _, _, terminated, truncated, info = self.env.step(self._action())
        self.sim_seconds = float(self.env.data.time)
        self._success = self._success or bool(info.get("is_success", False))
        # Wall-clock exploration outlives benchmark horizons; report truncation, never auto-reset.
        self._time_limit_reached = self._time_limit_reached or bool(truncated)
        if not np.isfinite(self.env.data.qpos).all() or not np.isfinite(self.env.data.qvel).all():
            raise RuntimeError("DexJoCo 仿真状态异常")
        if terminated and not info.get("is_success", False):
            self._terminal_failure = True
            raise RuntimeError("DexJoCo 原环境判定任务失败；请导出后重置")
        if self._remaining:
            self._remaining -= 1
            if not self._remaining:
                side = self._motion[0]
                self._targets[side][:7] = self._measured(side)[:7]
                self._motion = None

    def hold(self):
        self._remaining = 0
        self._motion = None
        self._targets = {}
        for side in self.sides:
            measured = self._measured(side)
            measured[7:] = np.clip(measured[7:], self._limits[side][:, 0], self._limits[side][:, 1])
            self._targets[side] = measured
            self._hand_commands[side] = "hold"

    def state(self):
        arms = {}
        for side in self.sides:
            measured = self._measured(side)
            arms[side] = {"tcp_m": measured[:3].round(5).tolist(),
                          "quaternion_wxyz": measured[3:7].round(6).tolist(),
                          "hand_joints_deg": np.rad2deg(measured[7:]).round(1).tolist(),
                          "hand_targets_deg": np.rad2deg(self._targets[side][7:]).round(1).tolist(),
                          "hand_command": self._hand_commands[side]}
        return {"arms": arms, "tcp_m": arms["right"]["tcp_m"], "gripper_width_mm": None,
                "contacts_available": False, "finger_contacts": [],
                "sim_seconds": round(self.sim_seconds, 3), "success": self._success,
                "benchmark_time_limit_reached": self._time_limit_reached,
                "terminal_failure": self._terminal_failure}

    def render_input(self):
        return self.env.model, copy.copy(self.env.data)

    def capabilities(self):
        operations = ([f"{axis}_{sign}_{size}" for axis in "xyz" for sign in ("pos", "neg") for size in (2, 10, 40)]
                      + [f"r{axis}_{sign}_5" for axis in "xyz" for sign in ("pos", "neg")]
                      + [f"{name}_{sign}" for name, _, _ in FINGERS for sign in ("pos", "neg")]
                      + [f"joint_{i}_{sign}" for i in range(16) for sign in ("pos", "neg")]
                      + ["hand_open", "hand_close"])
        return {"backend": self.name, "hardware": False, "robot": "双 Panda + Allegro 四指手",
                "coordinate_frame": "world", "orientation": "world_axis_angle",
                "position_reference": "arm_attachment_site", "step_sizes_mm": [2, 10, 40],
                "rotation_step_deg": 5, "arms": ["left", "right"], "default_arm": "right",
                "hand_joints": HAND_JOINTS, "finger_step_deg": 5,
                "cameras": {"external": "外部相机", "wrist_left": "左腕相机", "wrist_right": "右腕相机"},
                "tasks": {key: {"name": value["name"], "goal": value["goal"]} for key, value in DEXJOCO_TASKS.items()},
                "official_task": self.env.task_description, "source_revision": DEXJOCO_REVISION,
                "evaluation_mode": "interactive_exploration", "benchmark_horizon_enforced": False,
                "actions": [f"{side}_{operation}" for side in self.sides for operation in operations]}

    def close(self):
        self.env.close()
