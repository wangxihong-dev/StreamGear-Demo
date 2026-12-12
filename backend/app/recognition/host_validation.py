# -*- coding: utf-8 -*-
"""主机照片完整性校验：不解码资产编号、不生成普通资产记录。"""
from __future__ import annotations

from dataclasses import dataclass

from PIL import Image

from app.recognition import images as imgutil
from app.recognition.barcode import locate_complete_barcode
from app.recognition.serial import image_sharp_enough, serial_region_quality


@dataclass
class HostPhotoValidation:
    ok: bool
    message: str = ""
    barcode_box: tuple[float, float, float, float] | None = None


def _serial_region(image: Image.Image, hit) -> Image.Image | None:
    oriented = imgutil.rotate_image(image, hit.angle)
    x0, y0, x1, y1 = hit.bbox
    bw, bh = x1 - x0, y1 - y0
    width, height = oriented.size
    if bw >= bh:
        # 主机校验严格排除条码本身，只取下方序列号区域。
        box = (
            max(0, int(x0 - bw * 0.08)), max(0, int(y1 + 2)),
            min(width, int(x1 + bw * 0.08)), min(height, int(y1 + bh * 1.3)),
        )
    else:
        box = (
            max(0, int(x0 - bw * 1.3)), max(0, int(y0)),
            min(width, int(x0 - 2)), min(height, int(y1)),
        )
    if box[2] - box[0] < 20 or box[3] - box[1] < 12:
        return None
    return oriented.crop(box)


def validate_host_photo(image: Image.Image) -> HostPhotoValidation:
    """要求可定位的完整条码框、足够清晰度以及独立序列号区域。"""
    if not image_sharp_enough(image):
        return HostPhotoValidation(False, "照片模糊，请保持稳定后重新拍摄")
    hit = locate_complete_barcode(image)
    if hit is None or hit.bbox is None:
        return HostPhotoValidation(False, "未检测到完整清晰的条形码，请完整拍摄后重试")
    oriented = imgutil.rotate_image(image, hit.angle)
    width, height = oriented.size
    x0, y0, x1, y1 = hit.bbox
    if x0 < 1 or y0 < 1 or x1 > width - 1 or y1 > height - 1:
        return HostPhotoValidation(False, "条形码边缘被裁切，请完整拍摄后重试")
    serial = _serial_region(image, hit)
    if serial is None:
        return HostPhotoValidation(False, "序列号区域缺失或被裁切，请同时拍摄条码下方序列号")
    ok, message = serial_region_quality(serial)
    if not ok:
        return HostPhotoValidation(False, message)
    # 解码文本只用于证明条码完整，立即丢弃，不进入主机记录或响应。
    return HostPhotoValidation(True, barcode_box=hit.bbox)
