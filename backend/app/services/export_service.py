# -*- coding: utf-8 -*-
"""导出：盘点表设备/无码/主机照片同表；重复与损坏清单保持原业务口径。"""
from __future__ import annotations

import io
import zipfile
from typing import List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from PIL import Image
from sqlalchemy.orm import Session

from app.core.response import BusinessError
from app.db.models.device_record import DeviceRecord
from app.db.models.host_photo import HostPhoto
from app.repositories import host_photo_repo, record_repo, room_repo
from app.services import storage_service

ROOM_TYPE_LABEL = {"live_room": "直播间", "storage": "库房", "other": "其他"}
STOCKTAKE_HEADERS = ["房间名称", "房间类型", "楼层", "资产编码", "设备照片"]
HOST_HEADERS = ["房间名称", "房间类型", "楼层", "拍摄时间", "主机照片"]
DUPLICATE_HEADERS = [
    "资产编号", "涉及房间名称", "房间类型", "各房间拍照人",
    "各房间拍照时间", "标签照片（缩略图）",
]
DAMAGE_HEADERS = [
    "房间名称", "房间类型", "楼层", "资产编号", "资产类型",
    "资产名称", "损坏照片缩略图", "损坏描述", "责任人", "拍照时间",
]
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _dt(value) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else ""


def _room_name_of(record: DeviceRecord, room_map: dict) -> str:
    return record.room_name_snapshot or (
        room_map.get(record.room_id).room_name if room_map.get(record.room_id) else ""
    )


def _room_type_of(record: DeviceRecord, room_map: dict) -> str:
    room = room_map.get(record.room_id)
    rt = room.room_type if room else record.room_type
    return ROOM_TYPE_LABEL.get(rt, rt or "")


def _floor_of(record: DeviceRecord, room_map: dict):
    room = room_map.get(record.room_id)
    return room.floor if room else record.floor


def _autosize(ws, widths: List[int]) -> None:
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width


def _style_header(ws, row: int) -> None:
    for cell in ws[row]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="E8EEF7")
        cell.alignment = Alignment(horizontal="center", vertical="center")


def _embed_thumb(ws, row_idx: int, col_idx: int,
                 thumb_rel: Optional[str], height_px: int = 130) -> None:
    """重复/损坏清单沿用原缩略图布局，文件缺失不中断其他清单。"""
    if not thumb_rel:
        return
    try:
        path = storage_service.absolute_path(thumb_rel)
        if not path.exists():
            return
        img = XLImage(str(path))
        img.height = height_px
        img.width = int(height_px * 1.5)
        ws.add_image(img, f"{get_column_letter(col_idx)}{row_idx + 1}")
        ws.row_dimensions[row_idx + 1].height = height_px * 0.78
    except Exception:
        pass


def _embed_stock_photo(ws, row: int, col: int, rel_path: Optional[str]) -> bool:
    """生成最长边 320px 的 JPEG 内存缩略图并嵌入，保持原始宽高比。"""
    if not rel_path:
        return False
    path = storage_service.absolute_path(rel_path)
    if not path.exists():
        return False
    try:
        with Image.open(path) as source:
            source.load()
            image = source.convert("RGB")
            image.thumbnail((320, 320), Image.Resampling.LANCZOS)
            width, height = image.size
            stream = io.BytesIO()
            image.save(stream, format="JPEG", quality=72, optimize=True)
            stream.seek(0)
        xl_image = XLImage(stream)
        xl_image.width = width
        xl_image.height = height
        ws.add_image(xl_image, f"{get_column_letter(col)}{row}")
        ws.row_dimensions[row].height = max(30, height * 0.75 + 6)
        photo_width = max(20, min(46, width / 7 + 3))
        current = ws.column_dimensions[get_column_letter(col)].width or 0
        ws.column_dimensions[get_column_letter(col)].width = max(current, photo_width)
        return True
    except (OSError, ValueError):
        return False


def _embed_host_original(ws, row: int, photo: HostPhoto) -> None:
    cell = ws.cell(row=row, column=5)
    try:
        picture = XLImage(str(storage_service.absolute_path(photo.photo_path)))
    except (OSError, ValueError):
        if _embed_stock_photo(ws, row, 5, photo.thumb_path):
            ws.cell(row=row, column=6, value="主机原图缺失，仅附预览图")
        else:
            cell.value = "照片文件缺失"
        return
    # Excel 的绘图尺寸只控制单元格布局，工作簿媒体保留原始分辨率。
    scale = min(1, 440 / picture.width, 360 / picture.height)
    picture.width = max(1, round(picture.width * scale))
    picture.height = max(1, round(picture.height * scale))
    ws.add_image(picture, cell.coordinate)
    ws.row_dimensions[row].height = picture.height * 0.75 + 6


def _filter_records(db: Session, batch_id: int, room_ids: Optional[List[int]],
                    room_type: Optional[str], floor: Optional[int]) -> List[DeviceRecord]:
    return record_repo.list_for_export(
        db, batch_id, room_ids=room_ids, room_type=room_type, floor=floor,
    )


