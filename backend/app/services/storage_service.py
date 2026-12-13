# -*- coding: utf-8 -*-
"""
照片存储（architecture 5.1~5.3）。

- 临时文件：``uploads/.tmp/{uuid}.jpg``（识别前落盘，不建记录）；
- 正式路径：``uploads/{batch_date}/{room_id}/{record_id}_{uuid}.jpg``；
- 缩略图：``{record_id}_{uuid}_thumb.jpg``；损坏图：``_dmg{序号}.jpg`` 及 ``_dmg{序号}_thumb.jpg``；
- 事务提交后才 ``os.replace`` 原子移动；橙/409/异常统一删临时文件，
  保证"有记录必有文件、无记录无文件"。
"""
from __future__ import annotations

import io
import os
import uuid
from datetime import date
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image, ImageOps

from app.core.config import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_IMAGE_MEDIA,
    UPLOAD_MAX_BYTES,
    get_settings,
)
from app.core.response import (
    CODE_FILE_TOO_LARGE,
    CODE_UNSUPPORTED_MEDIA,
    BusinessError,
)
from app.recognition import images as imgutil


def _root() -> Path:
    return get_settings().upload_path


def tmp_dir() -> Path:
    p = _root() / ".tmp"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _host_dir(batch_date: date, room_id: int) -> Path:
    p = _root() / "hosts" / _date_dir(batch_date) / str(room_id)
    p.mkdir(parents=True, exist_ok=True)
    return p


def validate_image_upload(
    size: int, filename: Optional[str], content_type: Optional[str]
) -> str:
    """统一大小/格式校验（4130/4150），返回小写扩展名（含点）。

    所有上传照片共用同一套 12MB / jpg,jpeg,png 口径（api-contract 1.5）。
    """
    if size is not None and size > UPLOAD_MAX_BYTES:
        raise BusinessError(CODE_FILE_TOO_LARGE, "照片过大，请压缩后重传")
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise BusinessError(CODE_UNSUPPORTED_MEDIA, "仅支持 jpg/png 照片")
    allowed_media = set(ALLOWED_IMAGE_MEDIA) | {"application/octet-stream"}
    if content_type and content_type.lower() not in allowed_media:
        raise BusinessError(CODE_UNSUPPORTED_MEDIA, "仅支持 jpg/png 照片")
    return ext


def _date_dir(batch_date: date) -> str:
    return batch_date.strftime("%Y%m%d")


def save_temp(data: bytes, quality: int = imgutil.JPEG_QUALITY) -> Tuple[Path, Image.Image, str]:
    """接收字节 → 归一化 JPEG → 写临时文件，返回 (临时路径, 校正后图像, uuid)。"""
    file_uuid = uuid.uuid4().hex
    path = tmp_dir() / f"{file_uuid}.jpg"
    image = imgutil.load_image(data)
    try:
        path.write_bytes(imgutil.encode_jpeg(image, quality))
    except OSError:
        cleanup_temp(path)
        raise
    return path, image, file_uuid


def save_host_original(data: bytes) -> Tuple[Path, Image.Image, str]:
    """保留 JPEG/PNG 文件字节，仅为手机列表解码一张小预览图。"""
    with Image.open(io.BytesIO(data), formats=("JPEG", "PNG")) as source:
        suffix = ".jpg" if source.format == "JPEG" else ".png"
        pixel_limit = 64_000_000 if source.format == "JPEG" else 32_000_000
        if source.width * source.height > pixel_limit:
            raise ValueError("照片像素过大")
        source.draft("RGB", imgutil.THUMBNAIL_SIZE)
        source.thumbnail(imgutil.THUMBNAIL_SIZE, Image.Resampling.LANCZOS)
        preview = ImageOps.exif_transpose(source).convert("RGB")
    file_uuid = uuid.uuid4().hex
    temp = tmp_dir() / f"{file_uuid}{suffix}"
    try:
        temp.write_bytes(data)
    except OSError:
        cleanup_temp(temp)
        raise
    return temp, preview, file_uuid


