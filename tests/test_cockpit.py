import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from skydive_rua.cockpit.server import create_cockpit_app
from skydive_rua.cockpit.session import CockpitSession, ControlError

OWNER = "test-owner-1234567890"


@pytest.fixture
def session():
    session = CockpitSession(cameras=False, start=False)
    yield session
    session.close()


def ready(session):
    session.claim(session.id, OWNER)
    session.resume(session.id, OWNER, session.generation)


def submit(session, action="x_pos_2", command_id="one", **overrides):
    values = dict(session_id=session.id, owner=OWNER, generation=session.generation,
                  command_id=command_id, action=action, frame_id=session.frame_id)
    values.update(overrides)
    return session.submit(**values)


def test_no_policy_or_old_runtime_created(session):
    import sys
    ready(session)
    assert submit(session)["status"] == "running"
    assert not hasattr(session, "policy")
    assert not any(name == "embodied_jev" or name.startswith("embodied_jev.") for name in sys.modules)


def test_idle_physics_continues_and_frames_advance(session):
    before = session.backend.state()["sim_seconds"]
    frame = session.frame_id
    session.tick(50)
    assert session.backend.state()["sim_seconds"] == pytest.approx(before + .1)
    assert session.frame_id > frame
    assert session.status == "stopped"


def test_move_completes_once_and_duplicate_is_idempotent(session):
    ready(session)
    before = session.backend.world.position.copy()
    assert submit(session)["status"] == "running"
    assert submit(session)["status"] == "running"
    for _ in range(30):
        session.tick()
    assert session.status == "ready"
    assert session.commands["one"]["status"] == "completed"
    assert session.backend.world.position[0] - before[0] == pytest.approx(.002, abs=.001)
    position = session.backend.world.position.copy()
    assert submit(session)["status"] == "completed"
    assert not session.backend.busy
    np.testing.assert_allclose(session.backend.world.position, position)
    with pytest.raises(ControlError, match="不同动作"):
        submit(session, action="y_pos_2")


def test_busy_has_no_command_queue(session):
    ready(session)
    submit(session)
    with pytest.raises(ControlError, match="不会排队"):
        submit(session, "y_pos_2", "two")
    assert "two" not in session.commands


def test_stop_invalidates_old_generation_and_cancels_active(session):
    ready(session)
    generation = session.generation
    submit(session)
    session.tick(20)
    session.stop(session.id, OWNER)
    assert session.status == "stopped"
    assert not session.backend.busy
    assert session.commands["one"]["status"] == "cancelled"
    with pytest.raises(ControlError, match="旧指令"):
        submit(session, command_id="late", generation=generation)
    session.tick(20)
    assert session.status == "stopped"


def test_old_session_and_second_owner_rejected(session):
    ready(session)
    with pytest.raises(ControlError, match="另一个页面"):
        session.claim(session.id, "other-owner-123456789")
    with pytest.raises(ControlError, match="没有控制权"):
        submit(session, owner="other-owner-123456789")
    old = session.id
    session.reset(old, OWNER, "stack", 1)
    with pytest.raises(ControlError, match="场景已更新"):
        submit(session, session_id=old)
    assert session.task == "stack"
    assert session.status == "stopped"


def test_stale_frame_and_lost_owner_never_execute(session):
    ready(session)
    session.frame_times[session.frame_id] = time.monotonic() - 5
    with pytest.raises(ControlError, match="画面过旧"):
        submit(session)
    session.tick()
    submit(session)
    session.last_heartbeat = time.monotonic() - 5
    session.tick()
    assert session.status == "stopped"
    assert session.owner is None
    assert session.commands["one"]["status"] == "cancelled"


def test_unknown_action_is_logged_and_not_executed(session):
    ready(session)
    result = submit(session, action="run_code")
    assert result["status"] == "rejected"
    assert not session.backend.busy
    assert session.status == "ready"


def test_no_object_truth_in_live_state_and_unknown_model_metrics(session):
    snapshot = session.snapshot()
    assert not {"object", "destination", "relative_geometry", "scene_config"} & snapshot["state"].keys()
    result = session.export()
    assert result["model_latency_ms"] is None
    assert result["model_calls_observable"] is False
    assert result["hardware"] is False


def make_client():
    return TestClient(create_cockpit_app(session_factory=lambda **kwargs: CockpitSession(**kwargs, cameras=False, start=False)),
                      base_url="http://localhost", headers={"X-Cockpit-Request": "1"})


def test_server_control_and_static_assets():
    with make_client() as client:
        assert client.get("/").status_code == 200
        assert client.get("/app.js").status_code == 200
        assert client.get("/style.css").status_code == 200
        assert client.get("/api/config").status_code == 404
        state = client.get("/api/state").json()
        auth = {"session_id": state["session_id"], "owner": OWNER}
        assert client.post("/api/claim", json=auth).status_code == 200
        assert client.post("/api/resume", json={**auth, "generation": 0}).status_code == 200
        response = client.post("/api/command", json={**auth, "generation": 0, "command_id": "api-test",
                                                    "action": "open", "frame_id": 1})
        assert response.status_code == 200
        assert response.json()["status"] == "running"
        assert client.post("/api/stop", json=auth).json()["status"] == "stopped"
        assert client.get("/api/export").json()["commands"][0]["status"] == "cancelled"


def test_cross_origin_dns_rebinding_and_invalid_inputs_blocked():
    with make_client() as client:
        state = client.get("/api/state").json()
        auth = {"session_id": state["session_id"], "owner": OWNER}
        assert client.post("/api/claim", json=auth, headers={"Origin": "https://bad.example"}).status_code == 403
        assert client.post("/api/claim", json=auth, headers={"X-Cockpit-Request": ""}).status_code == 403
        assert client.get("/api/state", headers={"Host": "bad.example"}).status_code == 400
        assert client.post("/api/claim", json={**auth, "extra": True}).status_code == 422
        assert client.post("/api/claim", json={**auth, "owner": "short"}).status_code == 422


def test_post_motion_requires_a_new_observation(session):
    ready(session)
    old_frame = session.frame_id
    submit(session)
    for _ in range(30):
        session.tick()
    with pytest.raises(ControlError, match="新画面"):
        submit(session, command_id="too-early", frame_id=old_frame)
    assert submit(session, command_id="fresh")["status"] == "running"


def test_command_limit_keeps_deduplication_records(session):
    ready(session)
    session.commands.update({str(i): {"action": "hold"} for i in range(2000)})
    with pytest.raises(ControlError, match="2000"):
        submit(session)
    assert not session.backend.busy


def test_renderer_failure_prevents_resume(session):
    class FailedCamera:
        def snapshot(self):
            return None, "render error"
        def close(self):
            pass
    session.camera = FailedCamera()
    session._require_camera = True
    session.claim(session.id, OWNER)
    with pytest.raises(ControlError, match="相机"):
        session.resume(session.id, OWNER, session.generation)
