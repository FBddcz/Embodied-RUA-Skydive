# 安装与操作

本项目独立运行，不需要安装或克隆 `embodied-jev`。Panda、LIBERO、DexJoCo 资产均不进入 Git 仓库；只安装想使用的后端。

## 基础安装

在当前仓库根目录执行。需要 Python 3.11+；建议准备 [uv](https://docs.astral.sh/uv/)，供可选安装器创建不同版本的 Python 环境。运行页面不需要 Node。

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
python -m pip install -e .
```

Windows 使用 `py -3.11 -m venv .venv` 和 `.venv\Scripts\Activate.ps1`；Windows 渲染尚未验证。

查看任务清单，不加载仿真：

```bash
skydive-rua tasks
```

## 选择一个后端

### Panda 基础自检

首次下载约33 MiB原版 Panda 模型与许可；69个文件逐项校验，不下载历史演示。

```bash
python -I scripts/setup_panda.py
```

```bash
skydive-rua serve --backend mujoco --task transfer --open
```

`stack` 和 `barrier` 分别为堆叠、越障。资产默认 `.sim/Panda`；可用 `--panda-root` 指向已校验的独立模型目录。已有相同固定版本时，可用 `setup_panda.py --from-directory <模型目录>` 校验后复制，避免重复下载。

### LIBERO 原版场景

```bash
python -I scripts/setup_skydive.py
```

```bash
skydive-rua serve --backend libero --task drawer-bowl --port 8092 --open
```

7项任务：`drawer-bowl`、`microwave-mug`、`drawer-close`、`groceries`、`table-setting`、`coffee`、`book-caddy`。源资产约416 MiB，独立Python环境另计。不下载训练数据或策略权重；运行依赖包含上游必需的 Torch。Python 3.11、MuJoCo 3.5.0，目录为 `.venv-libero`、`.sim/LIBERO`。

### DexJoCo 双臂灵巧手

```bash
python -I scripts/setup_dexjoco.py
```

```bash
skydive-rua serve --backend dexjoco --task microwave --port 8093 --open
```

也可选择 `hanoi`，对应汉诺塔原任务最后两步，不是从头求解整个汉诺塔。源资产约132 MiB，Python依赖另计；Python 3.12、MuJoCo 3.4.0，目录为 `.venv-dexjoco`、`.sim/DexJoCo`。不安装上游 LeRobot 训练栈或策略权重。

所有命令都支持 `--seed` 和 `--port`。可选环境支持 `--worker-python` 与 `--libero-root` / `--dexjoco-root`。解释器应指向虚拟环境里的 `bin/python`，不要手动展开符号链接到全局 Python。

## 让 Skydive 操作

1. 等待外部与腕部相机均加载完成。
2. 点击“复制 Skydive 操控说明”，交给自己账号可用的官方 Skydive，并给出任务。
3. 通过页面取得控制权、开始操控。一次执行一个动作，等待新画面再决策。
4. 完成后停止，导出本轮记录。切换任务并重置前先导出，重置会清空本轮内存日志。

平台不自动启动或认证官方 Skydive，不读取模型账号凭据。也可人工点击或用键盘；所有操作者共享同一控制契约。

## 动作与边界

- XYZ 是世界坐标而非屏幕方向；目标增量2 / 10 / 40 mm，实际位移可能小于指令，先小步观察。
- LIBERO / DexJoCo 支持每次5°世界轴旋转。DexJoCo的位姿参考机械臂连接点，不是指尖。
- DexJoCo先选左右手，再点动；另一侧保持原目标。逐指操作改变J1–J3，独立关节区可调16个关节。
- 张开/收拢手型是固定关节预设，不是自动对准或抓取。当前无同步双臂动作对、完整避障或指尖力控制。
- 一个页面持有控制权；忙碌时不排队，指令去重。失联2秒、画面过期1.5秒会停止或拒收；恢复后要明确开始。
- 停止保持两侧当前反馈，不自动张手。正常停止时物理仍推进，不能当成冻结世界或硬件急停。
- 相机是原始仿真渲染，遮挡与接触保留；公开状态不提供物体和目标真值。

物理和渲染线程独立。图片是HTTP PNG快照，状态通过SSE推送；不是官方Skydive流式接口，也不是WebRTC。帧龄不是模型反应延迟。

## 结果与评测

当前为交互探索模式。LIBERO使用持续交互配置；DexJoCo超过上游时限会标记但继续运行，导出含 `evaluation_mode=interactive_exploration`、`benchmark_horizon_enforced=false`。保留原成功判据不等于标准benchmark协议。

JSON格式为 `skydive-rua-session-v1`，记录任务、种子、动作、事件和成功观察。最多2000条命令；事件保留最近2000条并标记截断。没有视频或完整逐帧状态，不能当录像回放。操作者来源无法认证，外部模型费用、token和延迟不可观测，不用零代替未知。

页面回归、人工点动或助手操作不是官方Skydive评测。当前不提供标准批量评测、官方客户端自动调度或真机执行后端。

## 常见问题

- **没有画面**：检查本机OpenGL；无显示Linux需合适的EGL/OSMesa驱动。相机失败时按钮会禁用，不能用空白帧继续。
- **虚拟环境模块找不到**：确认 `--worker-python` 是相应虚拟环境的解释器，且没有混装不同MuJoCo版本。
- **失联停止**：保持控制页在前台，后台标签可能被浏览器限流。不要为方便演示关闭心跳保护。
- **新轮次仍显示旧动作**：等待相机刷新；旧session/generation/frame会被拒绝，不应绕过检查。

[二次开发](DEVELOPMENT.md) · [验证说明](VALIDATION.md) · [许可](../THIRD_PARTY_NOTICES.md)
