# -*- coding: utf-8 -*-
"""条码优先、局部十位数字 OCR 的识别流水线。

顺序：ZXing 原图一次 → 必要时的预处理变体投票 → 原二维码兼容路径 →
条码下方 ROI / 局部候选区 OCR。OCR 只接受 ``\\d{10}``，不再提取名称、
品牌、SKU 或其他资产文本。纯计算，不依赖 FastAPI / DB。
"""
from __future__ import annotations

import re
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from typing import Optional

import numpy as np
from PIL import Image

from app.recognition import images as imgutil
from app.recognition.barcode import scan_barcode
from app.recognition.decode import decode_qr_image
from app.recognition.engine import RecognitionEngine
from app.recognition.serial import SerialRoi, serial_rois

RE_TEN_DIGITS = re.compile(r"(?<!\d)(\d{10})(?!\d)")
RE_SPACE_BETWEEN_DIGITS = re.compile(r"(?<=\d)[\s\u3000]+(?=\d)")


@dataclass
class RecognitionPayload:
    asset_no: str = ""
    code_type: Optional[str] = None
    confidence: Optional[str] = None
    asset_type: str = ""
    asset_name: str = ""
    brand: str = ""
    sku: str = ""
    ocr_raw_text: str = ""
    branch: str = "orange"
    suspect_positions: list[int] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PipelineTimings:
    decode_ms: float = 0.0
    ocr_ms: float = 0.0
    confirm_ms: float = 0.0
    total_ms: float = 0.0
    ocr_runs: int = 0
    decoded_angle: Optional[int] = None
    decode_method: str = ""
    ocr_angles: list[int] = field(default_factory=list)
    confirm_mode: str = ""
    used_angle: int = 0
    barcode_attempts: int = 0
    barcode_values: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class _Reading:
    number: str
    raw: str
    score: float
    run_id: int
    angle: int


def _ten_digits(text: str) -> str:
    compact = RE_SPACE_BETWEEN_DIGITS.sub("", text or "")
    match = RE_TEN_DIGITS.search(compact)
    return match.group(1) if match else ""


def _run_direct_roi(engine: RecognitionEngine, roi: SerialRoi, start_run: int,
                    timings: PipelineTimings, green_min: float) -> list[_Reading]:
    readings: list[_Reading] = []
    for offset, angle in enumerate((0, 180)):
        crop = imgutil.rotate_image(roi.image, angle)
        text, score = engine.run_crop_confirm(np.asarray(crop))
        run_id = start_run + offset
        timings.ocr_runs += 1
        timings.ocr_angles.append((roi.angle + angle) % 360)
        number = _ten_digits(text)
        if number:
            readings.append(_Reading(number, text.strip(), float(score), run_id,
                                     (roi.angle + angle) % 360))
            # 单行模型已给出高置信十位编码时，无需再跑反向；低置信或无结果
            # 才保留 180° 变体，避免方向误读被直接放入绿分支。
            if score >= green_min:
                break
    return readings


def _run_detection_roi(engine: RecognitionEngine, roi: SerialRoi, run_id: int,
                       timings: PipelineTimings) -> list[_Reading]:
    lines = engine.run_digit_ocr(imgutil.to_ndarray(roi.image))
    timings.ocr_runs += 1
    timings.ocr_angles.append(roi.angle)
    readings: list[_Reading] = []
    for line in lines:
        number = _ten_digits(line.text)
        if number:
            readings.append(_Reading(number, line.text, line.score, run_id, roi.angle))
    return readings


