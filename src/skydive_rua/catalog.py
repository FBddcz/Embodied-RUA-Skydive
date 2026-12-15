from .cockpit.tasks import LIBERO_TASKS
from .cockpit.dexjoco_tasks import DEXJOCO_TASKS

BASIC_TASKS = {
    "transfer": {"name": "搬运入盘", "goal": "把红色方块放进蓝色托盘，松开夹爪并向上撤离。", "target_z": .026},
    "stack": {"name": "方块堆叠", "goal": "把红色方块叠在蓝色方块上，松开夹爪并向上撤离。", "target_z": .060},
    "barrier": {"name": "越障搬运", "goal": "越过中间的障碍，把红色方块放进蓝色托盘，松开夹爪并撤离。", "target_z": .026},
}


def catalogue():
    return {backend: {key: {"name": value["name"], "goal": value["goal"]} for key, value in entries.items()}
            for backend, entries in (("mujoco", BASIC_TASKS), ("libero", LIBERO_TASKS), ("dexjoco", DEXJOCO_TASKS))}
