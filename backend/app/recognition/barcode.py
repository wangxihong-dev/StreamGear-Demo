# -*- coding: utf-8 -*-
"""ZXing-C++ 条码定位、预处理变体重试与一致性投票。

线上入口：:func:`scan_barcode`。原图只扫描一次；未得到有效结果或仅得到
错误结果时，才旋转、缩放、灰度/二值化并裁剪候选区域。不同变体的有效
输出不一致时返回 ``yellow``，绝不通过同参数循环制造伪重试。
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Iterator, Optional

import cv2
import numpy as np
import zxingcpp
from PIL import Image, ImageOps
from pyzbar import pyzbar

from app.recognition import images as imgutil

_LINEAR_FORMATS = zxingcpp.BarcodeFormat.AllLinear
_MAX_TEXT_LEN = 64


@dataclass
class BarcodeHit:
    data: str
    angle: int = 0
    method: str = "zxing_original"
    bbox: Optional[tuple[float, float, float, float]] = None
    valid: bool = True


@dataclass
class BarcodeScan:
    branch: str = "none"  # green / yellow / none
    asset_no: str = ""
    hit: Optional[BarcodeHit] = None
    attempts: int = 0
    distinct_values: list[str] = field(default_factory=list)
    methods: list[str] = field(default_factory=list)


@dataclass
class _Variant:
    name: str
    angle: int
    image: Image.Image
    scale: float = 1.0
    offset: tuple[int, int] = (0, 0)


def _clean_text(value: str) -> str:
    return (value or "").strip().strip("　").strip()


def _bbox_from_position(position, scale: float, offset: tuple[int, int]) -> Optional[tuple]:
    try:
        points = [
            (position.top_left.x, position.top_left.y),
            (position.top_right.x, position.top_right.y),
            (position.bottom_right.x, position.bottom_right.y),
            (position.bottom_left.x, position.bottom_left.y),
        ]
        xs = [p[0] / scale + offset[0] for p in points]
        ys = [p[1] / scale + offset[1] for p in points]
        box = (min(xs), min(ys), max(xs), max(ys))
        if box[2] - box[0] < 2 or box[3] - box[1] < 2:
            return None
        return box
    except Exception:  # noqa: BLE001 - 无坐标时仍可解码，只是不能供 ROI 使用
        return None


def _decode_variant(variant: _Variant, return_errors: bool = False) -> list[BarcodeHit]:
    arr = np.asarray(variant.image)
    results = zxingcpp.read_barcodes(
        arr,
        formats=_LINEAR_FORMATS,
        try_rotate=True,
        try_downscale=True,
        try_invert=True,
        return_errors=return_errors,
    )
    hits: list[BarcodeHit] = []
    for result in results:
        text = _clean_text(result.text)
        if not text or len(text) > _MAX_TEXT_LEN:
            continue
        valid = bool(result.valid) and not bool(result.error)
        hits.append(BarcodeHit(
            data=text,
            angle=variant.angle,
            method=variant.name,
            bbox=_bbox_from_position(result.position, variant.scale, variant.offset),
            valid=valid,
        ))
    return hits


def _candidate_crops(image: Image.Image, angle: int) -> list[_Variant]:
    """用条纹梯度提出少量条码 ROI，解决整图中小条码/透视条码漏检。"""
    arr = np.asarray(image)
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    height, width = gray.shape
    grad_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=-1)
    grad_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=-1)
    gradient = cv2.subtract(grad_x, grad_y)
    gradient = cv2.convertScaleAbs(gradient)
    gradient = cv2.GaussianBlur(gradient, (9, 9), 0)
    _, binary = cv2.threshold(gradient, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    kernel_width = max(15, min(51, width // 30))
    binary = cv2.morphologyEx(
        binary, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_width, 7))
    )
    binary = cv2.dilate(binary, None, iterations=2)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    candidates = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if w < 40 or h < 12 or w / max(h, 1) < 2.2:
            continue
        if w * h < width * height * 0.0008:
            continue
        candidates.append((w * h, x, y, w, h))
    variants: list[_Variant] = []
    for _, x, y, w, h in sorted(candidates, reverse=True)[:3]:
        pad_x = max(8, int(w * 0.12))
        pad_y = max(8, int(h * 0.35))
        x0, y0 = max(0, x - pad_x), max(0, y - pad_y)
        x1, y1 = min(width, x + w + pad_x), min(height, y + h + pad_y)
        crop = image.crop((x0, y0, x1, y1))
        variants.append(_Variant(f"zxing_roi_{angle}", angle, crop, offset=(x0, y0)))
        variants.append(_Variant(
            f"zxing_roi_{angle}_x2", angle,
            crop.resize((crop.width * 2, crop.height * 2), Image.Resampling.BICUBIC),
            scale=2.0, offset=(x0, y0),
        ))
    return variants


def _preprocessed_variants(image: Image.Image) -> Iterator[_Variant]:
    # ZXing 自身已覆盖 180° 与反色；只补充真正改变输入的 0/90° 灰度、
    # 放大、二值化和最佳条码 ROI，避免近重复变体拖慢失败回退。
    for angle in (0, 90):
        rotated = imgutil.rotate_image(image, angle)
        gray = ImageOps.autocontrast(rotated.convert("L"))
        yield _Variant(f"zxing_gray_{angle}", angle, gray)
        enlarged = gray.resize((gray.width * 2, gray.height * 2), Image.Resampling.BICUBIC)
        yield _Variant(f"zxing_gray_{angle}_x2", angle, enlarged, scale=2.0)
        arr = np.asarray(gray)
        _, otsu = cv2.threshold(arr, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        yield _Variant(f"zxing_otsu_{angle}", angle, Image.fromarray(otsu))
        yield from _candidate_crops(rotated, angle)[:2]


def _legacy_pyzbar(image: Image.Image) -> list[BarcodeHit]:
    """保留旧引擎作最后兼容证据；ZXing 全部变体失败后才调用。"""
    hits: list[BarcodeHit] = []
    for angle in (0, 90):
        rotated = imgutil.rotate_image(image, angle)
        try:
            symbols = pyzbar.decode(np.asarray(rotated))
        except Exception:  # noqa: BLE001
            continue
        for symbol in symbols:
            if symbol.type.upper() in {"QRCODE", "QR", "ZBAR_QRCODE"}:
                continue
            text = _clean_text(symbol.data.decode("utf-8", errors="ignore"))
            if text:
                hits.append(BarcodeHit(text, angle, "pyzbar_compat", None, True))
    return hits


def scan_barcode(image: Image.Image, include_legacy: bool = True) -> BarcodeScan:
    """条码优先扫描：原图一次，必要时有效变体重试并投票。"""
    original = _Variant("zxing_original", 0, image)
    original_results = _decode_variant(original, return_errors=True)
    valid = [hit for hit in original_results if hit.valid]
    if valid:
        hit = valid[0]
        values = sorted({item.data for item in valid})
        branch = "green" if len(values) == 1 else "yellow"
        return BarcodeScan(branch, hit.data, hit, 1, values, [hit.method])

    hits: list[BarcodeHit] = []
    methods = [item.name for item in [original]]
    attempts = 1
    for variant in _preprocessed_variants(image):
        attempts += 1
        methods.append(variant.name)
        variant_hits = [hit for hit in _decode_variant(variant) if hit.valid]
        hits.extend(variant_hits)

    if not hits and include_legacy:
        legacy = _legacy_pyzbar(image)
        attempts += 1
        methods.append("pyzbar_compat")
        hits.extend(legacy)

    if not hits:
        location_hit = next((hit for hit in original_results if hit.bbox is not None), None)
        return BarcodeScan("none", hit=location_hit, attempts=attempts, methods=methods)

    counts = Counter(hit.data for hit in hits)
    distinct = sorted(counts)
    best_data = max(counts, key=lambda value: (counts[value], -len(value)))
    best_hit = next(hit for hit in hits if hit.data == best_data)
    if len(distinct) > 1:
        return BarcodeScan("yellow", best_data, best_hit, attempts, distinct, methods)
    if counts[best_data] >= 2 or best_hit.method == "pyzbar_compat":
        return BarcodeScan("green", best_data, best_hit, attempts, distinct, methods)
    # 只有一个变体可读：没有分歧，但证据不足，进入人工确认而非直接入库。
    return BarcodeScan("yellow", best_data, best_hit, attempts, distinct, methods)


def locate_complete_barcode(image: Image.Image) -> Optional[BarcodeHit]:
    """主机完整性专用：必须得到有效 ZXing 解码和非退化完整条码框。"""
    scan = scan_barcode(image, include_legacy=False)
    hit = scan.hit
    if scan.branch not in {"green", "yellow"} or hit is None or hit.bbox is None:
        return None
    x0, y0, x1, y1 = hit.bbox
    if x1 - x0 < 20 or y1 - y0 < 10:
        return None
    return hit
