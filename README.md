<div align="center">

# 🪂 Embodied RUA · Skydive

### 行知：面向 Skydive 的多任务机器人操作平台

**👀 看屏操控 · 🦾 单臂与灵巧手 · 🧪 多任务评测接入 · 🧩 按需安装与二次开发**

A standalone **Skydive robotics** playground for screen-based **robot use** across **MuJoCo, LIBERO and DexJoCo**. Live cameras, bounded controls, environment checks and per-session logs — ready to extend with your own tasks and backends.

[![快速开始](https://img.shields.io/badge/🚀_GET_STARTED-启动任务平台-237b55?style=for-the-badge)](#quickstart)
[![二次开发](https://img.shields.io/badge/🧩_BUILD_ON_IT-接入你的任务-7358b8?style=for-the-badge)](docs/DEVELOPMENT.md)

**不用克隆 Jev 工作台，不填模型 API Key，不下载历史实验视频。**

[![Stars](https://img.shields.io/github/stars/FBddcz/Embodied-RUA-Skydive?style=flat&color=f4b942)](https://github.com/FBddcz/Embodied-RUA-Skydive/stargazers)
[![License: MIT](https://img.shields.io/badge/License-MIT-5c7cfa.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MuJoCo](https://img.shields.io/badge/Physics-MuJoCo-08a88a)](https://mujoco.org/)

[🚀 快速开始](#quickstart) · [🗂️ 任务清单](#tasks) · [🎮 怎么操作](#controls) · [🧩 二次开发](#development) · [🧪 验证与边界](#validation)

![DexJoCo 双臂灵巧手多场景：微波炉、汉诺塔及左右腕视角](docs/media/dexjoco-scenes.jpg)

**🖐️ 双 Panda＋Allegro · 🍽️ 微波炉操作 · 🧩 汉诺塔最后两步 · 📷 每场景三路视角**

*前身驾驶舱的真实 DexJoCo 画面裁切拼图，用于展示任务场景；不是官方 Skydive 通关结果。[📷 图片来源](docs/MEDIA.md)*

**行而有据，知而能行。**

如果这个平台对你有帮助，欢迎点一颗 **⭐ Star**，一起接任务、接环境、做可复现的机器人操作实验！

</div>

> 独立社区项目，不是官方 Skydive SDK。官方客户端尚未实测；当前提供逐任务交互与评测接入基础，不含自动批量跑分器。

## ✨ 打开行知，你能做什么？

- 🪂 **把任务页面交给 Skydive**：通过实时相机、按钮和键盘操作，也可人工体验；不需要在平台接入模型 API。
- 🦾 **从夹爪到灵巧手**：基础 Panda、LIBERO 日用品场景，以及 DexJoCo 双 Panda＋Allegro 四指手。
- 📷 **从多个视角观察**：外部相机看全局，腕部相机看近处；双手场景提供外部＋左右腕三路画面。
- 🎛️ **动作边界明确**：有界平移、转腕、夹爪或手指控制；没有点击物体自动对准或抓取。
- 🗂️ **多任务使用同一套入口**：选任务、设种子、观察、执行、检查结果、导出本轮 JSON。
- 📦 **需要什么，安装什么**：仓库不带模型资产、策略权重和训练数据；不同后端的资产与运行环境单独准备。
- 🧩 **给二次开发留好接口**：注册兼容任务，或实现 `RobotBackend` 接自己的环境，复用控制权、停止与日志机制。
- 🔒 **独立于原工作台**：没有 Jev 或其他模型提供商客户端、凭据存储、历史实验结果；原仓库不是运行依赖。

## 📷 同一套驾驶舱，从基础自检到灵巧手

主图展示双臂灵巧手任务；下面是当前独立包的基础 Panda 实拍，用于检查安装、相机、点动和日志是否连通。不同后端沿用同一套操作流程，不需要另写一份前端。

<details>
<summary>📦 展开基础 Panda 驾驶舱实拍</summary>

![独立包基础Panda驾驶舱：双相机、有限动作、反馈与导出](docs/media/panda-desktop.png)

*当前独立包本机运行截图，不是任务通关结果。*

</details>

[📱 查看窄屏布局](docs/media/panda-mobile.png) · [📷 多场景图来源](docs/MEDIA.md)

## 🪂 从电脑操作，到机器人操作

Skydive 面向电脑操作；这个项目为它准备可看、可点、可记录的机器人任务界面。**模型看屏幕，平台执行有限动作，仿真环境检查结果。** 从桌面软件走向机器人操作，先把环境和交互入口接起来。

<p align="center">
  <a href="https://openai.com/index/meet-skydive/">
    <img src="docs/media/meet-skydive.png" alt="OpenAI Meet Skydive 介绍页截图：Use your computer at the speed of thought" width="760" />
  </a>
</p>

<p align="center">📷 图片来源：<a href="https://openai.com/index/meet-skydive/">OpenAI · Meet Skydive</a>（用户提供的页面截图）。图片用于介绍外部产品，不是本平台运行结果，也不表示官方合作或背书。</p>

<a id="tasks"></a>

## 🗂️ 3类后端，12项已接入任务

| 后端 | 当前任务 | 机器人与观察 |
| --- | --- | --- |
| 📦 **MuJoCo 基础环境** | 搬运入盘、方块堆叠、越障搬运，共3项 | 单 Panda · 外部＋腕部双相机 |
| 🗄️ **LIBERO** | 抽屉收纳、杯子入微波炉、食品入篮、双杯摆盘等，共7项 | 单 Panda · 原版场景与双相机 |
| 🖐️ **DexJoCo** | 微波炉操作、汉诺塔最后两步，共2项 | 双 Panda＋Allegro · 外部＋左右腕三相机 |

同一实例切换所属后端的任务；不同后端独立启动。**12项是当前接入数量，不是完整 benchmark 覆盖，也不是模型通关数量。**

<details>
<summary>📋 展开完整任务 ID</summary>

| 后端 | task 参数 | 目标 |
| --- | --- | --- |
| MuJoCo | `transfer` | 红色方块搬运入盘 |
| MuJoCo | `stack` | 方块堆叠 |
| MuJoCo | `barrier` | 越障搬运 |
| LIBERO | `drawer-bowl` | 打开顶层抽屉并收纳碗 |
| LIBERO | `microwave-mug` | 杯子入微波炉并关门 |
| LIBERO | `drawer-close` | 碗入底层抽屉并关闭 |
| LIBERO | `groceries` | 两种食品入篮 |
| LIBERO | `table-setting` | 双杯餐桌整理 |
| LIBERO | `coffee` | 开炉并放置摩卡壶 |
| LIBERO | `book-caddy` | 书本放入收纳架 |
| DexJoCo | `microwave` | 开门、放食物、关门并按启动 |
| DexJoCo | `hanoi` | 原版汉诺塔最后两步 |

也可用命令列出任务，无需加载仿真或下载资产：

```bash
skydive-rua tasks
```

</details>

<a id="quickstart"></a>

## 🚀 不用先训练模型，快速上手

**准备 Python 3.11+ 和 Git。** 推荐安装 [uv](https://docs.astral.sh/uv/)，供可选后端自动准备 Python 3.11 / 3.12。**运行页面不需要 Node.js 或前端构建。**

### 1️⃣ 只下载这个独立仓库

```bash
git clone --depth 1 https://github.com/FBddcz/Embodied-RUA-Skydive.git
```

```bash
cd Embodied-RUA-Skydive
```

仓库名是 `Embodied-RUA-Skydive`；命令保留短名称 `skydive-rua`，Python 包名为 `skydive_rua`。

### 2️⃣ 安装基础项目

macOS / Linux，在仓库根目录执行：

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
python -m pip install -e .
```

<details>
<summary>🪟 Windows PowerShell 命令</summary>

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
```

Windows 提供安装入口，渲染尚未验证。首次环境准备需要网络与合适的 OpenGL 驱动，详见[安装说明](docs/USAGE.md)。

</details>

### 3️⃣ 选一个环境，准备一次即可

**📦 基础 Panda：先验证相机与点动**

```bash
python -I scripts/setup_panda.py
```

```bash
skydive-rua serve --backend mujoco --task transfer --open
```

**🗄️ LIBERO：从抽屉、微波炉和日用品开始**

```bash
python -I scripts/setup_skydive.py
```

```bash
skydive-rua serve --backend libero --task drawer-bowl --port 8092 --open
```

**🖐️ DexJoCo：探索双臂 Allegro 灵巧手**

```bash
python -I scripts/setup_dexjoco.py
```

```bash
skydive-rua serve --backend dexjoco --task microwave --port 8093 --open
```

> 💡 安装一次，之后直接运行对应的 `serve` 命令。只想用 DexJoCo 就不必准备 Panda 基础资产或 LIBERO；首次下载不等于零安装网页仿真。

| 按需选择 | 资产目录 | 运行环境 | 资产下载量 |
| --- | --- | --- | --- |
| 基础 Panda | `.sim/Panda` | 基础 `.venv` | 约33 MiB |
| LIBERO | `.sim/LIBERO` | `.venv-libero` | 约416 MiB |
| DexJoCo | `.sim/DexJoCo` | `.venv-dexjoco` | 约132 MiB |

Python依赖另计。三个后端资产均固定版本、逐文件校验；不下载演示训练数据或策略权重。虚拟环境、资产、Node测试依赖和运行输出均不进入Git。

<a id="controls"></a>

## 🎮 看见现场，再决定下一步

1. **📷 等画面**：确认外部与腕部相机都已加载。
2. **📋 给任务**：点击「复制 Skydive 操控说明」，交给自己账号可用的官方 Skydive。
3. **🕹️ 开始操作**：取得控制权，每次执行一个有限动作，等反馈完成和画面更新后再决策。
4. **📁 带走记录**：停止后导出本轮 JSON；切任务和重置前先导出。

| 控制 | 方式 |
| --- | --- |
| 📐 平移 | 世界坐标 XYZ，2 / 10 / 40 mm目标增量；不保证全部跟踪到位 |
| 🔄 旋转 | LIBERO / DexJoCo 每次5°世界轴转腕 |
| ✊ 夹爪 | 张开、闭合；闭合不等于抓住 |
| 🖐️ Allegro | 左右手选择、固定手型、逐指屈伸与16关节微调 |
| 🛑 停止 | 保持反馈位置，不自动张手；正常停止时物理继续运行 |

同一时刻只有一个页面持有控制权。忙碌时不排队，旧指令与旧画面会被拒绝；失联和相机过期有停止保护。**仅限仿真，不连接真机，也不是硬件急停。**

[📖 完整操作与快捷键](docs/USAGE.md) · [📱 窄屏界面](docs/media/panda-mobile.png)

<a id="development"></a>

## 🧩 接任务、接环境、接自己的评测流程

| 你想做什么 | 从哪里开始 |
| --- | --- |
| 🗂️ 增加 LIBERO / DexJoCo 任务 | 注册任务目录，核对原版判据，补初始化、相机与动作回归 |
| 🔌 接入自己的环境 | 实现 `RobotBackend`，适配相机、本体反馈、动作控件与独立启动入口 |
| 📋 组织多任务评测 | 固定版本、任务、种子、预算，将单轮 JSON 接入自己的调度与汇总 |

当前有逐任务交互与结果导出，**没有官方 Skydive 自动调度器或标准跨任务批量评测器**。新机器人仍需适配，不能只注册名字就自动接通。

[🛠️ 二次开发指南](docs/DEVELOPMENT.md)写清了后端契约、相机映射、控制字段、导出格式与测试方法。

<a id="validation"></a>

## 🧪 有验证，也有边界

- ✅ **独立 Python 测试118项通过**，确认不安装或导入原 `embodied_jev` 包。
- ✅ **基础 Panda 真实浏览器回归9项通过**，覆盖双相机、点动、停止、重置、失联、日志和不同屏幕布局。
- 📦 **LIBERO / DexJoCo独立环境已安装，离线映射测试通过**；新项目的真实启动与渲染验收尚未完成，不沿用原项目的测试结果。
- ⚠️ **官方 Skydive 客户端未实测**，不报告模型自主成功率。
- ⚠️ **交互探索不等于标准 benchmark**。DexJoCo超过原回合时限会标记但继续运行；不能把探索结果混入标准跑分。
- ⚠️ **日志不是视频**，不含逐帧完整轨迹，不能据此还原录像；外部模型token、费用和推理延迟不可观测。

详细环境与复现命令见 [验证说明](docs/VALIDATION.md)。本项目是独立社区接入，不是官方 Skydive SDK，也不承诺硬件安全保证。

## 🤝 一起把机器人任务接进来

欢迎贡献兼容任务、后端适配、复现记录和问题反馈。报告问题时附上系统、Python版本、后端、任务、种子和去除敏感信息后的日志；成功、失败、部分完成都应保留真实来源。

[🐛 报告问题](https://github.com/FBddcz/Embodied-RUA-Skydive/issues) · [🧩 查看开发指南](docs/DEVELOPMENT.md)

## 📚 来源与许可

驾驶舱从 [EmbodiedJev](https://github.com/FBddcz/embodied-jev) 独立拆出，保留MIT版权与必要物理代码。**不包含其模型工作台、凭据逻辑或历史结果；原项目不是安装或运行依赖。**

基于 [MuJoCo](https://github.com/google-deepmind/mujoco)、[LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO)、[DexJoCo](https://github.com/brave-eai/dexjoco) 与 [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie)。外部资产按原许可单独下载，详见 [第三方声明](THIRD_PARTY_NOTICES.md)。
