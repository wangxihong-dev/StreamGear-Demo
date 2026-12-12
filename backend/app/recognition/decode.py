# -*- coding: utf-8 -*-
"""
码解码（architecture 3.1[3][4]、3.2）。

顺序固定：先 pyzbar 条码通道，再 OpenCV QRCodeDetector 二维码通道，命中即停。

方向策略（26 张真实样本逐张标定，详见 SETUP-NOTES.md）：
- 实际只扫 0° 与 90°：一维条码对 180° 天然对称（条码上下颠倒仍可解码），
  二维码本身方向无关；90° 同时覆盖 270°（同属侧躺方向类）。
- 实测 0/90 与 0/90/180/270 在全部样本上命中完全一致，解码耗时减半；
  180/270 的漏网由后续 OCR 四方向兜底，不影响最终识别率。
- ``full_four_angles=True`` 可恢复四方向（排查/调参用）。

结果只 trim（半角/全角空格），不做大小写转换。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import cv2
import numpy as np
from PIL import Image
from pyzbar import pyzbar

from app.recognition.images import four_rotations, to_ndarray

# pyzbar 类型 → 统一 code_type
_QR_TYPES = {"QRCODE", "QR", "ZBAR_QRCODE"}

# 放大预处理的倍数（对灰度图做 CUBIC 放大，帮助小模块码）。
# 仅保留 x2：实测 1080p 样本上 x3 单次约 300ms，四张全方向再叠 OpenCV 会把
# 解码阶段拖到 3s 预算外；且物理模块过小（~2px）的标签 x3 也无法解码，故不保留。
_UPSCALE_FACTORS = (2,)


@dataclass
class DecodeHit:
    """解码命中结果。"""

    code_type: str  # barcode / qrcode
    data: str
    angle: int  # 命中方向（0/90/180/270）
    method: str  # pyzbar / opencv_qr


def _trim_code(s: str) -> str:
    """解码结果 trim 半角与全角空格，不做大小写转换（architecture 6.1）。"""
    return s.strip().strip("　").strip() if s else s


def _gray_upscale(arr: np.ndarray, factor: int) -> np.ndarray:
    """灰度 CUBIC 放大（帮助小模块码）。"""
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    return cv2.resize(gray, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)


def _from_pyzbar(symbol) -> Optional[DecodeHit]:
    raw = symbol.data.decode("utf-8", errors="ignore")
    data = _trim_code(raw)
    if not data:
        return None
    code_type = "qrcode" if symbol.type.upper() in _QR_TYPES else "barcode"
    return DecodeHit(code_type=code_type, data=data, angle=0, method="pyzbar")


def _pyzbar_scan(arr: np.ndarray) -> Optional[DecodeHit]:
    """pyzbar 单图扫描（返回第一个非空结果）。"""
    try:
        symbols = pyzbar.decode(arr)
    except Exception:  # noqa: BLE001 - 单变体失败不影响其他变体/方向
        return None
    for sym in symbols:
        hit = _from_pyzbar(sym)
        if hit is not None:
            return hit
    return None


def _opencv_qr_scan(detector: cv2.QRCodeDetector, arr: np.ndarray) -> Optional[str]:
    """OpenCV 单图二维码扫描，返回首个非空解码文本。

    以 detectAndDecodeMulti 为主（兼容单码/多码，一次调用），避免单码+多码两次检测
    在模糊/疑似 QR 上重复耗时；multi 不支持时回退单码。
    """
    if hasattr(detector, "detectAndDecodeMulti"):
        try:
            ok, texts, _, _ = detector.detectAndDecodeMulti(arr)
            if ok and texts:
                for t in texts:
                    t = _trim_code(t)
                    if t:
                        return t
        except Exception:  # noqa: BLE001
            pass
    try:
        text, _, _ = detector.detectAndDecode(arr)
        if text:
            return _trim_code(text)
    except Exception:  # noqa: BLE001
        pass
    return None


# 常规扫描方向（0/90 已覆盖全部条码/QR 形态，见模块说明）
DEFAULT_ANGLES = (0, 90)
FULL_ANGLES = (0, 90, 180, 270)


def decode_image(
    img: Image.Image,
    detector: cv2.QRCodeDetector,
    upscale_pyzbar: bool = False,
    full_four_angles: bool = False,
) -> Optional[DecodeHit]:
    """双通道解码，命中即停，未命中返回 None。

    顺序：pyzbar 各方向原图 → OpenCV QR 各方向原图。
    默认只扫 0/90（见模块说明）；``full_four_angles=True`` 恢复四方向。
    ``upscale_pyzbar=True`` 时再补一轮 pyzbar 灰度 x2（评测调参用，默认关闭：
    实测在 1080p 样本上对物理模块过小的标签无增益，却会把解码拖到 3s 预算外）。
    """
    angles = FULL_ANGLES if full_four_angles else DEFAULT_ANGLES
    rotations = four_rotations(img)
    arrays = [(angle, to_ndarray(rot)) for angle, rot in rotations if angle in angles]

    # ---- 通道 1：pyzbar（条码为主，QR 也接受）----
    for angle, arr in arrays:
        hit = _pyzbar_scan(arr)
        if hit is not None:
            hit.angle = angle
            return hit
    if upscale_pyzbar:
        for factor in _UPSCALE_FACTORS:
            for angle, arr in arrays:
                hit = _pyzbar_scan(_gray_upscale(arr, factor))
                if hit is not None:
                    hit.angle = angle
                    hit.method = f"pyzbar_x{factor}"
                    return hit

    # ---- 通道 2：OpenCV QRCodeDetector ----
    for angle, arr in arrays:
        text = _opencv_qr_scan(detector, arr)
        if text:
            return DecodeHit(code_type="qrcode", data=text, angle=angle, method="opencv_qr")
    return None


def decode_qr_image(
    img: Image.Image,
    detector: cv2.QRCodeDetector,
    angles=DEFAULT_ANGLES,
) -> Optional[DecodeHit]:
    """仅解码二维码，供线性条码全部变体失败后的兼容路径调用。"""
    for angle, rotated in four_rotations(img):
        if angle not in angles:
            continue
        text = _opencv_qr_scan(detector, to_ndarray(rotated))
        if text:
            return DecodeHit(code_type="qrcode", data=text, angle=angle, method="opencv_qr")
    return None
