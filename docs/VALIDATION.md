# 独立版本验证

验证对象是当前 `skydive_rua` 包，不将原项目的实测结果直接算作独立包通过。

| 项目 | 当前结果 |
| --- | --- |
| 独立Python环境安装 | 完成；原 `embodied_jev` 包未安装 |
| Python测试 | 118项通过；1条上游HTTPX/Starlette弃用警告 |
| 基础Panda真实启动 | 完成，本机OpenGL，外部/腕部640×480双相机 |
| 基础Panda浏览器回归 | 9项通过，6项其他后端用例按配置跳过 |
| CLI任务目录 | 3类后端、12项任务；列目录不导入MuJoCo |
| 构建与分发 | wheel与源码包构建通过；不含模型资产、虚拟环境或原包 |
| Panda资产 | 69个固定版本文件校验后复制到独立缓存，不依赖原项目路径 |
| LIBERO安装 | 1084个文件校验后复制，独立Python 3.11环境安装完成 |
| DexJoCo安装 | 690个文件校验后复制，独立Python 3.12环境安装完成 |
| 独立LIBERO / DexJoCo真实启动 | 被当前工具权限拒绝，未绕过，未完成验收 |
| 官方Skydive客户端 | 未实测，不报告自主成功率 |

浏览器回归覆盖页面点动、双相机、停止、导出、控制权互斥、重置后的心跳、关页停止、桌面/笔记本/平板/手机布局与操控说明复制。

[独立页面桌面截图](media/panda-desktop.png) · [独立页面窄屏截图](media/panda-mobile.png)

## 本机复现

基础环境，先按[安装说明](USAGE.md)准备Panda资产，再在独立服务上测试：

```bash
python -m pytest -q
```

```bash
COCKPIT_TEST_BACKEND=mujoco COCKPIT_TEST_URL=http://127.0.0.1:8191 RUA_TEST_CHANNEL=chrome npm run test:ui
```

这里8191是本次验证实例端口，默认用户启动端口仍为8091。浏览器测试会重置其目标实例，不能用于正在正式评测的会话。

独立LIBERO / DexJoCo启动需要另行批准当前受限的启动动作，或由用户自行从本项目根目录运行文档命令。它们的离线映射测试已经通过，但这不能替代新项目的真实渲染验收。