def save_temp_bytes(data: bytes) -> Path:
    """损坏照片等附属图：归一化后写临时文件（返回路径，uuid 由文件名体现）。"""
    path = tmp_dir() / f"{uuid.uuid4().hex}.jpg"
    image = imgutil.load_image(data)
    path.write_bytes(imgutil.encode_jpeg(image))
    return path


def cleanup_temp(path: Optional[Path]) -> None:
    """删除临时文件（忽略不存在/失败，避免异常覆盖主流程异常）。"""
    if path is None:
        return
    try:
        if path.exists():
            os.remove(path)
    except OSError:
        pass


def cleanup_temp_many(paths: List[Optional[Path]]) -> None:
    for p in paths:
        cleanup_temp(p)


def _final_dir(batch_date: date, room_id: int) -> Path:
    p = _root() / _date_dir(batch_date) / str(room_id)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _to_rel(path: Path) -> str:
    """upload 根下的相对路径（DB 存储值，POSIX 风格）。"""
    return path.relative_to(_root()).as_posix()


def finalize_tag_photo(
    temp_path: Path,
    image: Image.Image,
    batch_date: date,
    room_id: int,
    record_id: int,
    file_uuid: str,
) -> Tuple[str, str]:
    """事务提交后原子移动标签照片并生成缩略图，返回 (相对原图路径, 相对缩略图路径)。"""
    target_dir = _final_dir(batch_date, room_id)
    final_path = target_dir / f"{record_id}_{file_uuid}.jpg"
    thumb_path = target_dir / f"{record_id}_{file_uuid}_thumb.jpg"
    os.replace(temp_path, final_path)  # 同盘 rename，原子操作
    imgutil.save_thumbnail(image, thumb_path)
    return _to_rel(final_path), _to_rel(thumb_path)


def finalize_host_photo(
    temp_path: Path,
    image: Image.Image,
    batch_date: date,
    room_id: int,
    host_photo_id: int,
    file_uuid: str,
) -> Tuple[str, str]:
    """主机照片独立目录保存，文件名使用 host_photo_id，不占用资产记录 id。"""
    target_dir = _host_dir(batch_date, room_id)
    final_path = target_dir / f"{host_photo_id}_{file_uuid}{temp_path.suffix}"
    thumb_path = target_dir / f"{host_photo_id}_{file_uuid}_thumb.jpg"
    os.replace(temp_path, final_path)
    image.save(thumb_path, format="JPEG", quality=imgutil.THUMBNAIL_QUALITY)
    return _to_rel(final_path), _to_rel(thumb_path)


def finalize_damage_files(
    temp_paths: List[Path],
    batch_date: date,
    room_id: int,
    record_id: int,
    file_uuid: str,
) -> Tuple[List[str], List[str]]:
    """事务提交后原子移动损坏照片并生成缩略图，返回 (原图相对路径数组, 缩略图数组)。"""
    target_dir = _final_dir(batch_date, room_id)
    photos: List[str] = []
    thumbs: List[str] = []
    for idx, temp in enumerate(temp_paths, start=1):
        final_path = target_dir / f"{record_id}_{file_uuid}_dmg{idx}.jpg"
        thumb_path = target_dir / f"{record_id}_{file_uuid}_dmg{idx}_thumb.jpg"
        os.replace(temp, final_path)
        with Image.open(final_path) as im:
            im.load()
            imgutil.save_thumbnail(im, thumb_path)
        photos.append(_to_rel(final_path))
        thumbs.append(_to_rel(thumb_path))
    return photos, thumbs


def delete_files(rel_paths: Optional[List[str]]) -> None:
    """按相对路径删除磁盘文件（取消损坏时用；失败静默并由日志记录）。"""
    if not rel_paths:
        return
    root = _root()
    for rel in rel_paths:
        for p in (root / rel, root / rel.replace(".jpg", "_thumb.jpg")):
            try:
                if p.exists():
                    os.remove(p)
            except OSError:
                pass


def absolute_path(rel_path: str) -> Path:
    """相对路径 → 磁盘绝对路径（导出内嵌缩略图用）。"""
    return _root() / rel_path
