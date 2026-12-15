import threading
import time

import numpy as np
import pytest

from skydive_rua.cockpit.camera import CameraWorker
from types import SimpleNamespace
from skydive_rua.cockpit.session import CockpitSession, ControlError

OWNER = "scene-test-owner-12345"


def test_stopped_motion_requires_post_stop_image():
    session = CockpitSession(cameras=False, start=False)
    try:
        session.claim(session.id, OWNER)
        session.resume(session.id, OWNER, session.generation)
        frame = session.frame_id
        session.submit(session.id, OWNER, session.generation, "a", "x_pos_40", frame)
        session.tick(120)
        session.stop(session.id, OWNER)
        session.resume(session.id, OWNER, session.generation)
        with pytest.raises(ControlError, match="新画面"):
            session.submit(session.id, OWNER, session.generation, "b", "y_pos_2", frame)
    finally:
        session.close()


def test_camera_recovers_after_transient_renderer_failure(monkeypatch):
    failed = threading.Event()
    recovered = threading.Event()
    attempts = []

    class Renderer:
        def __init__(self, *args, **kwargs):
            attempts.append(1)
            if len(attempts) == 1:
                failed.set()
                raise RuntimeError("transient renderer error")
        def update_scene(self, *args, **kwargs):
            pass
        def render(self):
            recovered.set()
            return np.zeros((4, 4, 3), dtype=np.uint8)
        def close(self):
            pass

    monkeypatch.setattr("skydive_rua.cockpit.camera.mujoco.Renderer", Renderer)
    camera = CameraWorker(width=4, height=4)
    try:
        camera.offer("old", 1, SimpleNamespace(ncam=0), object())
        assert failed.wait(2)
        camera.offer("new", 2, SimpleNamespace(ncam=0), object())
        assert recovered.wait(3)
        with camera.condition:
            camera.condition.wait_for(lambda: camera.latest is not None, timeout=1)
        frame, error = camera.snapshot()
        assert camera.thread.is_alive()
        assert frame["session_id"] == "new"
        assert set(frame["images"]) == {"external", "wrist"}
        assert error is None
    finally:
        camera.close()


@pytest.mark.parametrize("backend", ["mujoco", "libero", "dexjoco"])
def test_camera_matches_backend_visual_groups(monkeypatch, backend):
    libero = backend == "libero"
    names = (["back", "handcam_rgb_left", "handcam_rgb_right"] if backend == "dexjoco"
             else ["agentview", "robot0_eye_in_hand"] if libero else [])
    calls = []

    class Renderer:
        def __init__(self, *args, **kwargs):
            pass
        def update_scene(self, data, camera, *, scene_option):
            calls.append((data, camera, scene_option.geomgroup.copy()))
        def render(self):
            return np.zeros((4, 4, 3), dtype=np.uint8)
        def close(self):
            pass

    monkeypatch.setattr("skydive_rua.cockpit.camera.mujoco.Renderer", Renderer)
    monkeypatch.setattr("skydive_rua.cockpit.camera.mujoco.mj_id2name",
                        lambda model, kind, i: names[i])
    camera = CameraWorker(width=4, height=4)
    data = object()
    try:
        camera.offer("scene", 1, SimpleNamespace(ncam=len(names)), data)
        with camera.condition:
            assert camera.condition.wait_for(lambda: camera.latest is not None, timeout=2)
        assert len(calls) == (3 if backend == "dexjoco" else 2)
        assert all(call[0] is data for call in calls)
        assert all(call[2][0] == (0 if libero else 1) for call in calls)
        assert all(call[2][1] == 1 for call in calls)
        if backend == "dexjoco":
            assert [call[1] for call in calls] == names
            assert set(camera.latest["images"]) == {"external", "wrist_left", "wrist_right"}
        elif libero:
            assert [call[1] for call in calls] == ["agentview", "robot0_eye_in_hand"]
        else:
            assert calls[1][1] == "wrist_camera"
    finally:
        camera.close()


def test_deterministic_point_commands_can_complete_pick_and_place():
    task = "transfer"
    # Oracle coordinates are confined to this executor test, not exposed by the cockpit.
    session = CockpitSession(task=task, cameras=False, start=False)
    counter = 0
    try:
        session.claim(session.id, OWNER)
        session.resume(session.id, OWNER, session.generation)

        def command(action):
            nonlocal counter
            counter += 1
            session.heartbeat(session.id, OWNER)
            result = session.submit(session.id, OWNER, session.generation, str(counter), action, session.frame_id)
            assert result["status"] == "running", result
            for _ in range(40):
                session.tick()
            assert session.status == "ready", session.snapshot()

        def go(target):
            for axis in range(3):
                for _ in range(100):
                    delta = target[axis] - session.backend.world.position[axis]
                    if abs(delta) < .0015:
                        break
                    size = 40 if abs(delta) > .035 else 10 if abs(delta) > .008 else 2
                    command(f'{"xyz"[axis]}_{"pos" if delta > 0 else "neg"}_{size}')
                else:
                    pytest.fail("Target did not converge")

        cube = session.backend.world.cube.copy()
        target = session.backend.world.target.copy()
        go([cube[0], cube[1], .22])
        go([cube[0], cube[1], cube[2] + .003])
        command("close")
        go([cube[0], cube[1], .22])
        go([target[0], target[1], .22])
        go([target[0], target[1], target[2] + .003])
        command("open")
        go([target[0], target[1], .22])
        assert session.backend.world.success()
    finally:
        session.close()
