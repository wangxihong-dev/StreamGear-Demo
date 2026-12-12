# -*- coding: utf-8 -*-
"""条码下方序列号 ROI 与主机照片区域质量检测。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np
from PIL import Image

from app.recognition import images as imgutil
from app.recognition.barcode import BarcodeHit


@dataclass
class SerialRoi:
    image: Image.Image
    angle: int
    direct: bool
    name: str


def _crop(image: Image.Image, box: tuple[int, int, int, int]) -> Optional[Image.Image]:
    width, height = image.size
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(width, x1), min(height, y1)
    if x1 - x0 < 20 or y1 - y0 < 12:
        return None
    return image.crop((x0, y0, x1, y1))


def serial_rois(image: Image.Image, hit: Optional[BarcodeHit]) -> list[SerialRoi]:
    """优先返回条码下方的序列号局部图；无定位时返回局部候选区而非整图。"""
    if hit is not None and hit.bbox is not None:
        oriented = imgutil.rotate_image(image, hit.angle)
        x0, y0, x1, y1 = hit.bbox
        width, height = oriented.size
        bw, bh = max(1.0, x1 - x0), max(1.0, y1 - y0)
        rois: list[SerialRoi] = []
        if bw >= bh:
            pad_x, pad_y = int(bw * 0.12), max(4, int(bh * 0.16))
            # 序列号通常紧邻条码下方，框高约为条码高的 0.5~1.2 倍。
            boxes = [
                (int(x0 - pad_x), int(y1 - pad_y), int(x1 + pad_x), int(y1 + bh * 1.25)),
                (int(x0 - pad_x * 2), int(y1 - pad_y), int(x1 + pad_x * 2), int(y1 + bh * 2.0)),
            ]
        else:
            # 未旋正且条码竖直时，序列号在条码阅读方向的“下方”（图像左侧或右侧）。
            pad = max(4, int(bw * 0.2))
            boxes = [
                (int(x0 - bw * 1.4), int(y0 - pad), int(x1 + pad), int(y1 + pad)),
                (int(x0 - pad), int(y0 - pad), int(x1 + bw * 1.4), int(y1 + pad)),
            ]
        for idx, box in enumerate(boxes):
            crop = _crop(oriented, box)
            if crop is not None:
                rois.append(SerialRoi(crop, hit.angle, True, f"serial_{idx + 1}"))
        if rois:
            return rois

    # 无可用条码坐标：仅在画面中央局部区域做文本检测，不再整图 OCR。
    # EXIF 校正后的横图若文字侧躺，优先 90°；竖图上下颠倒优先 180°。
    # 两次局部识别仍无十位编码即交橙分支，避免低质量照片跑完四方向拖慢队列。
    angles = (0, 90) if image.width >= image.height else (0, 180)
    fallback: list[SerialRoi] = []
    for angle in angles:
        rotated = imgutil.rotate_image(image, angle)
        width, height = rotated.size
        crop = _crop(rotated, (
            int(width * 0.08), int(height * 0.18),
            int(width * 0.92), int(height * 0.82),
        ))
        if crop is not None:
            fallback.append(SerialRoi(crop, angle, False, f"local_{angle}"))
    return fallback


def serial_region_quality(roi: Image.Image) -> tuple[bool, str]:
    """不识别文字，只判断序列号区域是否存在足够且清晰的墨迹/边缘。"""
    arr = np.asarray(roi.convert("L"))
    if arr.size == 0:
        return False, "序列号区域为空"
    std = float(arr.std())
    dark_ratio = float((arr < 150).mean())
    edge_density = float((cv2.Canny(arr, 80, 180) > 0).mean())
    if std < 12.0 or dark_ratio < 0.003 or edge_density < 0.01:
        return False, "未检测到清晰的序列号区域，请完整拍摄条码及下方序列号"
    return True, ""


def image_sharp_enough(image: Image.Image) -> bool:
    arr = np.asarray(image.convert("L"))
    # 限制检测尺寸，避免主机完整性校验本身成为性能瓶颈。
    if max(arr.shape) > 1280:
        scale = 1280 / max(arr.shape)
        arr = cv2.resize(arr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(arr, cv2.CV_64F).var()) >= 18.0
