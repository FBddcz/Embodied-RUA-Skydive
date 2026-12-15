"""Pinned optional DexJoCo task catalogue; no imports from the external environment."""

DEXJOCO_REVISION = "1f877edf4ff00e5ae6ab2afc1083e0e8db01ad6a"
DEXJOCO_TASKS = {
    "microwave": {
        "name": "双手微波炉操作",
        "goal": "打开微波炉门，放入食物，关门并按启动按钮。",
        "module": "bimanual_microwave_cook",
        "class": "BimanualMicrowaveCookEnv",
    },
    "hanoi": {
        "name": "双手汉诺塔最后两步",
        "goal": "右手将中号盘从中柱移到右柱，再用左手将小号盘从左柱移到右柱。",
        "module": "bimanual_hanoi",
        "class": "BimanualHanoiEnv",
    },
}
FINGERS = (("index", "食指", "ff"), ("middle", "中指", "mf"),
           ("ring", "无名指", "rf"), ("thumb", "拇指", "th"))
HAND_JOINTS = [{"id": index * 4 + joint, "name": f"{label} J{joint}"}
               for index, (_, label, _) in enumerate(FINGERS) for joint in range(4)]
