from types import SimpleNamespace

import numpy as np
import pytest

from skydive_rua.cockpit.libero import LiberoBackend
from skydive_rua.cockpit.tasks import LIBERO_TASKS


class Transforms:
    @staticmethod
    def axisangle2quat(vector):
        angle = np.linalg.norm(vector)
        return np.r_[vector / angle * np.sin(angle / 2), np.cos(angle / 2)] if angle else np.array([0., 0., 0., 1.])

    @staticmethod
    def quat2mat(q):
        x, y, z, w = q
        return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                         [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                         [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])

    @staticmethod
    def mat2quat(matrix):
        w = np.sqrt(1 + np.trace(matrix)) / 2
        return np.array([matrix[2, 1]-matrix[1, 2], matrix[0, 2]-matrix[2, 0], matrix[1, 0]-matrix[0, 1], 4*w*w]) / (4*w)

    @staticmethod
    def quat2axisangle(q):
        angle = 2 * np.arccos(np.clip(q[3], -1, 1))
        sine = np.linalg.norm(q[:3])
        return q[:3] / sine * angle if sine else np.zeros(3)


def fake_backend():
    backend = object.__new__(LiberoBackend)
    backend.transforms = Transforms
    backend.controller = SimpleNamespace(ee_pos=np.array([.1, .1, 1.1]), ee_ori_mat=np.eye(3), update=lambda **kw: None)
    backend.robot = SimpleNamespace(gripper=SimpleNamespace(current_action=np.array([.5, -.5])),
                                    _ref_joint_gripper_actuator_indexes=[0, 1],
                                    _ref_gripper_joint_pos_indexes=[0, 1])
    backend.env = SimpleNamespace(sim=SimpleNamespace(
        model=SimpleNamespace(actuator_ctrlrange=np.array([[0., .04], [-.04, 0.]])),
        data=SimpleNamespace(qpos=np.array([.03, -.03]))), check_success=lambda: False)
    backend.env.env = SimpleNamespace(workspace_name="kitchen_table", workspace_offset=(0., 0., .90))
    backend.actions = []

    def step(action):
        backend.actions.append(action.copy())
        backend.controller.ee_pos = action[:3].copy()
        backend.controller.ee_ori_mat = Transforms.quat2mat(Transforms.axisangle2quat(action[3:6]))
    backend.env.step = step
    backend._success = False
    backend.sim_seconds = 0.
    backend.hold()
    return backend


def test_libero_translation_is_one_bounded_world_target():
    backend = fake_backend()
    before = backend.state()["tcp_m"]
    backend.start_action("x_pos_10")
    for _ in range(10):
        backend.advance(1)
    assert not backend.busy
    assert backend.state()["tcp_m"][0] == pytest.approx(before[0] + .01)
    for _ in range(20):
        backend.advance(1)
    assert backend.state()["tcp_m"][0] == pytest.approx(before[0] + .01)
    assert backend.sim_seconds == pytest.approx(1.5)


def test_libero_rotation_is_world_axis_and_five_degrees():
    backend = fake_backend()
    backend.start_action("rz_pos_5")
    for _ in range(10):
        backend.advance(1)
    assert backend.actions[-1][5] == pytest.approx(np.deg2rad(5))
    np.testing.assert_allclose(backend.actions[-1][:3], [.1, .1, 1.1])


def test_gripper_goal_persists_after_action_and_stop_holds_measurement():
    backend = fake_backend()
    backend.start_action("close")
    for _ in range(10):
        backend.advance(1)
    np.testing.assert_allclose(backend.robot.gripper.current_action, [-1, 1])
    backend.hold()
    np.testing.assert_allclose(backend.robot.gripper.current_action, [.5, -.5])
    assert backend.state()["gripper_command"] == "hold"


@pytest.mark.parametrize("action", ["x_pos_10", "close"])
def test_living_room_table_allows_actions_below_kitchen_z_limit(action):
    backend = fake_backend()
    backend.env.env = SimpleNamespace(workspace_name="living_room_table", workspace_offset=(0., 0., .41))
    backend.controller.ee_pos[2] = .68
    backend.start_action(action)
    assert backend.busy


@pytest.mark.parametrize("workspace, height, z", [
    ("living_room_table", .41, .22),
    ("living_room_table", .41, 1.17),
    ("kitchen_table", .90, .68),
    ("study_table", .867, .71),
])
def test_libero_rejects_targets_outside_scene_z_limits(workspace, height, z):
    backend = fake_backend()
    backend.env.env = SimpleNamespace(workspace_name=workspace, workspace_offset=(0., 0., height))
    backend.controller.ee_pos[2] = z
    with pytest.raises(ValueError, match="空间"):
        backend.start_action("x_pos_10")


def test_rejected_libero_action_has_no_gripper_side_effect():
    backend = fake_backend()
    before = backend.robot.gripper.current_action.copy()
    backend.controller.ee_pos[2] = 5
    with pytest.raises(ValueError, match="空间"):
        backend.start_action("close")
    np.testing.assert_allclose(backend.robot.gripper.current_action, before)
    assert not backend.busy


def test_libero_state_discloses_unavailable_contacts_not_hidden_geometry():
    backend = fake_backend()
    state = backend.state()
    assert state["contacts_available"] is False
    assert not {"object", "destination", "relative_geometry"} & state.keys()
    assert len(LIBERO_TASKS) == 7
    assert LIBERO_TASKS["microwave-mug"]["task_id"] == 9
