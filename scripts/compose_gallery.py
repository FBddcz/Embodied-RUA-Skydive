"""Compose a README scene gallery from two existing cockpit screenshots."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--microwave", type=Path, required=True)
    parser.add_argument("--hanoi", type=Path, required=True)
    parser.add_argument("--font", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    microwave = Image.open(args.microwave).convert("RGB")
    hanoi = Image.open(args.hanoi).convert("RGB")
    if microwave.size != (1440, 1760) or hanoi.size != (800, 1066):
        parser.error("Expected the documented 1440x1760 and 800x1066 source screenshots")
    canvas = Image.new("RGB", (1600, 1260), "white")
    draw = ImageDraw.Draw(canvas)
    fonts = {size: ImageFont.truetype(str(args.font), size) for size in (21, 24, 28, 38, 54)}
    ink, muted, line = "#191919", "#66666c", "#e5e5e8"
    draw.text((44, 34), "Embodied RUA · Skydive", font=fonts[24], fill=muted)
    draw.text((44, 82), "双臂灵巧手，多场景探索。", font=fonts[54], fill=ink)
    draw.text((44, 155), "DexJoCo 原版场景  ·  双 Panda + Allegro  ·  每场景三路相机", font=fonts[28], fill=muted)
    draw.line((44, 211, 1556, 211), fill=line, width=2)

    def picture(source, box, position, size):
        image = ImageOps.fit(source.crop(box), size, method=Image.Resampling.LANCZOS)
        mask = Image.new("L", size)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=18, fill=255)
        canvas.paste(image, position, mask)

    scenes = [
        (44, microwave, "微波炉操作", "开门 / 放入食物 / 关门 / 按启动",
         (40, 502, 779, 1056), (799, 502, 1078, 711), (799, 763, 1078, 973)),
        (820, hanoi, "汉诺塔最后两步", "右手移动中号盘 / 左手移动小号盘",
         (21, 230, 488, 580), (21, 634, 247, 804), (262, 634, 488, 804)),
    ]
    for x, source, title, description, external, left, right in scenes:
        draw.text((x, 243), title, font=fonts[38], fill=ink)
        draw.text((x, 297), description, font=fonts[24], fill=muted)
        picture(source, external, (x, 345), (736, 552))
        draw.text((x, 912), "左腕视角", font=fonts[24], fill=muted)
        draw.text((x + 378, 912), "右腕视角", font=fonts[24], fill=muted)
        picture(source, left, (x, 952), (358, 268))
        picture(source, right, (x + 378, 952), (358, 268))
    draw.text((44, 1230), "真实仿真画面 · 前身驾驶舱实拍裁切 · 场景展示，非 Skydive 通关结果", font=fonts[21], fill=muted)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(args.output, quality=92, optimize=True)


if __name__ == "__main__":
    main()
