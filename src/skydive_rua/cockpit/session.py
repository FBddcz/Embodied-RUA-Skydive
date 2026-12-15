from __future__ import annotations

import copy
import threading
import time
import uuid
from collections import OrderedDict, deque

from .backend import MujocoBackend, capabilities
from .camera import CameraWorker


class ControlError(ValueError):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


class CockpitSession:
    """A separate world and control owner, with no policy or saved credential access."""

    def __init__(self, task="transfer", seed=0, *, cameras=True, start=True, backend_factory=MujocoBackend):
        self.lock = threading.RLock()
        self.closed = threading.Event()
        self.backend_factory = backend_factory
        self.camera = CameraWorker() if cameras else None
        self._require_camera = cameras
        self._worker = None
        try:
            self._init_world(task, seed)
        except Exception:
            if self.camera:
                self.camera.close()
            raise
        if start:
            self._worker = threading.Thread(target=self._run, name="cockpit-physics", daemon=True)
            self._worker.start()

    def _init_world(self, task, seed):
        self.backend = self.backend_factory(task, seed)
        self.id = uuid.uuid4().hex
        self.task, self.seed = task, seed
        self.generation = 0
        self.started = time.monotonic()
        self.status = "stopped"
        self.message = "仿真已就绪；请取得控制权并开始操控"
        self.owner = None
        self.last_heartbeat = 0.
        self.frame_id = 0
        self.observation_floor = 0
        self.frame_times = OrderedDict()
        self.commands = OrderedDict()
        self.active = None
        self.events = deque(maxlen=2000)
        self.event_count = 0
        self.success_seen = False
        self._publish()

    def _event(self, kind, **fields):
        self.event_count += 1
        self.events.append({"index": self.event_count, "event": kind,
                            "wall_seconds": round(time.monotonic() - self.started, 4), **fields})

    def _check(self, session_id, owner=None, generation=None):
        if session_id != self.id:
            raise ControlError("场景已更新，请刷新状态；旧指令不会执行")
        if owner is not None and (not self.owner or owner != self.owner):
            raise ControlError("当前页面没有控制权", 403)
        if generation is not None and generation != self.generation:
            raise ControlError("控制状态已改变；旧指令不会执行")

    def claim(self, session_id, owner):
        with self.lock:
            self._check(session_id)
            if self.owner and self.owner != owner:
                if time.monotonic() - self.last_heartbeat < 2:
                    raise ControlError("另一个页面正在操控；请先在该页面释放控制权")
                self._stop("原控制页面已失联")
            self.owner = owner
            self.last_heartbeat = time.monotonic()
            self._event("control_claimed")
            return self.snapshot()

    def heartbeat(self, session_id, owner):
        with self.lock:
            self._check(session_id, owner)
            self.last_heartbeat = time.monotonic()
            return {"ok": True}

    def resume(self, session_id, owner, generation):
        with self.lock:
            self._check(session_id, owner, generation)
            if self.status == "fault":
                raise ControlError("故障未解除，请重置仿真")
            if self.status == "busy":
                raise ControlError("动作正在执行")
            if self._require_camera and not self._camera_fresh():
                raise ControlError("双相机尚未就绪或画面过期，不能开始")
            self.last_heartbeat = time.monotonic()
            self.status, self.message = "ready", "可操控；每次点击执行一个有限动作"
            self._event("resumed")
            return self.snapshot()

    def _camera_fresh(self):
        if not self.camera:
            return False
        frame, error = self.camera.snapshot()
        return (not error and frame is not None and frame["session_id"] == self.id
                and time.monotonic() - frame["captured"] < 1.5)

    def submit(self, session_id, owner, generation, command_id, action, frame_id):
        with self.lock:
            self._check(session_id, owner, generation)
            if command_id in self.commands:
                previous = self.commands[command_id]
                if previous["action"] != action:
                    raise ControlError("同一命令编号不能用于不同动作")
                return copy.deepcopy(previous)
            if len(self.commands) >= 2000:
                raise ControlError("已达到本轮2000条命令上限，请导出并重置")
            if self.status != "ready":
                raise ControlError("机械臂忙碌或已停止；不会排队执行点击")
            if time.monotonic() - self.last_heartbeat > 2:
                self._stop("控制心跳过期")
                raise ControlError(self.message)
            captured = self.frame_times.get(frame_id)
            if captured is None or time.monotonic() - captured > 1.5:
                raise ControlError("显示画面过旧，请等待双相机刷新")
            if frame_id < self.observation_floor:
                raise ControlError("请等待上一次动作完成后的新画面")
            if self._require_camera and not self._camera_fresh():
                self._stop("相机不可用，已停止")
                raise ControlError(self.message)
            record = {"command_id": command_id, "action": action, "frame_id": frame_id,
                      "generation": generation, "submitted_wall_seconds": round(time.monotonic() - self.started, 4)}
            try:
                label = self.backend.start_action(action)
            except ValueError as exc:
                record.update(status="rejected", message=str(exc))
            else:
                record.update(status="running", message=label)
                self.active = command_id
                self.status, self.message = "busy", f"执行中：{label}"
            self.commands[command_id] = record
            # Stop at the session limit instead of evicting IDs and allowing an old command to replay.
            if len(self.commands) >= 2000:
                self._stop("已达到本轮2000条命令上限，请导出并重置")
            self._event("command", **record)
            return copy.deepcopy(record)

    def _stop(self, message):
        self.backend.hold()
        self.observation_floor = self.frame_id + 1
        if self.active:
            record = self.commands[self.active]
            record.update(status="cancelled", message=message,
                          finished_wall_seconds=round(time.monotonic() - self.started, 4))
            self._event("cancelled", command_id=self.active)
            self.active = None
        self.generation += 1
        if self.status != "fault":
            self.status = "stopped"
        self.message = message
        self._event("stopped", message=message)

    def stop(self, session_id, owner):
        with self.lock:
            self._check(session_id, owner)
            self._stop("已停止运动；夹爪保持当前位置，物理仍在运行")
            return self.snapshot()

    def release(self, session_id, owner):
        with self.lock:
            self._check(session_id, owner)
            self._stop("已释放控制权")
            self.owner = None
            return self.snapshot()

    def reset(self, session_id, owner, task, seed):
        with self.lock:
            self._check(session_id, owner)
            available = self.backend.capabilities() if hasattr(self.backend, "capabilities") else capabilities()
            if task not in available["tasks"]:
                raise ControlError("当前后端不支持这个任务", 422)
            self._stop("重置仿真")
            old_backend = self.backend
            self._init_world(task, seed)
            if hasattr(old_backend, "close"):
                old_backend.close()
            self.owner = owner
            self.last_heartbeat = time.monotonic()
            self._event("reset", task=task, seed=seed)
            return self.snapshot()

    def _publish(self):
        self.frame_id += 1
        self.frame_times[self.frame_id] = time.monotonic()
        while len(self.frame_times) > 100:
            self.frame_times.popitem(last=False)
        if self.camera:
            model, data = self.backend.render_input()
            self.camera.offer(self.id, self.frame_id, model, data)

    def tick(self, ticks=10):
        with self.lock:
            if self.owner and time.monotonic() - self.last_heartbeat > 2:
                self._stop("控制页面失联，已停止并释放控制权")
                self.owner = None
            if self.status in {"ready", "busy"} and self._require_camera and not self._camera_fresh():
                self._stop("相机画面过期，已停止")
            if self.status == "fault":
                self._publish()
                return
            try:
                self.backend.advance(ticks)
                if self.active and not self.backend.busy:
                    record = self.commands[self.active]
                    record.update(status="completed", finished_wall_seconds=round(time.monotonic() - self.started, 4))
                    self._event("completed", command_id=self.active)
                    self.active = None
                    self.observation_floor = self.frame_id + 1
                    self.status, self.message = "ready", "动作完成；观察画面后再选择下一步"
                if self.backend.state()["success"] and not self.success_seen:
                    self.success_seen = True
                    self._event("success", source="simulator_evaluator")
            except Exception as exc:
                self._stop(str(exc))
                self.status = "fault"
            self._publish()

    def _run(self):
        deadline = time.monotonic()
        while not self.closed.is_set():
            self.tick()
            deadline += getattr(self.backend, "period", .02)
            # Do not replay a backlog of physics ticks after a slow frame or IK solve.
            if deadline < time.monotonic() - .1:
                deadline = time.monotonic()
            self.closed.wait(max(0, deadline - time.monotonic()))

    def snapshot(self):
        with self.lock:
            frame, error = self.camera.snapshot() if self.camera else (None, None)
            valid = frame is not None and frame["session_id"] == self.id
            last = next(reversed(self.commands.values()), None) if self.commands else None
            return {"session_id": self.id, "generation": self.generation, "task": self.task, "seed": self.seed,
                    "status": self.status, "message": self.message, "control_claimed": self.owner is not None,
                    "state": self.backend.state(), "last_command": copy.deepcopy(last),
                    "wall_seconds": round(time.monotonic() - self.started, 3),
                    "camera": {"ready": bool(valid and not error), "frame_id": frame["frame_id"] if valid else None,
                               "min_frame_id": self.observation_floor,
                               "age_ms": round((time.monotonic() - frame["captured"]) * 1000) if valid else None,
                               "error": error}, "capabilities": self.backend.capabilities() if hasattr(self.backend, "capabilities") else capabilities()}

    def export(self):
        with self.lock:
            return {"format": "skydive-rua-session-v1", "source": "external_computer_use_or_human",
                    "backend": self.backend.name, "hardware": False, "task": self.task, "seed": self.seed,
                    "session_id": self.id, "success_observed": self.success_seen,
                    "state": self.snapshot(), "commands": copy.deepcopy(list(self.commands.values())),
                    "events": list(self.events), "events_truncated": self.event_count > len(self.events),
                    "model_calls_observable": False, "model_latency_ms": None,
                    "note": "只记录页面与执行器事件；无法观测外部 Skydive 的推理、token 或费用。"}

    def close(self):
        self.closed.set()
        if self._worker:
            self._worker.join(timeout=5)
        if self.camera:
            self.camera.close()
        if hasattr(self.backend, "close"):
            self.backend.close()
