import hashlib
import json
from types import SimpleNamespace

import mujoco
import numpy as np
import pytest

from skydive_rua.cockpit.dexjoco import DexjocoBackend
from skydive_rua.cockpit.dexjoco_tasks import DEXJOCO_REVISION


@pytest.mark.parametrize("problem", ["version", "downloading", "corrupt", "traversal"])
def test_source_verification_rejects_invalid_installation(tmp_path, problem):
    path = tmp_path / "file.py"
    path.write_bytes(b"pass\n")
    digest = hashlib.sha1(b"blob 5\0pass\n").hexdigest()
    manifest = {"revision": DEXJOCO_REVISION, "status": "ready", "files": [{"path": "file.py", "sha": digest}]}
    if problem == "version":
        manifest["revision"] = "0" * 40
    elif problem == "downloading":
        manifest["status"] = "downloading"
    elif problem == "corrupt":
        path.write_bytes(b"changed\n")
    else:
        manifest["files"][0]["path"] = "../file.py"
    (tmp_path / ".dexjoco-source.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        DexjocoBackend.prepare(tmp_path)
    assert str(tmp_path) not in DexjocoBackend._verified_roots


class Rotation:
    def __init__(self, q):
        self.q = np.asarray(q, dtype=float)

    @classmethod
    def from_quat(cls, q, scalar_first=True):
        return cls(q)

    @classmethod
    def from_rotvec(cls, vector):
        angle = np.linalg.norm(vector)
        return cls(np.r_[np.cos(angle / 2), np.asarray(vector) * (np.sin(angle / 2) / angle if angle else 0)])

    def __mul__(self, other):
        q = np.empty(4)
        mujoco.mju_mulQuat(q, self.q, other.q)
        return Rotation(q)

    def as_quat(self, scalar_first=True):
        return self.q.copy()


def fake_backend():
    backend = object.__new__(DexjocoBackend)
    backend.rotation = Rotation
    backend.task, backend.seed = "microwave", 0
    backend._maps = {"right": np.arange(16), "left": np.r_[8:12, 4:8, 0:4, 12:16]}
    backend._limits = {side: np.tile([-.5, 2.], (16, 1)) for side in backend.sides}
    measured = {side: np.r_[[-.3, .2 if side == "left" else -.2, 1.4], [1, 0, 0, 0], np.zeros(16)] for side in backend.sides}
    backend._measured = lambda side: measured[side].copy()
    backend._hand_commands = {side: "hold" for side in backend.sides}
    backend._terminal_failure = backend._success = backend._time_limit_reached = False
    backend.sim_seconds = 0.
    backend.actions = []
    backend.terminal = (False, False, {"is_success": False})
    backend.env = SimpleNamespace(
        task_description="Open the microwave", close=lambda: None,
        action_space=SimpleNamespace(low=np.full(46, -2.), high=np.full(46, 2.)),
        data=SimpleNamespace(time=0., qpos=np.zeros(46), qvel=np.zeros(46)),
    )

    def step(action):
        backend.actions.append(action.copy())
        for i, side in enumerate(backend.sides):
            block = action[i * 23:(i + 1) * 23]
            measured[side][:7] = block[:7]
            measured[side][7:] = block[7:][backend._maps[side]]
        backend.env.data.time += .02
        return {}, 0, *backend.terminal
    backend.env.step = step
    backend.hold()
    return backend


def finish(backend):
    for _ in range(25):
        backend.advance(10)
    assert not backend.busy


def test_dexjoco_movement_changes_only_selected_arm_and_is_bounded():
    backend = fake_backend()
    left = backend._targets["left"].copy()
    before = backend._targets["right"].copy()
    backend.start_action("right_z_pos_10")
    finish(backend)
    assert backend._targets["right"][2] == pytest.approx(before[2] + .01)
    np.testing.assert_allclose(backend._targets["left"], left)
    for _ in range(5):
        backend.advance(10)
    assert backend._targets["right"][2] == pytest.approx(before[2] + .01)


def test_backend_rejects_overlapping_commands_without_retargeting():
    backend = fake_backend()
    backend.start_action("right_z_pos_10")
    original = backend._motion
    with pytest.raises(ValueError, match="尚未完成"):
        backend.start_action("left_z_pos_10")
    assert backend._motion is original
    assert backend._remaining == 25


def test_dexjoco_world_rotation_preserves_translation_and_normalization():
    backend = fake_backend()
    before = backend._targets["left"].copy()
    backend.start_action("left_rz_pos_5")
    finish(backend)
    np.testing.assert_allclose(backend._targets["left"][:3], before[:3])
    np.testing.assert_allclose(backend._targets["left"][3:7], [np.cos(np.deg2rad(2.5)), 0, 0, np.sin(np.deg2rad(2.5))])


def test_left_index_maps_to_ff_not_reversed_left_ring_block():
    backend = fake_backend()
    backend.start_action("left_index_pos")
    finish(backend)
    raw_hand = backend.actions[-1][30:]
    np.testing.assert_allclose(raw_hand[9:12], np.deg2rad(5))
    np.testing.assert_allclose(raw_hand[:8], 0)
    np.testing.assert_allclose(backend.actions[-1][:23][7:], 0)


def test_individual_joint_and_preset_never_move_other_hand():
    backend = fake_backend()
    backend.start_action("left_joint_12_pos")
    finish(backend)
    assert backend._targets["left"][19] == pytest.approx(np.deg2rad(5))
    left = backend._targets["left"].copy()
    backend.start_action("right_hand_close")
    finish(backend)
    np.testing.assert_allclose(backend._targets["right"][7:], backend._preset("right", True))
    np.testing.assert_allclose(backend._targets["left"], left)
    backend.advance(10)
    np.testing.assert_allclose(backend._targets["right"][7:], backend._preset("right", True))


def test_stop_holds_both_measured_hands_not_open_preset():
    backend = fake_backend()
    backend.start_action("right_hand_close")
    for _ in range(5):
        backend.advance(10)
    measured = {side: backend._measured(side) for side in backend.sides}
    backend.hold()
    assert not backend.busy
    for side in backend.sides:
        np.testing.assert_allclose(backend._targets[side], measured[side])
        assert backend._hand_commands[side] == "hold"


@pytest.mark.parametrize("action", ["x_pos_10", "both_x_pos_10", "right_x_pos_100", "left_joint_16_pos", "right_unknown", "right_rx_pos_40"])
def test_invalid_dexjoco_action_has_no_side_effect(action):
    backend = fake_backend()
    before = backend._action().copy()
    with pytest.raises(ValueError):
        backend.start_action(action)
    np.testing.assert_allclose(backend._action(), before)
    assert not backend.busy


def test_joint_limit_rejection_does_not_silently_clip():
    backend = fake_backend()
    backend._targets["right"][8] = 2
    with pytest.raises(ValueError, match="范围"):
        backend.start_action("right_index_pos")
    assert not backend.busy
    assert backend._targets["right"][8] == 2


def test_horizon_is_reported_but_failure_faults_and_success_latches():
    backend = fake_backend()
    backend.terminal = False, True, {"is_success": False}
    backend.advance(10)
    assert backend.state()["benchmark_time_limit_reached"]
    backend.terminal = True, False, {"is_success": True}
    backend.advance(10)
    backend.terminal = False, False, {"is_success": False}
    backend.advance(10)
    assert backend.state()["success"]
    backend.terminal = True, False, {"is_success": False}
    with pytest.raises(RuntimeError, match="失败"):
        backend.advance(10)
    with pytest.raises(ValueError, match="失败"):
        backend.start_action("right_z_pos_2")


def test_only_selected_arm_can_move_through_session_stop_and_deduplication():
    from skydive_rua.cockpit.session import CockpitSession, ControlError
    backend = fake_backend()
    session = CockpitSession(task="microwave", cameras=False, start=False, backend_factory=lambda task, seed: backend)
    owner = "dexjoco-test-owner-12345"
    try:
        session.claim(session.id, owner)
        session.resume(session.id, owner, session.generation)
        frame = session.frame_id
        args = (session.id, owner, session.generation, "id1", "right_hand_close", frame)
        assert session.submit(*args)["status"] == "running"
        session.tick()
        assert session.submit(*args)["status"] == "running"
        assert backend._remaining == 24
        with pytest.raises(ControlError, match="忙碌"):
            session.submit(session.id, owner, session.generation, "id2", "left_hand_close", session.frame_id)
        measured = {side: backend._measured(side) for side in backend.sides}
        session.stop(session.id, owner)
        assert session.commands["id1"]["status"] == "cancelled"
        for side in backend.sides:
            np.testing.assert_allclose(backend._targets[side], measured[side])
        assert session.observation_floor > frame
        result = session.export()
        assert result["backend"] == "dexjoco"
        assert result["commands"][0]["action"] == "right_hand_close"
        assert result["model_calls_observable"] is False
    finally:
        session.close()


def test_state_is_robot_only_and_capabilities_describe_exploration():
    backend = fake_backend()
    state = backend.state()
    assert state["gripper_width_mm"] is None
    assert set(state["arms"]) == {"left", "right"}
    assert not {"food", "object", "initial_state", "door_angle", "target"} & state.keys()
    caps = backend.capabilities()
    assert set(caps["tasks"]) == {"microwave", "hanoi"}
    assert len(caps["cameras"]) == 3
    assert len(caps["hand_joints"]) == 16
    assert caps["benchmark_horizon_enforced"] is False
    assert "left_joint_15_neg" in caps["actions"]
