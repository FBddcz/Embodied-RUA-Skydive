<div align="center">

# 🪂 Embodied RUA · Skydive

### 行知：面向 Skydive 的多任务机器人操作平台

**👀 看屏操控 · 🦾 单臂与灵巧手 · 🧪 多任务评测接入 · 🧩 按需安装与二次开发**

A **Skydive robotics** playground for screen-based **robot use** across **MuJoCo, LIBERO and DexJoCo**. Explore simulated tasks through live cameras and interactive controls, then extend the platform with your own environments.

[![快速开始](https://img.shields.io/badge/🚀_GET_STARTED-启动任务平台-237b55?style=for-the-badge)](#quickstart)
[![二次开发](https://img.shields.io/badge/🧩_BUILD_ON_IT-接入你的任务-7358b8?style=for-the-badge)](docs/DEVELOPMENT.md)

[![Stars](https://img.shields.io/github/stars/FBddcz/Embodied-RUA-Skydive?style=flat&color=f4b942)](https://github.com/FBddcz/Embodied-RUA-Skydive/stargazers)
[![License: MIT](https://img.shields.io/badge/License-MIT-5c7cfa.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MuJoCo](https://img.shields.io/badge/Physics-MuJoCo-08a88a)](https://mujoco.org/)

[🎛️ 操作台](#cockpit) · [🗂️ 任务清单](#tasks) · [🚀 快速开始](#quickstart) · [🎮 怎么操作](#controls) · [🧩 二次开发](#development) · [⭐ Star 曲线](#stars)

<p align="center">
  <a href="docs/media/dexjoco-scenes.jpg"><img src="docs/media/dexjoco-scenes.jpg" alt="DexJoCo 双臂灵巧手场景：微波炉、汉诺塔及左右腕视角" width="62%" align="middle" /></a>
  <a href="https://openai.com/index/meet-skydive/"><img src="docs/media/meet-skydive.png" alt="OpenAI Meet Skydive 介绍页" width="30%" align="middle" /></a>
</p>

**🖐️ 双 Panda＋Allegro · 🍽️ 微波炉操作 · 🧩 汉诺塔 · 📷 三路视角**

[📷 场景图](docs/MEDIA.md) · [🪂 OpenAI · Meet Skydive](https://openai.com/index/meet-skydive/)

**行而有据，知而能行。**

如果这个平台对你有帮助，欢迎点一颗 **⭐ Star**，一起接任务、接环境、探索机器人操作！

</div>

## ✨ 从电脑操作，到机器人操作

**行知把多任务仿真环境放进同一张浏览器操作台。** 面向 Skydive 的看屏操作方式，提供实时相机、可点击控件与任务反馈，也支持直接用鼠标和键盘体验。

- 🦾 **从夹爪到灵巧手**：基础 Panda、LIBERO 日用品场景，以及 DexJoCo 双 Panda＋Allegro 四指手。
- 📷 **从多个视角观察**：外部相机看全局，腕部相机看近处；双手场景提供外部＋左右腕三路画面。
- 🎛️ **直接控制动作**：选择移动步长，沿 XYZ 点动、转腕、开合夹爪，或逐指调整灵巧手。
- 🗂️ **用同一套流程探索任务**：选任务、设种子、观察、执行、检查结果，并导出本轮记录。
- 📦 **需要什么，安装什么**：按需准备后端资产与运行环境，从单个任务开始。
- 🧩 **接入自己的研究流程**：注册新任务，实现 `RobotBackend`，把单轮结果接入评测与分析工具。

<a id="cockpit"></a>

## 🎛️ 操作台：左侧看现场，右侧做动作

白底操作台把**任务、相机、控制和反馈**放在同一屏。切换后端时沿用相同布局，夹爪、转腕或灵巧手控件随机器人类型显示。

<p align="center">
  <a href="docs/media/dexjoco-cockpit.png"><img src="docs/media/dexjoco-cockpit.png" alt="DexJoCo 双臂 Allegro 操作台：三路相机、左右手切换、转腕与逐指控制" width="760" /></a>
</p>

| 界面区域 | 在这里做什么 |
| --- | --- |
| 📋 **顶部任务栏** | 查看任务目标，切换当前后端的任务 |
| 👀 **左侧观察区** | 用外部主视角观察场景，结合腕部视角对齐末端与物体 |
| 🕹️ **右侧控制区** | 取得控制权、选择步长、平移和转腕；双臂场景可切换左右手 |
| 🖐️ **灵巧手面板** | 切换张开／收拢手型，逐指屈伸，展开 16 关节微调 |
| 📡 **状态与反馈** | 查看末端位置、夹爪或手指状态、动作执行反馈与环境判定结果 |
| 🔁 **会话工具** | 设置种子、重置任务、导出本轮 JSON；顶部可一键停止运动 |

点击 **「复制 Skydive 操控说明」**，即可把当前页面的操作方式交给 Skydive。也可以先手动点几步，熟悉相机视角与世界坐标方向。

[📱 查看窄屏布局](docs/media/panda-mobile.png) · [📖 完整操作说明](docs/USAGE.md)

<a id="tasks"></a>

## 🗂️ 3 类后端，12 项任务

| 后端 | 当前任务 | 机器人与观察 |
| --- | --- | --- |
| 📦 **MuJoCo 基础环境** | 搬运入盘、方块堆叠、越障搬运，共 3 项 | 单 Panda · 外部＋腕部双相机 |
| 🗄️ **LIBERO** | 抽屉收纳、杯子入微波炉、食品入篮、双杯摆盘等，共 7 项 | 单 Panda · 原版场景与双相机 |
| 🖐️ **DexJoCo** | 微波炉操作、汉诺塔最后两步，共 2 项 | 双 Panda＋Allegro · 外部＋左右腕三相机 |

同一实例可切换所属后端的任务；不同后端分别启动。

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

也可用命令查看任务目录：

```bash
skydive-rua tasks
```

</details>

<a id="quickstart"></a>

## 🚀 快速上手

**准备 Python 3.11+ 和 Git。** 推荐安装 [uv](https://docs.astral.sh/uv/)，供可选后端自动准备 Python 3.11 / 3.12。页面随 Python 服务启动，无需前端构建。

### 1️⃣ 克隆仓库

```bash
git clone --depth 1 https://github.com/FBddcz/Embodied-RUA-Skydive.git
```

```bash
cd Embodied-RUA-Skydive
```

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

Windows 环境配置与渲染要求见[安装说明](docs/USAGE.md)。

</details>

### 3️⃣ 选一个环境，准备一次即可

**📦 基础 Panda：从搬运与堆叠开始**

```bash
python -I scripts/setup_panda.py
```

```bash
skydive-rua serve --backend mujoco --task transfer --open
```

**🗄️ LIBERO：探索抽屉、微波炉和日用品**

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

> 💡 安装一次，之后直接运行对应的 `serve` 命令。只用 DexJoCo，就只需准备 DexJoCo 的资产与环境。

| 按需选择 | 资产目录 | 运行环境 | 资产下载量 |
| --- | --- | --- | --- |
| 基础 Panda | `.sim/Panda` | 基础 `.venv` | 约 33 MiB |
| LIBERO | `.sim/LIBERO` | `.venv-libero` | 约 416 MiB |
| DexJoCo | `.sim/DexJoCo` | `.venv-dexjoco` | 约 132 MiB |

首次准备会下载固定版本的场景资产与 Python 依赖，后续启动复用本地环境。更多配置见[使用指南](docs/USAGE.md)。

<a id="controls"></a>

## 🎮 看见现场，再决定下一步

1. **📷 观察现场**：等待外部与腕部相机加载，读清当前任务目标。
2. **📋 交给 Skydive**：复制页面上的操控说明，连同任务目标交给 Skydive。
3. **🕹️ 开始操作**：取得控制权并点击「开始操控」，执行一个动作后，结合新画面和反馈决定下一步。
4. **📁 保存结果**：停止后导出本轮 JSON，再切换任务或重置新一轮。

| 控制 | 方式 |
| --- | --- |
| 📐 平移 | 世界坐标 XYZ，2 / 10 / 40 mm 目标增量 |
| 🔄 旋转 | LIBERO / DexJoCo 每次 5° 世界轴转腕 |
| ✊ 夹爪 | 张开、闭合，结合画面与接触反馈调整 |
| 🖐️ Allegro | 左右手选择、固定手型、逐指屈伸与 16 关节微调 |
| ⌨️ 快捷键 | A/D、S/W、Q/E 对应 XYZ，F/G 控制开合，Esc 停止 |
| 🛑 停止 | 保持当前反馈位置与手指姿态，仿真物理继续运行 |

操作台采用单页面控制权与逐动作执行；画面过期或连接中断时自动停止运动。具体按键、反馈字段与恢复方式见[操作说明](docs/USAGE.md)。

<a id="development"></a>

## 🧩 接任务、接环境、接自己的评测流程

| 你想做什么 | 从哪里开始 |
| --- | --- |
| 🗂️ 增加 LIBERO / DexJoCo 任务 | 注册任务目录，配置初始化、相机与原版成功判据 |
| 🔌 接入自己的环境 | 实现 `RobotBackend`，适配相机、本体反馈、动作控件与启动入口 |
| 📋 组织多任务评测 | 固定版本、任务、种子与预算，将单轮 JSON 接入自己的调度与汇总 |

平台以单轮交互会话为基础，把任务配置、动作执行与结果导出连接起来。你可以复用现有操作台，也可以围绕自己的机器人和任务扩展控件。

[🛠️ 二次开发指南](docs/DEVELOPMENT.md) · [🧪 兼容性与测试说明](docs/VALIDATION.md)

## 🤝 一起把机器人任务接进来

欢迎贡献新任务、后端适配和使用体验。反馈问题时，请附上系统、Python 版本、后端、任务与复现步骤，方便定位。

[🐛 报告问题](https://github.com/FBddcz/Embodied-RUA-Skydive/issues) · [🧩 查看开发指南](docs/DEVELOPMENT.md)

<a id="stars"></a>

## ⭐ Star History

喜欢这个项目，欢迎 Star，让更多对 Skydive 与机器人操作感兴趣的人找到它。

<p align="center">
  <a href="https://www.star-history.com/#FBddcz/Embodied-RUA-Skydive&amp;Date">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=FBddcz/Embodied-RUA-Skydive&amp;type=Date&amp;theme=dark" />
      <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=FBddcz/Embodied-RUA-Skydive&amp;type=Date" />
      <img alt="Embodied-RUA-Skydive GitHub Star 数量随时间的变化" src="https://api.star-history.com/svg?repos=FBddcz/Embodied-RUA-Skydive&amp;type=Date" width="720" />
    </picture>
  </a>
</p>

## 📚 致谢与许可

基于 [MuJoCo](https://github.com/google-deepmind/mujoco)、[LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO)、[DexJoCo](https://github.com/brave-eai/dexjoco) 与 [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie) 构建，感谢开源社区。

代码采用 [MIT License](LICENSE)。场景资产与图片的许可、来源见[第三方声明](THIRD_PARTY_NOTICES.md)和[媒体说明](docs/MEDIA.md)。
