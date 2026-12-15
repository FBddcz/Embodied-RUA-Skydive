const $ = (selector) => document.querySelector(selector);
const owner = crypto.randomUUID();
let state = null,
  claimed = false,
  pending = false,
  connected = false,
  step = 10,
  selectedArm = "right";
const dexterous = () => Boolean(state?.capabilities.arms);
const cameraViews = () => Object.keys(state?.capabilities.cameras || {external: "", wrist: ""});
let displayedFrame = null,
  displayedAt = 0,
  lastStateAt = 0,
  heartbeatBusy = false;
let toastTimer,
  cameraGeneration = 0;
const statusNames = {
  ready: "就绪",
  busy: "执行中",
  stopped: "已停止",
  fault: "故障",
};
const actionNames = {
  completed: "完成",
  running: "执行中",
  rejected: "拒绝",
  cancelled: "取消",
};

function toast(message) {
  $("#toast").textContent = message;
  $("#toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    $("#toast").hidden = true;
  }, 5000);
}

async function api(path, body) {
  const response = await fetch(
    path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Cockpit-Request": "1",
          },
          body: JSON.stringify(body),
        },
  );
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "请求失败，请检查连接");
  return data;
}

function identity() {
  return { session_id: state.session_id, owner };
}
function prompt() {
  const goal = state?.capabilities.tasks[state.task].goal || "完成页面中的任务";
  const orientation =
    state?.capabilities.orientation === "world_axis_angle"
      ? "末端支持绕世界X/Y/Z轴每次旋转5°。"
      : "末端固定朝下。";
  return (
    `请只通过这个驾驶舱的相机和可见按钮操作 MuJoCo 仿真机械臂。任务：${goal}\n` +
    "不要打开终端、开发者工具、网络接口、文件或其他模型；不要读取隐藏物体坐标。" +
    "外部相机与腕部相机只用于观察，不能拖动。X/Y/Z 是世界坐标，不是画面方向；Z+ 上升、Z− 下降。" +
    "先取得控制权，点击开始操控；用2mm小步观察X/Y方向，再选择40/10/2mm步长。" +
    "每次只点击一个方向或夹爪按钮，等待执行反馈完成且画面更新后再决策，不重复排队。" +
    orientation +
    (dexterous() ? "这是双Panda加Allegro四指手。先选择左手或右手；所有平移、旋转和手指动作只影响所选侧，另一侧保持。读数参考手腕连接点，不是指尖。张开/收拢只是固定手型，不是抓取技能。可逐指屈伸，独立关节区可调拇指对掌与各指关节。停止会保持两只手，不自动张开。" : "") +
    "没有自动对齐或自动抓取。闭爪不代表抓住，需要从图像和反馈确认。" +
    "遇到拒绝时减小步长或换方向；不自行重置，不自动恢复停止状态。任务完成后松爪、抬起撤离并停止运动。" +
    "这是纯仿真，不是真机；成功需由环境结果确认。"
  );
}

function availability() {
  const fresh = connected && Date.now() - lastStateAt < 2000;
  document.body.dataset.connected = String(fresh);
  const frames =
    displayedFrame !== null &&
    displayedFrame >= (state?.camera.min_frame_id || 0) &&
    Date.now() - displayedAt < 1500 &&
    state?.camera.age_ms < 1500;
  const movable =
    fresh &&
    claimed &&
    !pending &&
    state?.status === "ready" &&
    frames &&
    !document.hidden;
  document
    .querySelectorAll("[data-direction], [data-action], [data-step]")
    .forEach((b) => {
      b.disabled = !movable;
    });
  document.querySelectorAll("[data-arm]").forEach(b => {
    b.disabled = pending || state?.status === "busy";
  });
  $("#claim").disabled = !fresh || claimed || pending;
  $("#resume").disabled =
    !fresh || !claimed || pending || !frames || state?.status !== "stopped";
  $("#release").disabled = !fresh || !claimed || pending;
  $("#stop").disabled = !fresh || !claimed;
  $("#reset").disabled =
    !fresh || !claimed || pending || state?.status === "busy";
}

