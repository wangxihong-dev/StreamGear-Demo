# -*- coding: utf-8 -*-
"""
图像工具（architecture 3.1[2]、5.2、5.3）。

- 字节流 → Pillow 打开 → ``ImageOps.exif_transpose`` 按 EXIF Orientation 校正；
- 统一转 RGB、JPEG 归一化（quality=85, optimize=True）；
- 缩略图：``ImageOps.contain((320,320))``，quality=80；
- 四方向旋转图（0/90/180/270），不修改原图。

只做纯计算与本地落盘，不依赖 FastAPI / DB。
"""
from __future__ import annotations

import io
import uuid
from pathlib import Path
from typing import List, Tuple

import numpy as np
from PIL import Image, ImageOps

# JPEG 归一化参数（architecture 5.2）
JPEG_QUALITY = 85
# 缩略图参数
THUMBNAIL_SIZE = (320, 320)
THUMBNAIL_QUALITY = 80
# 四方向（度），解码/OCR 兜底固定顺序
ROTATIONS = (0, 90, 180, 270)


def load_image(data: bytes) -> Image.Image:
    """字节流 → EXIF 校正后的 RGB Pillow 图像。

    损坏图片由 Pillow 抛异常（UnidentifiedImageError），由上层统一转 4000/4150。
    """
    img = Image.open(io.BytesIO(data))
    if img.width * img.height > 32_000_000:
        raise ValueError("照片像素过大")
    # 按 EXIF Orientation 校正（某些手机写 3/6/8），无 EXIF 时原样返回
    img = ImageOps.exif_transpose(img)
    if img.mode != "RGB":
        img = img.convert("RGB")
    return img


def encode_jpeg(img: Image.Image, quality: int = JPEG_QUALITY) -> bytes:
    """把图像编码为 JPEG 字节（归一化落盘用）。"""
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def save_normalized_temp(data: bytes, tmp_dir: str | Path) -> Tuple[Path, Image.Image]:
    """接收字节流 → 归一化 → 写 ``{tmp_dir}/{uuid}.jpg``（不建 DB 记录）。

    返回 (临时文件路径, 校正后内存图像)。识别在内存图像上进行，
    事务提交后由 storage_service 把临时文件 os.replace 到正式路径。
    """
    tmp_path = Path(tmp_dir)
    tmp_path.mkdir(parents=True, exist_ok=True)
    img = load_image(data)
    file_path = tmp_path / f"{uuid.uuid4().hex}.jpg"
    file_path.write_bytes(encode_jpeg(img, JPEG_QUALITY))
    return file_path, img


def make_thumbnail(img: Image.Image) -> Image.Image:
    """生成 320×320 以内等比缩略图（ImageOps.contain，不放大）。"""
    return ImageOps.contain(img.copy(), THUMBNAIL_SIZE)


def save_thumbnail(img: Image.Image, path: str | Path) -> Path:
    """把缩略图以 JPEG quality=80 保存到 path。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    make_thumbnail(img).save(p, format="JPEG", quality=THUMBNAIL_QUALITY, optimize=True)
    return p


def rotate_image(img: Image.Image, angle: int) -> Image.Image:
    """按 90 的倍数旋转（顺时针，展开不裁剪），返回新图；0° 返回原图。"""
    if angle == 0:
        return img
    # PIL 的 ROTATE_* 是逆时针角度，顺时针 90 对应 ROTATE_270
    method = {
        90: Image.ROTATE_270,
        180: Image.ROTATE_180,
        270: Image.ROTATE_90,
    }[angle]
    return img.transpose(method)


def four_rotations(img: Image.Image) -> List[Tuple[int, Image.Image]]:
    """返回 [(0, 原图), (90, 图), (180, 图), (270, 图)]，均不修改原图。"""
    return [(angle, img if angle == 0 else rotate_image(img, angle)) for angle in ROTATIONS]


def to_ndarray(img: Image.Image) -> np.ndarray:
    """PIL RGB → np.ndarray（供 cv2 / pyzbar / PaddleOCR 使用）。"""
    return np.asarray(img)
