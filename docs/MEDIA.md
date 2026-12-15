# 场景配图来源

## 灵巧手多场景主图

`media/dexjoco-scenes.jpg` 将微波炉与汉诺塔两项任务的外部相机、左腕相机、右腕相机并排排版。仅裁切相机区域、等比缩放和加上任务说明，没有改动物体、机器人或任务状态，也没有合成成功画面。

源图来自本项目拆分前的独立驾驶舱，在本机实际运行 DexJoCo 后截图：

- [微波炉源图](https://github.com/FBddcz/embodied-jev/blob/a5470b795b35dd7e559886d4a1fe4b669ea6d599/docs/media/skydive/dexjoco-desktop.png)：1440×1760，任务初态。
- [汉诺塔源图](https://github.com/FBddcz/embodied-jev/blob/a5470b795b35dd7e559886d4a1fe4b669ea6d599/docs/media/skydive/hanoi-assistant.jpg)：800×1066，助手有限点动后已停止；未抓取或搬运圆盘。

这张图展示已接入任务的场景与多视角，不作为当前独立包的LIBERO / DexJoCo启动验收，也不是官方Skydive任务成绩。当前包的验证状态见 [VALIDATION.md](VALIDATION.md)。

复现排版脚本为 [compose_gallery.py](../scripts/compose_gallery.py)，需要Pillow和一份含中文字符的字体。传入上述原图、字体路径与输出路径即可生成；脚本不启动仿真，也不读取隐藏状态。

## 双臂操作台配图

`media/dexjoco-cockpit.png` 裁切自上述微波炉源图，保留任务栏、三路相机、机器人反馈、左右手切换、转腕、Allegro 手指控制与会话工具。裁切区域为原图像素 `(24, 374, 1416, 1622)`，输出 1392×1248；未改动界面内容或仿真状态。

## 其他图片

- `media/panda-desktop.png`、`media/panda-mobile.png`：当前独立包真实渲染的驾驶舱页面。
- `media/meet-skydive.png`：用户提供的OpenAI介绍页截图，来源与权利说明见 [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)。
