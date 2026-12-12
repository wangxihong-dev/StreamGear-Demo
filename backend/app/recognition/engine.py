# -*- coding: utf-8 -*-
"""
识别引擎进程内单例（architecture 4.1/4.2）。

- 进程内全局唯一，模型只加载一次；
- lifespan 中以**后台线程**执行初始化与预热（构造 OCR 约 6~9s，首次推理会编译），
  预热完成前 ``ready=False``，上传接口返回 5030，普通查询与健康检查不受影响；
- ``threading.BoundedSemaphore(OCR_CONCURRENCY)`` 只限 OCR 阶段；
- 每个 OCR “车道”持有独立的 PaddleOCR 实例：paddlex 静态预测器不支持
  同一实例被多线程并发调用（会抛 RuntimeError: Unknown exception），
  因此并发 OCR 必须在不同车道上进行。

方向复核不用“两个方向并行整图 OCR”：实测在 CPU 核数有限时无墙钟收益且偶发
异常，主链路改为“一次完整 OCR + 裁剪级单行复核（约 0.1s）”，见 pipeline.py。
``run_ocr_pair`` 仅为实验/排查保留，主链路不调用。
"""
from __future__ import annotations

import logging
import queue
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional

import cv2
import numpy as np
from PIL import Image, ImageDraw

from app.core.config import get_settings
from app.recognition.ocr import OcrEngine, OcrLine

logger = logging.getLogger(__name__)


class _PinnedLane:
    """Paddle predictor construction and every inference share one OS thread."""

    def __init__(self, settings, index):
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"paddle-{index}")
        self.model = self.worker.submit(
            OcrEngine, settings.ocr_model_path, det_limit_side_len=settings.OCR_DET_LIMIT_SIDE_LEN
        ).result()
        self.crop_confirm_supported = self.model.crop_confirm_supported

    def run(self, image):
        return self.worker.submit(self.model.run, image).result()

    def recognize_crop(self, image):
        return self.worker.submit(self.model.recognize_crop, image).result()


