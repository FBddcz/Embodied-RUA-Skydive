from __future__ import annotations

import threading
import time

import mujoco

from ..images import encode_png


class CameraWorker:
    """One render thread consumes only the newest copied physics state."""

    def __init__(self, width=640, height=480, fps=15):
        self.width, self.height, self.fps = width, height, fps
        self.condition = threading.Condition()
        self.pending = None
        self.latest = None
        self.error = None
        self.closed = False
        self.thread = threading.Thread(target=self._run, name="cockpit-camera", daemon=True)
        self.thread.start()

    def offer(self, session_id, frame_id, model, data):
        with self.condition:
            if not self.closed:
                self.pending = (session_id, frame_id, time.monotonic(), model, data)
                self.condition.notify()

    def snapshot(self):
        with self.condition:
            return self.latest, self.error

    def close(self):
        with self.condition:
            self.closed = True
            self.condition.notify()
        self.thread.join(timeout=5)

    def _run(self):
        renderer = model = None
        next_frame = 0.
        try:
            while True:
                with self.condition:
                    self.condition.wait_for(lambda: self.closed or self.pending is not None)
                    if self.closed:
                        return
                    delay = next_frame - time.monotonic()
                    if delay > 0:
                        self.condition.wait(timeout=delay)
                        continue
                    session_id, frame_id, captured, incoming, data = self.pending
                    self.pending = None
                try:
                    if incoming is not model:
                        if renderer is not None:
                            renderer.close()
                        renderer = None
                        model = incoming
                    if renderer is None:
                        renderer = mujoco.Renderer(model, height=self.height, width=self.width)
                    camera = mujoco.MjvCamera()
                    camera.lookat[:] = [.43, 0, .035]
                    camera.distance, camera.azimuth, camera.elevation = 1., 180., -65.
                    names = [mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_CAMERA, i) for i in range(model.ncam)]
                    libero = "agentview" in names
                    options = mujoco.MjvOption()
                    if libero:
                        # robosuite uses group 0 for collision proxies and group 1 for visual meshes.
                        options.geomgroup[0] = 0
                        options.geomgroup[1] = 1
                    views = ({"external": "back", "wrist_left": "handcam_rgb_left", "wrist_right": "handcam_rgb_right"}
                             if {"back", "handcam_rgb_left", "handcam_rgb_right"} <= set(names)
                             else {"external": "agentview", "wrist": "robot0_eye_in_hand"} if libero
                             else {"external": camera, "wrist": "wrist_camera"})
                    images = {}
                    for view, selected in views.items():
                        renderer.update_scene(data, selected, scene_option=options)
                        images[view] = encode_png(renderer.render().copy())
                    with self.condition:
                        self.latest = {"session_id": session_id, "frame_id": frame_id,
                                       "captured": captured, "images": images}
                        self.error = None
                        self.condition.notify_all()
                    next_frame = time.monotonic() + 1 / self.fps
                except Exception as exc:
                    with self.condition:
                        self.error = f"相机渲染失败，正在重试：{type(exc).__name__}: {exc}"
                        self.latest = None
                    if renderer is not None:
                        try:
                            renderer.close()
                        except Exception:
                            pass
                    renderer = model = None
                    next_frame = time.monotonic() + 1
        except Exception as exc:
            with self.condition:
                self.error = f"相机渲染失败：{type(exc).__name__}: {exc}"
        finally:
            if renderer is not None:
                renderer.close()
