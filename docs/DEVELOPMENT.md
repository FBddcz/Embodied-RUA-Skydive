# 二次开发

项目仅包含看屏任务平台，无Jev/API模型工作台依赖。旧项目来源和许可证保留在 [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)。

## 代码结构

```text
src/skydive_rua/
  cli.py                 serve / tasks
  catalog.py             3类后端任务目录
  actions.py             21个基础有限动作，无策略
  physics.py             Panda物理、IK与任务判据
  images.py              PNG编码，不依赖原感知管线
  panda_assets.py         固定模型下载与校验
  libero_bootstrap.py    独立LIBERO初始化
  cockpit/
    backend.py           RobotBackend与基础Panda适配
    session.py           控制权、有限动作、停止、重置、日志
    camera.py            MuJoCo相机渲染线程
    server.py            本地HTTP / SSE
    libero.py            LIBERO操作适配
    dexjoco.py           双臂Allegro操作适配
    tasks.py             LIBERO任务目录
    dexjoco_tasks.py      DexJoCo任务目录
    web/                 无需构建的静态界面
```

## 增加现有环境的任务

LIBERO在 [tasks.py](../src/skydive_rua/cockpit/tasks.py) 增加 `{name, goal, suite, task_id}`。任务索引对应固定版本、`task_order_index=0`；种子按官方初态数量取模。验证控制器、工作区与 `agentview` / `robot0_eye_in_hand` 相机后，目录会被CLI和页面使用。

DexJoCo在 [dexjoco_tasks.py](../src/skydive_rua/cockpit/dexjoco_tasks.py) 增加 `{name, goal, module, class}`。当前适配器要求双Panda＋Allegro、右侧位姿7＋关节16再接左侧23维、`wxyz`四元数、对应传感器和关节名称。单臂或其他机器人不能只换模块名，需要适配动作与反馈。

新任务必须验证初始化、相机、动作、重置、官方成功/失败条件。当前目录不是全部LIBERO或DexJoCo任务，不能把上游总任务数当成已接入数量。

## 增加仿真后端

[RobotBackend](../src/skydive_rua/cockpit/backend.py) 的最小方法：

```python
class RobotBackend(Protocol):
    def start_action(self, action: str) -> str: ...
    def advance(self, ticks: int) -> None: ...
    def hold(self) -> None: ...
    def state(self) -> dict: ...
    def render_input(self) -> tuple: ...
    @property
    def busy(self) -> bool: ...
```

还需 `name`、`capabilities()`，通常需要 `close()` 和 `period`。工厂接受 `(task, seed)`，可通过闭包传入外部资产路径。

- `start_action` 校验通过后启动有限动作，返回可读标签；拒绝用 `ValueError`，不得先修改目标再报错。
- `advance` 推进物理和动作；正常停止时也会调用。基础Panda执行指定物理步，LIBERO / DexJoCo每次执行一个原控制步。
- `hold` 取消旧动作并保持反馈位置，不能暗中张手、回零或恢复旧目标。
- `state` 提供本体反馈、仿真时间和环境成功，不提供物体真值或oracle路径。
- `render_input` 当前要求 `MjModel` 与复制的 `MjData`，不是任意RGB数组。

参考 [dexjoco_entry.py](../src/skydive_rua/cockpit/dexjoco_entry.py) 将后端工厂注入 `CockpitSession`，再交给 `create_cockpit_app`。在 [cli.py](../src/skydive_rua/cli.py) 注册后端、验证路径并用独立解释器启动。没有自动插件发现。

不同MuJoCo/NumPy依赖用独立虚拟环境；解释器保留符号链接，不能 `resolve()` 到全局Python。下载源固定提交，校验文件并保留许可。不要修改已经校验的 `.sim` 上游源码；自定义代码放入项目自己的适配模块。

## UI与相机的真实约定

`capabilities.tasks` 驱动任务菜单；`orientation=world_axis_angle` 显示旋转；`arms` 启用当前左右双臂Allegro控件，`hand_joints` 给出16个关节。它不是任意机械手UI生成器。

单臂状态含 `tcp_m`、数值 `gripper_width_mm`、`finger_contacts`、`sim_seconds`、`success`。没有接触观测时用 `contacts_available=false`。双臂还需 `arms.left/right` 各自位置、手指角度和手型指令。

前端有 `external`、`wrist`、`wrist_left`、`wrist_right` 图像节点。`CameraWorker` 按实际模型相机名字选择映射，不自动读取capabilities选相机。新增相机、手型、步长、控制模式都需同步扩展UI和测试；非MuJoCo后端需要扩展渲染协议。

## 会话与导出

HTTP接口用于页面和开发测试，不是官方Skydive API。Skydive正式看屏操作不应绕过页面直接调用接口。

- `/api/state` 当前快照；`/api/events` 每0.1秒推送快照的SSE，不是事件历史。
- `/api/cameras` 返回同一帧编号的双/三路PNG。
- `/api/claim`、`/api/heartbeat`、`/api/resume`、`/api/command` 管理租约和有限动作。
- `/api/stop`、`/api/release`、`/api/reset` 管理轮次；`/api/export` 导出。

POST须满足本地同源与 `X-Cockpit-Request: 1`。身份字段是 `session_id` / `owner`，恢复与动作加 `generation`，动作再加唯一 `command_id` / `action` / `frame_id`。字段约束见 [server.py](../src/skydive_rua/cockpit/server.py)。

导出 `success_observed` 表示本轮曾观察到成功，可能不同于导出瞬间的成功状态。`completed` 仅表示有限动作结束，不保证完全跟踪标称位移或任务完成。格式为 `skydive-rua-session-v1`；不导入旧项目历史记录。

## 评测集成

当前逐任务探索与JSON导出可作为评测基础；任务队列、预算、录像、官方Skydive调度与汇总需要外部实现。建议固定版本、任务/初态、可见输入和动作预算；环境故障、任务失败、超时、成功分别记录。重置前必须导出；不同操作者、人工干预与探索/标准协议分开统计。

不要把浏览器测试通过数当成模型成功率；不要把探索模式超时后的成功计入上游标准benchmark。

## 测试

先安装test依赖和Panda资产：

```bash
python -m pip install -e '.[test]'
```

```bash
python -I scripts/setup_panda.py
```

```bash
python -m pytest -q
```

浏览器回归需要Node，仅开发者运行测试时使用。服务须预先启动，测试配置不会另起服务。

```bash
npm ci
```

```bash
COCKPIT_TEST_BACKEND=dexjoco COCKPIT_TEST_URL=http://127.0.0.1:8093 RUA_TEST_CHANNEL=chrome npm run test:ui
```

测试会操控并重置实例，勿对正在正式评测的会话运行。扩展必须覆盖动作合法性、拒绝无副作用、停止、旧帧、去重、重置、相机恢复与新任务场景。
