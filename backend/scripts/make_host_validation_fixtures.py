# -*- coding: utf-8 -*-
"""生成主机完整性验收图：完整 Code128 + 序列号，以及裁切缺框版本。"""
from pathlib import Path
import sys

import numpy as np
import zxingcpp
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.recognition.host_validation import validate_host_photo  # noqa: E402


def make_complete() -> Image.Image:
    code = zxingcpp.create_barcode("2091070414", zxingcpp.BarcodeFormat.Code128)
    barcode = Image.fromarray(np.asarray(zxingcpp.write_barcode_to_image(
        code, scale=4, add_hrt=False, add_quiet_zones=True
    ))).convert("RGB")
    canvas = Image.new("RGB", (max(1200, barcode.width + 240), barcode.height + 420), "white")
    x = (canvas.width - barcode.width) // 2
    canvas.paste(barcode, (x, 100))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arial.ttf", 42)
    except OSError:
        font = ImageFont.load_default()
    text = "SERIAL 2091070414"
    box = draw.textbbox((0, 0), text, font=font)
    draw.text(((canvas.width - (box[2] - box[0])) / 2, 130 + barcode.height),
              text, fill="black", font=font)
    return canvas


def main() -> None:
    out = Path(__file__).resolve().parents[2] / "qa"
    out.mkdir(parents=True, exist_ok=True)
    complete = make_complete()
    complete_path = out / "host_complete.png"
    complete.save(complete_path)
    # 按真实条码框裁掉右侧 35%，保留部分标签，模拟“看见条码但不完整”。
    complete_result = validate_host_photo(complete)
    if complete_result.barcode_box is None:
        raise RuntimeError("完整验收图未生成可定位条码框")
    x0, _, x1, _ = complete_result.barcode_box
    incomplete = complete.crop((0, 0, int(x0 + (x1 - x0) * 0.65), complete.height))
    incomplete_path = out / "host_incomplete.png"
    incomplete.save(incomplete_path)
    for path in (complete_path, incomplete_path):
        result = validate_host_photo(Image.open(path))
        print(path.name, "ok=", result.ok, "message=", result.message)


if __name__ == "__main__":
    main()