function robotFeedback() {
  const arm = state.state.arms?.[selectedArm];
  const sideLabel = selectedArm === "left" ? "左手" : "右手";
  document.querySelectorAll("[data-arm]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.arm === selectedArm)));
  $("#hand-side").textContent = sideLabel;
  $("#tcp-label").textContent = arm ? `${sideLabel}手腕 X / Y / Z` : "末端 X / Y / Z";
  $("#tcp").textContent = (arm?.tcp_m || state.state.tcp_m).map((v) => (v * 1000).toFixed(1)).join(" / ") + " mm";
  $("#gripper-label").textContent = arm ? "当前手型指令" : "夹爪实测开口";
  $("#gripper").textContent = arm ? ({hold: "保持反馈位置", hand_open: "张开预设", hand_close: "收拢预设"}[arm.hand_command] || "关节点动") : state.state.gripper_width_mm.toFixed(1) + " mm";
  if (arm) arm.hand_joints_deg.forEach((value, i) => { $(`#hand-joint-${i}`).textContent = `${value.toFixed(1)}°`; });
}

function render(next) {
  const changedSession = !state || next.session_id !== state.session_id;
  if (state && next.session_id !== state.session_id) {
    claimed = false;
    displayedFrame = null;
    cameraGeneration++;
    document.querySelectorAll(".camera img").forEach(image => image.removeAttribute("src"));
    $("#camera-message").textContent = "正在准备新场景的相机…";
    $("#camera-message").hidden = false;
  }
  state = next;
  connected = true;
  lastStateAt = Date.now();
  if (!state.control_claimed) claimed = false;
  $("#goal").textContent = state.capabilities.tasks[state.task].goal;
  $(".mode").textContent = ({libero: "MuJoCo / LIBERO", dexjoco: "MuJoCo / DexJoCo · 双 Allegro"})[state.capabilities.backend] || "MuJoCo / Panda 基础自检";
  document.body.dataset.backend = state.capabilities.backend;
  $("#single-wrist").hidden = dexterous();
  $("#dual-wrists").hidden = !dexterous();
  $("#arm-controls").hidden = !dexterous();
  $("#hand-controls").hidden = !dexterous();
  $("#parallel-gripper").hidden = dexterous();
  $(".vision").setAttribute("aria-label", dexterous() ? "实时三路相机" : "实时双相机");
  $("#rotation-controls").hidden =
    state.capabilities.orientation !== "world_axis_angle";
  $(".axis-help").textContent =
    "X / Y 是世界坐标，不是画面左右。先用 2 mm 试探方向。" +
    (state.capabilities.orientation === "world_axis_angle"
      ? "旋转每次5°；用腕部画面调整夹爪。"
      : "末端固定朝下。") + (dexterous() ? "位置参考手腕连接点，不是指尖；当前只操作所选手。" : "");
  if (changedSession) {
    selectedArm = state.capabilities.default_arm || "right";
    $("#hand-joints").replaceChildren(...(state.capabilities.hand_joints || []).map(joint => {
      const row = document.createElement("div");
      const label = document.createElement("span");
      label.textContent = joint.name;
      const value = document.createElement("output");
      value.id = `hand-joint-${joint.id}`;
      row.append(label, value);
      for (const sign of ["neg", "pos"]) {
        const button = document.createElement("button");
        button.textContent = sign === "pos" ? "+5°" : "−5°";
        button.dataset.action = `joint_${joint.id}_${sign}`;
        button.setAttribute("aria-label", `${joint.name} ${button.textContent}`);
        button.onclick = () => move(button.dataset.action);
        row.append(button);
      }
      return row;
    }));
    $("#task").replaceChildren(
      ...Object.entries(state.capabilities.tasks).map(([id, task]) => {
        const option = document.createElement("option");
        option.value = id;
        option.textContent = task.name;
        return option;
      }),
    );
    $("#task").value = state.task;
    $("#seed").value = state.seed;
  }
  $("#connection").textContent = claimed
    ? "已连接 · 当前页面持有控制权"
    : "已连接 · 观察模式";
  $("#status").textContent = statusNames[state.status] || state.status;
  $("#status").dataset.state = state.status;
  robotFeedback();
  $("#contacts").textContent =
    state.state.contacts_available === false
      ? "该后端不提供，观察图像确认"
      : state.state.finger_contacts
          .map((v) => (v === "left" ? "左指" : "右指"))
          .join("、") || "无接触";
  $("#clocks").textContent =
    `${state.state.sim_seconds.toFixed(1)} / ${state.wall_seconds.toFixed(1)} s`;
  $("#success").textContent = state.state.success
    ? "任务完成 · 仿真环境判定通过"
    : state.state.benchmark_time_limit_reached
      ? "已超过原基准时限；当前为持续探索，不计标准评测成绩。"
      : "任务结果由仿真环境判定，不由模型自报。";
  $("#success").classList.toggle("passed", state.state.success);
  $("#message").textContent = state.message;
  $("#last-command").textContent = state.last_command
    ? `${actionNames[state.last_command.status]} · ${state.last_command.action} · ${state.last_command.message}`
    : "尚无动作";
  $("#frame-age").textContent =
    state.camera.age_ms === null
      ? "等待画面"
      : `采集帧龄 ${state.camera.age_ms} ms`;
  if (state.camera.error) {
    $("#camera-message").textContent = state.camera.error;
    $("#camera-message").hidden = false;
  }
  $("#prompt").value = prompt();
  availability();
}

async function control(path, extra = {}) {
  if (!state || pending) return;
  pending = true;
  availability();
  try {
    const result = await api(path, { ...identity(), ...extra });
    render(result);
    if (path === "/api/claim" || path === "/api/reset") claimed = true;
    if (path === "/api/release") claimed = false;
  } catch (error) {
    toast(error.message);
  } finally {
    pending = false;
    availability();
  }
}

async function move(action) {
  if (
    !state ||
    pending ||
    !claimed ||
    state.status !== "ready" ||
    displayedFrame === null
  )
    return;
  pending = true;
  availability();
  try {
    const result = await api("/api/command", {
      ...identity(),
      generation: state.generation,
      command_id: crypto.randomUUID(),
      action: dexterous() ? `${selectedArm}_${action}` : action,
      frame_id: displayedFrame,
    });
    if (result.status === "rejected") toast(result.message);
    render(await api("/api/state"));
  } catch (error) {
    toast(error.message);
  } finally {
    pending = false;
    availability();
  }
}

async function stop() {
  if (!state || !claimed) return;
  try {
    render(await api("/api/stop", identity()));
  } catch (error) {
    toast(error.message);
  }
}

document.querySelectorAll("[data-arm]").forEach(button => {
  button.onclick = () => {
    if (pending || state?.status === "busy") return;
    selectedArm = button.dataset.arm;
    if (state) robotFeedback();
  };
});
$("#claim").onclick = () => control("/api/claim");
$("#resume").onclick = () =>
  control("/api/resume", { generation: state.generation });
$("#release").onclick = () => control("/api/release");
$("#stop").onclick = stop;
$("#reset").onclick = () => {
  if (confirm("重置会结束本轮并清空本轮日志。请先导出需要保留的记录。")) {
    control("/api/reset", {
      task: $("#task").value,
      seed: Number($("#seed").value),
    });
  }
};
document.querySelectorAll("[data-step]").forEach((button) => {
  button.onclick = () => {
    step = Number(button.dataset.step);
    document.querySelectorAll("[data-step]").forEach((b) => {
      b.classList.toggle("selected", b === button);
      b.setAttribute("aria-pressed", String(b === button));
    });
  };
});
document.querySelectorAll("[data-direction]").forEach((b) => {
  b.onclick = () => move(`${b.dataset.direction}_${step}`);
});
document.querySelectorAll("[data-action]").forEach((b) => {
  b.onclick = () => move(b.dataset.action);
});
$('a[href="#guide"]').onclick = () => {
  $(".guide").open = true;
};
$("#instructions").onclick = async () => {
  try {
    await navigator.clipboard.writeText(prompt());
    toast("操控说明已复制；粘贴给官方 Skydive 即可。");
  } catch {
    $(".guide").open = true;
    $("#prompt").select();
    toast("请复制已选中的操控说明。");
  }
};
const keys = {
  a: "x_neg",
  d: "x_pos",
  s: "y_neg",
  w: "y_pos",
  q: "z_neg",
  e: "z_pos",
  f: "open",
  g: "close",
};
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    event.preventDefault();
    stop();
    return;
  }
  if (
    event.repeat ||
    event.ctrlKey ||
    event.metaKey ||
    event.altKey ||
    /INPUT|TEXTAREA|SELECT/.test(event.target.tagName)
  )
    return;
  let action = keys[event.key.toLowerCase()];
  if (dexterous() && (action === "open" || action === "close")) action = `hand_${action}`;
  if (!action) return;
  event.preventDefault();
  const button = document.querySelector(
    action in {x_neg: 1, x_pos: 1, y_neg: 1, y_pos: 1, z_neg: 1, z_pos: 1}
      ? `[data-direction="${action}"]`
      : `[data-action="${action}"]`,
  );
  if (!button.disabled) button.click();
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stop();
  availability();
});
window.addEventListener("pagehide", () => {
  if (claimed && state)
    fetch("/api/release", {
      method: "POST",
      keepalive: true,
      headers: { "Content-Type": "application/json", "X-Cockpit-Request": "1" },
      body: JSON.stringify(identity()),
    }).catch(() => {});
});