def _build_stocktake_xlsx(records: List[DeviceRecord], host_photos: List[HostPhoto],
                          room_map: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "盘点表"
    ws.append(STOCKTAKE_HEADERS)
    _style_header(ws, 1)
    row = 2
    for record in records:
        ws.append([
            _room_name_of(record, room_map),
            _room_type_of(record, room_map),
            _floor_of(record, room_map),
            record.asset_no or "无码",
            "",
        ])
        photo_rel = record.tag_thumb_path or record.tag_photo_path
        if not _embed_stock_photo(ws, row, 5, photo_rel):
            ws.cell(row=row, column=5, value="照片文件缺失")
        row += 1

    if host_photos:
        row += 1
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=5)
        title = ws.cell(row=row, column=1, value="主机（按房间归组）")
        title.font = Font(bold=True, color="FFFFFF")
        title.fill = PatternFill("solid", fgColor="4D6B8A")
        title.alignment = Alignment(horizontal="left", vertical="center")
        row += 1
        for col, value in enumerate(HOST_HEADERS, start=1):
            ws.cell(row=row, column=col, value=value)
        _style_header(ws, row)
        row += 1
        for photo in host_photos:
            room = room_map.get(photo.room_id)
            ws.cell(row=row, column=1, value=room.room_name if room else "")
            room_type = room.room_type if room else ""
            ws.cell(row=row, column=2, value=ROOM_TYPE_LABEL.get(room_type, room_type))
            ws.cell(row=row, column=3, value=room.floor if room else None)
            ws.cell(row=row, column=4, value=_dt(photo.shot_at))
            _embed_host_original(ws, row, photo)
            row += 1

    _autosize(ws, [18, 12, 8, 20, 65 if host_photos else 46])
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_stocktake(db: Session, batch_id: int, room_ids: Optional[List[int]],
                     room_type: Optional[str], floor: Optional[int]) -> Tuple[bytes, str, str]:
    """单房 xlsx / 多房 zip；设备、无码与主机照片按房间同表。"""
    records = _filter_records(db, batch_id, room_ids, room_type, floor)
    host_photos = host_photo_repo.list_for_export(db, batch_id, room_ids, room_type, floor)
    target_room_ids = sorted({x.room_id for x in records} | {x.room_id for x in host_photos})
    target_ids = room_ids if room_ids else target_room_ids
    rooms = {r.room_id: r for r in room_repo.get_by_ids(db, target_ids)}
    by_room: dict[int, list[DeviceRecord]] = {}
    hosts_by_room: dict[int, list[HostPhoto]] = {}
    for record in records:
        by_room.setdefault(record.room_id, []).append(record)
    for photo in host_photos:
        hosts_by_room.setdefault(photo.room_id, []).append(photo)

    if len(target_ids) == 1:
        room = rooms.get(target_ids[0])
        if room is None:
            raise BusinessError(4040, "房间不存在")
        content = _build_stocktake_xlsx(
            by_room.get(room.room_id, []), hosts_by_room.get(room.room_id, []), rooms,
        )
        return content, f"{_safe_filename(room.room_name)}_盘点表.xlsx", XLSX_MIME

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        for rid in target_ids:
            room = rooms.get(rid)
            if room is None:
                continue
            content = _build_stocktake_xlsx(
                by_room.get(rid, []), hosts_by_room.get(rid, []), rooms,
            )
            zf.writestr(f"{_safe_filename(room.room_name)}_盘点表.xlsx", content)
    return buf.getvalue(), "盘点表.zip", "application/zip"


def export_duplicate(db: Session, batch_id: int) -> Tuple[bytes, str, str]:
    groups = record_repo.duplicate_groups(db, batch_id)
    room_ids = sorted({r.room_id for recs in groups.values() for r in recs})
    room_map = {r.room_id: r for r in room_repo.get_by_ids(db, room_ids)}
    wb = Workbook()
    ws = wb.active
    ws.title = "重复编码清单"
    ws.append(DUPLICATE_HEADERS)
    row_idx = 1
    for asset_no in sorted(groups.keys()):
        for record in groups[asset_no]:
            ws.append([
                record.asset_no or "", _room_name_of(record, room_map),
                _room_type_of(record, room_map), record.photographer_name,
                _dt(record.shot_at), "",
            ])
            _embed_thumb(ws, row_idx, 6, record.tag_thumb_path)
            row_idx += 1
    _autosize(ws, [16, 16, 10, 14, 20, 26])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), "重复编码清单.xlsx", XLSX_MIME


def export_damage(db: Session, batch_id: int, room_ids=None, room_type=None, floor=None) -> Tuple[bytes, str, str]:
    records = [r for r in _filter_records(db, batch_id, room_ids, room_type, floor)
               if r.is_damaged == 1]
    room_map = {r.room_id: r for r in room_repo.get_by_ids(
        db, sorted({x.room_id for x in records}))}
    wb = Workbook()
    ws = wb.active
    ws.title = "损坏清单"
    ws.append(DAMAGE_HEADERS)
    for i, record in enumerate(records, start=1):
        ws.append([
            _room_name_of(record, room_map), _room_type_of(record, room_map),
            _floor_of(record, room_map), record.asset_no or "",
            record.asset_type or "", record.asset_name or "", "",
            record.damage_desc or "", record.photographer_name, _dt(record.shot_at),
        ])
        thumbs = record.damage_thumb_paths or []
        _embed_thumb(ws, i, 7, thumbs[0] if thumbs else None)
    _autosize(ws, [14, 10, 6, 16, 12, 24, 26, 28, 12, 20])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), "损坏清单.xlsx", XLSX_MIME


def _safe_filename(name: str) -> str:
    for ch in '\\/:*?"<>|':
        name = name.replace(ch, "_")
    return name.strip() or "未命名"