class RecognitionEngine:
    """识别引擎单例（本类不直接实例化，使用模块级 ``get_engine``）。"""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._concurrency = self._settings.OCR_CONCURRENCY
        self._thread_state = threading.local()
        self._qr_detector: Optional[cv2.QRCodeDetector] = None
        # 信号量限制 OCR 阶段总并发；车道池提供等量的独立 PaddleOCR 实例
        self._semaphore = threading.BoundedSemaphore(self._concurrency)
        self._lane_pool: "queue.Queue[_PinnedLane]" = queue.Queue(maxsize=self._concurrency)
        self._executor = ThreadPoolExecutor(
            max_workers=self._concurrency, thread_name_prefix="ocr-lane"
        )
        self._ready = threading.Event()
        self._initializing = False
        self._init_lock = threading.Lock()
        self.error: Optional[str] = None

    # ---------------- 初始化与预热 ----------------
    def initialize(self) -> None:
        """在后台线程中完成模型加载与首次推理预热（重复调用安全）。"""
        with self._init_lock:
            if self._ready.is_set() or self._initializing:
                return
            self._initializing = True
        try:
            logger.info(
                "识别引擎开始初始化（模型目录：%s，OCR 车道数：%d）",
                self._settings.OCR_MODEL_DIR,
                self._concurrency,
            )
            for lane in range(self._concurrency):
                logger.info("加载 OCR 车道 %d/%d", lane + 1, self._concurrency)
                self._lane_pool.put(_PinnedLane(self._settings, lane))
            self._qr_detector = cv2.QRCodeDetector()
            self._crop_supported = all(lane.crop_confirm_supported for lane in self._lane_pool.queue)
            self._warmup()
            self._ready.set()
            logger.info("识别引擎预热完成，可以接收识别请求")
        except Exception as exc:  # noqa: BLE001 - 预热失败不影响普通接口，上传统一 5030
            self.error = str(exc)
            logger.exception("识别引擎初始化失败（上传将返回 5030）")
        finally:
            self._initializing = False

    def _warmup(self) -> None:
        """在每条车道上用内置合成图跑一次 OCR，触发模型加载与首次编译。"""
        # 合成图比例接近真实标签（过窄会触发检测网络 ratio 超限告警）
        img = Image.new("RGB", (640, 200), "white")
        draw = ImageDraw.Draw(img)
        draw.text((30, 70), "2091070878 资产编号 资产类型", fill="black")
        arr = np.array(img)
        # 各车道并行预热（首次推理较慢），结束后归还车道
        lanes = self._drain_lanes()
        try:
            futures = [self._executor.submit(self._run_on_lane, lane, arr) for lane in lanes]
            for fut in futures:
                fut.result()
        finally:
            for lane in lanes:
                self._lane_pool.put(lane)
        # 二维码解码器实例化预热
        self._qr_detector.detectAndDecode(arr)

    def _drain_lanes(self) -> List[_PinnedLane]:
        """取出全部车道实例（仅初始化/预热场景使用）。"""
        lanes = []
        while not self._lane_pool.empty():
            lanes.append(self._lane_pool.get())
        return lanes

    @property
    def ready(self) -> bool:
        return self._ready.is_set()

    @property
    def qr_detector(self) -> cv2.QRCodeDetector:
        if self._qr_detector is None:
            raise RuntimeError("二维码检测器尚未初始化")
        if not hasattr(self._thread_state, "qr_detector"):
            self._thread_state.qr_detector = cv2.QRCodeDetector()
        return self._thread_state.qr_detector

    def require_ready(self) -> None:
        """上传接口前置校验：未就绪直接 5030。"""
        if not self._ready.is_set():
            from app.core.response import BusinessError, CODE_ENGINE_WARMING

            raise BusinessError(CODE_ENGINE_WARMING, "识别服务启动中，请稍候重试")

    @staticmethod
    def _run_on_lane(lane: _PinnedLane, arr: np.ndarray) -> List[OcrLine]:
        return lane.run(arr)

    def run_ocr(self, arr: np.ndarray) -> List[OcrLine]:
        """执行一次 OCR（受信号量限制，借一条空闲车道）。"""
        self._semaphore.acquire()
        lane = self._lane_pool.get()
        try:
            return lane.run(arr)
        finally:
            self._lane_pool.put(lane)
            self._semaphore.release()

    def run_digit_ocr(self, arr: np.ndarray) -> List[OcrLine]:
        """在条码下方局部 ROI 上执行完整文本检测与识别。

        业务层只接受连续十位数字；保留完整局部 OCR 是为了避免跳过低长宽比、
        倾斜或方向异常的编码行。候选批量实验已证实在真实样本上不稳定，不采用。
        """
        self._semaphore.acquire()
        lane = self._lane_pool.get()
        try:
            return lane.run(arr)
        finally:
            self._lane_pool.put(lane)
            self._semaphore.release()

    @property
    def crop_confirm_supported(self) -> bool:
        """所有车道构造方式一致，取任一车道的裁剪复核能力。"""
        return self._crop_supported

    def run_crop_confirm(self, crop: np.ndarray) -> tuple[str, float]:
        """对编号行裁剪图做方向确认（角度分类 + 单行识别，受信号量限制）。"""
        self._semaphore.acquire()
        lane = self._lane_pool.get()
        try:
            return lane.recognize_crop(crop)
        finally:
            self._lane_pool.put(lane)
            self._semaphore.release()

    def run_ocr_pair(self, arrs: List[np.ndarray]) -> List[List[OcrLine]]:
        """并行执行多张图（用于同一对方向的两次 OCR）。

        入参数量不超过 OCR_CONCURRENCY；每张图占用一条独立车道，在各自线程中
        并行推理，返回顺序与入参一致。
        """
        n = len(arrs)
        if n > self._concurrency:
            raise ValueError(f"单次 OCR 并发数 {n} 超过车道数 {self._concurrency}")
        futures = [self._executor.submit(self.run_ocr, arr) for arr in arrs]
        return [future.result() for future in futures]


_engine: Optional[RecognitionEngine] = None
_engine_lock = threading.Lock()


def get_engine() -> RecognitionEngine:
    """获取进程内识别引擎单例。"""
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                _engine = RecognitionEngine()
    return _engine