async function refreshCameras() {
  try {
    if (state && !document.hidden && state.camera.ready) {
      const sessionId = state.session_id,
        generation = cameraGeneration;
      const frame = await api("/api/cameras");
      if (frame.session_id === sessionId && frame.frame_id !== displayedFrame) {
        const views = cameraViews();
        const images = await Promise.all(
          views.map(async (view) => {
            const image = new Image();
            image.src = frame.images[view];
            await image.decode();
            return image;
          }),
        );
        if (generation === cameraGeneration && state.session_id === sessionId) {
          views.forEach((view, i) => {
            $("#" + view).src = images[i].src;
          });
          displayedFrame = frame.frame_id;
          displayedAt = Date.now();
          $("#camera-message").hidden = true;
          availability();
        }
      }
    }
  } catch (error) {
    if (Date.now() - displayedAt > 1500) {
      $("#camera-message").textContent = "相机未就绪，运动已禁用。";
      $("#camera-message").hidden = false;
    }
  } finally {
    setTimeout(refreshCameras, document.hidden ? 1000 : 65);
  }
}

setInterval(async () => {
  availability();
  if (Date.now() - lastStateAt > 2000) {
    connected = false;
    $("#connection").textContent = "连接中断 · 禁止运动";
    availability();
  }
  if (claimed && state && !document.hidden && !heartbeatBusy) {
    heartbeatBusy = true;
    const heartbeatSession = state.session_id;
    try {
      await api("/api/heartbeat", identity());
    } catch {
      if (state?.session_id === heartbeatSession) {
        claimed = false;
        availability();
      }
    } finally {
      heartbeatBusy = false;
    }
  }
}, 500);

try {
  render(await api("/api/state"));
  const stream = new EventSource("/api/events");
  stream.onmessage = (event) => render(JSON.parse(event.data));
  stream.onerror = () => {
    connected = false;
    availability();
    $("#connection").textContent = "连接中断 · 正在重连";
  };
  refreshCameras();
} catch (error) {
  toast(error.message);
  $("#connection").textContent = "启动失败，请检查服务日志";
}