def _classify_ocr(readings: list[_Reading], green_min: float) -> RecognitionPayload:
    if not readings:
        return RecognitionPayload(branch="orange")
    groups: dict[str, list[_Reading]] = defaultdict(list)
    for reading in readings:
        groups[reading.number].append(reading)
    counts = Counter({number: len({r.run_id for r in items}) for number, items in groups.items()})
    best_number = max(groups, key=lambda number: (
        counts[number], min(r.score for r in groups[number]), max(r.score for r in groups[number])
    ))
    best = groups[best_number]
    support = counts[best_number]
    min_score = min(r.score for r in best)
    raw_text = "\n".join(dict.fromkeys(r.raw for r in readings if r.raw))
    high_confidence = (
        (support >= 2 and min_score >= green_min)
        or (support == 1 and best[0].score >= green_min)
    )
    if len(groups) == 1 and high_confidence:
        return RecognitionPayload(
            asset_no=best_number, code_type="ocr", confidence="high",
            branch="green", ocr_raw_text=raw_text,
        )
    suspect: list[int] = []
    shown = best_number
    alternatives = [number for number in groups if number != best_number]
    if alternatives:
        other = alternatives[0]
        if len(other) == len(best_number):
            suspect = [i for i, (a, b) in enumerate(zip(best_number, other)) if a != b]
            shown = "".join("?" if i in suspect else ch for i, ch in enumerate(best_number))
    return RecognitionPayload(
        asset_no=shown, code_type="ocr", confidence="medium", branch="yellow",
        ocr_raw_text=raw_text, suspect_positions=suspect,
    )


def recognize_image_timed(
    image: Image.Image,
    engine: RecognitionEngine,
    green_min: float = 0.85,
    yellow_min: float = 0.60,
    ocr_budget: Optional[float] = None,
) -> tuple[RecognitionPayload, PipelineTimings]:
    del yellow_min  # 十位数字 + 独立局部读数构成新阈值口径，保留函数签名兼容调用方。
    started = time.perf_counter()
    timings = PipelineTimings()
    if ocr_budget is None:
        ocr_budget = getattr(
            getattr(engine, "_settings", None), "OCR_FALLBACK_BUDGET_SECONDS", 4.5
        )

    decode_started = time.perf_counter()
    barcode = scan_barcode(image)
    timings.barcode_attempts = barcode.attempts
    timings.barcode_values = barcode.distinct_values
    if barcode.branch in {"green", "yellow"} and barcode.hit is not None:
        timings.decode_ms = round((time.perf_counter() - decode_started) * 1000, 1)
        timings.decoded_angle = barcode.hit.angle
        timings.decode_method = barcode.hit.method
        timings.total_ms = round((time.perf_counter() - started) * 1000, 1)
        return RecognitionPayload(
            asset_no=barcode.asset_no,
            code_type="barcode",
            confidence="high" if barcode.branch == "green" else "medium",
            branch=barcode.branch,
        ), timings

    # 保留既有二维码能力，不让本次线性条码改造造成二维码回归。
    qr_hit = decode_qr_image(image, engine.qr_detector)
    timings.decode_ms = round((time.perf_counter() - decode_started) * 1000, 1)
    if qr_hit is not None:
        timings.decoded_angle = qr_hit.angle
        timings.decode_method = qr_hit.method
        timings.total_ms = round((time.perf_counter() - started) * 1000, 1)
        return RecognitionPayload(
            asset_no=qr_hit.data, code_type="qrcode", confidence="high", branch="green"
        ), timings

    ocr_started = time.perf_counter()
    readings: list[_Reading] = []
    run_id = 0
    for roi in serial_rois(image, barcode.hit):
        if readings or (time.perf_counter() - ocr_started) > ocr_budget:
            break
        if roi.direct and engine.crop_confirm_supported:
            roi_readings = _run_direct_roi(engine, roi, run_id, timings, green_min)
            run_id += 2
            # 单行模型未读出时，在同一局部 ROI 上再做一次文本检测，仍不做整图 OCR。
            if not roi_readings:
                roi_readings = _run_detection_roi(engine, roi, run_id, timings)
                run_id += 1
        else:
            roi_readings = _run_detection_roi(engine, roi, run_id, timings)
            run_id += 1
        readings.extend(roi_readings)

    timings.ocr_ms = round((time.perf_counter() - ocr_started) * 1000, 1)
    payload = _classify_ocr(readings, green_min)
    if readings:
        timings.used_angle = readings[0].angle
        timings.confirm_mode = "local_vote"
    timings.total_ms = round((time.perf_counter() - started) * 1000, 1)
    return payload, timings


def recognize_image(
    image: Image.Image,
    engine: RecognitionEngine,
    green_min: float = 0.85,
    yellow_min: float = 0.60,
) -> RecognitionPayload:
    payload, _ = recognize_image_timed(image, engine, green_min, yellow_min)
    return payload


def recognize_bytes(data: bytes, engine: RecognitionEngine) -> RecognitionPayload:
    return recognize_image(imgutil.load_image(data), engine)
