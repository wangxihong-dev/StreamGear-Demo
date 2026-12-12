# -*- coding: utf-8 -*-
"""
PaddleOCR 封装层（兼容 2.x / 3.x 构造参数差异）。

冻结依据：
- architecture.md 3.1：开启角度分类、中文模型；收集逐文本行内容与置信度、ocr_raw_text；
- architecture.md 13.2 第 13 条：3.x 角度分类参数为 ``use_textline_orientation``，
  2.x 为 ``use_angle_cls``，本层用参数签名探测兼容，对外只暴露统一构造方式；
- deployment.md 6.3 / 环境变量 ``OCR_MODEL_DIR``：模型目录本地预置，禁止运行时公网下载。

本模块只负责"构造 + 取结果"，不承担流水线编排（见 pipeline.py）。
"""
from __future__ import annotations

import inspect
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional

import numpy as np
import yaml

logger = logging.getLogger(__name__)


@dataclass
class OcrLine:
    """单条文本行识别结果。"""

    text: str
    """文本行内容（已按识别结果原样给出，不做大小写转换）。"""

    score: float
    """该行整体置信度（0~1）。"""

    bbox: Optional[tuple] = None
    """可选文本框 (x0, y0, x1, y1)，供 A/B 字段做版面邻近匹配；取不到为 None。"""


# 各模型子目录名（相对 OCR_MODEL_DIR）
DET_SUBDIR = "det"
REC_SUBDIR = "rec"
CLS_SUBDIR = "cls"

# 3.x 官方模型名（与 inference.yml 内 Global.model_name 一致；
# 3.x 传入 model_dir 时会用它做一致性校验，不匹配会直接报错）。
DEFAULT_DET_MODEL_NAME = "PP-OCRv5_mobile_det"
DEFAULT_REC_MODEL_NAME = "PP-OCRv5_mobile_rec"
DEFAULT_CLS_MODEL_NAME = "PP-LCNet_x1_0_textline_ori"


def _polys_to_bbox(polys: Any, idx: int) -> Optional[tuple]:
    """把 3.x 的多边形数组（Nx4x2）或 2.x 的四点框转成 (x0,y0,x1,y1)。"""
    try:
        if polys is None or idx >= len(polys):
            return None
        poly = np.asarray(polys[idx], dtype=float)
        if poly.ndim != 2 or poly.shape[0] < 2:
            return None
        xs, ys = poly[:, 0], poly[:, 1]
        return (float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max()))
    except Exception:  # noqa: BLE001 - 位置框是可选增强，解析失败不阻断
        return None


def _read_model_name(model_dir: Path, fallback: str) -> str:
    """从预置模型目录的 inference.yml 读取 model_name（3.x 校验需要）。

    读不到时退回默认常量，避免在老版本目录结构上直接失败。
    """
    yml_path = model_dir / "inference.yml"
    if yml_path.exists():
        try:
            with yml_path.open("r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
            name = (cfg.get("Global") or {}).get("model_name")
            if name:
                return str(name)
        except Exception:  # noqa: BLE001 - 元数据读取失败不应阻断启动
            logger.warning("读取模型元数据失败：%s，回退默认模型名 %s", yml_path, fallback)
    return fallback


def _resolve_model_dirs(model_root: str | Path) -> dict[str, Path]:
    """解析并校验三个模型子目录存在。"""
    root = Path(model_root)
    dirs = {
        "det": root / DET_SUBDIR,
        "rec": root / REC_SUBDIR,
        "cls": root / CLS_SUBDIR,
    }
    missing = [str(p) for p in dirs.values() if not p.is_dir()]
    if missing:
        raise FileNotFoundError(
            "OCR 模型目录不完整，缺少：%s；请按 deployment.md 6.3 预置模型到 %s"
            % ("; ".join(missing), root)
        )
    return dirs


def build_paddle_ocr(
    model_root: str | Path,
    lang: str = "ch",
    det_limit_side_len: int = 1280,
) -> Any:
    """按本机安装的 paddleocr 版本构造实例（统一入口，屏蔽 2.x/3.x 参数差异）。

    关键纪律：
    - 始终显式传入本地模型目录，保证断网环境也不会触发公网下载；
    - 用 inspect.signature 探测构造函数参数名，避免 import 后硬编码版本判断。
    """
    from app.core.config import get_settings
    from paddleocr import PaddleOCR

    dirs = _resolve_model_dirs(model_root)
    sig_params = set(inspect.signature(PaddleOCR.__init__).parameters)

    if "text_detection_model_dir" in sig_params:
        # ---- PaddleOCR 3.x ----
        # 3.x 传 model_dir 时必须同时传匹配的 model_name（与 inference.yml 一致），
        # 且 lang/ocr_version 会被忽略；文档方向分类与弯曲矫正按 PRD 显式关闭。
        kwargs: dict[str, Any] = {
            "text_detection_model_name": _read_model_name(
                dirs["det"], DEFAULT_DET_MODEL_NAME
            ),
            "text_recognition_model_name": _read_model_name(
                dirs["rec"], DEFAULT_REC_MODEL_NAME
            ),
            "text_detection_model_dir": str(dirs["det"]),
            "text_recognition_model_dir": str(dirs["rec"]),
            "cpu_threads": get_settings().OCR_CPU_THREADS,
            "use_doc_orientation_classify": False,
            "use_doc_unwarping": False,
            "text_det_limit_side_len": det_limit_side_len,
        }
        if "textline_orientation_model_dir" in sig_params:
            kwargs["textline_orientation_model_name"] = _read_model_name(
                dirs["cls"], DEFAULT_CLS_MODEL_NAME
            )
            kwargs["textline_orientation_model_dir"] = str(dirs["cls"])
            # 文本行角度分类（对应 2.x 的 use_angle_cls）
            if "use_textline_orientation" in sig_params:
                kwargs["use_textline_orientation"] = True
        logger.info("按 PaddleOCR 3.x 参数构造（模型目录：%s）", model_root)
        return PaddleOCR(**kwargs)

    if "det_model_dir" in sig_params:
        # ---- PaddleOCR 2.x（兜底分支，冻结环境实际不会走到）----
        kwargs = {
            "det_model_dir": str(dirs["det"]),
            "rec_model_dir": str(dirs["rec"]),
            "cls_model_dir": str(dirs["cls"]),
            "lang": lang,
        }
        if "use_angle_cls" in sig_params:
            kwargs["use_angle_cls"] = True
        logger.info("按 PaddleOCR 2.x 参数构造（模型目录：%s）", model_root)
        return PaddleOCR(**kwargs)

    raise RuntimeError(
        "无法识别的 paddleocr 版本：构造函数中既无 text_detection_model_dir 也无 det_model_dir"
    )


class OcrEngine:
    """PaddleOCR 进程内封装（由 RecognitionEngine 以车道持有，构造较慢）。"""

    def __init__(
        self,
        model_root: str | Path,
        lang: str = "ch",
        det_limit_side_len: int = 1280,
    ) -> None:
        dirs = _resolve_model_dirs(model_root)
        self._model_dirs = dirs
        self._ocr = build_paddle_ocr(
            model_root, lang=lang, det_limit_side_len=det_limit_side_len
        )
        self._is_v3 = hasattr(self._ocr, "predict")
        # 3.x 下额外构造“仅角度分类 / 仅识别”的单模型，用于对方向确认编号行做
        # 裁剪级复核（几十毫秒，替代再跑一次完整 OCR 的 ~1.5~2s）。
        # 裁剪图由首方向图整体旋转 180° 后裁出，但标签在照片中的物理朝向并不
        # 固定（正放/倒置），因此仍由角度分类模型决定裁剪图是否需要再翻转。
        self._cls_model = None
        self._rec_model = None
        if self._is_v3:
            try:
                import paddlex

                self._cls_model = paddlex.create_model(
                    _read_model_name(dirs["cls"], DEFAULT_CLS_MODEL_NAME),
                    model_dir=str(dirs["cls"]),
                )
                self._rec_model = paddlex.create_model(
                    _read_model_name(dirs["rec"], DEFAULT_REC_MODEL_NAME),
                    model_dir=str(dirs["rec"]),
                )
            except Exception:  # noqa: BLE001 - 裁剪复核是增强，失败回退完整 OCR
                logger.warning("裁剪级复核模型构造失败，方向确认将回退完整 OCR", exc_info=True)
                self._cls_model = None
                self._rec_model = None

    @property
    def crop_confirm_supported(self) -> bool:
        """是否支持裁剪级（只识别单行）的方向确认。"""
        return self._cls_model is not None and self._rec_model is not None

    def recognize_crop(self, crop: np.ndarray) -> tuple[str, float]:
        """对单行裁剪图做角度分类 + 识别，返回 (文本, 行置信度)。

        仅 3.x 支持；调用方应先检查 ``crop_confirm_supported``。
        """
        if not self.crop_confirm_supported:
            raise RuntimeError("当前 OCR 版本不支持裁剪级复核")
        cls_item = next(iter(self._cls_model.predict(input=crop)), None)
        cls_data = cls_item if isinstance(cls_item, dict) else getattr(cls_item, "json", None)
        class_ids = (cls_data or {}).get("class_ids") or []
        if class_ids and int(class_ids[0]) != 0:
            # 文本行倒置：旋转 180° 后再识别
            crop = np.rot90(crop, 2)
        rec_item = next(iter(self._rec_model.predict(input=crop)), None)
        rec_data = rec_item if isinstance(rec_item, dict) else getattr(rec_item, "json", None)
        text = ((rec_data or {}).get("rec_text") or "").strip()
        score = float((rec_data or {}).get("rec_score") or 0.0)
        return text, score

    def run_digit_candidates(self, image: np.ndarray, max_candidates: int = 32) -> List[OcrLine]:
        """检测文本行并批量识别数字候选，避免逐行调度和方向分类开销。

        只向识别策略返回含至少 6 个数字的候选行；名称、品牌、SKU 等文本
        不进入业务结果。使用与完整 OCR 相同的透视裁剪，避免轴对齐裁剪
        破坏侧拍标签。max_candidates 仅用于异常复杂照片的防御性上限。
        """
        if not self._is_v3 or self._rec_model is None:
            return self.run(image)
        pipeline = self._ocr.paddlex_pipeline
        det_item = next(iter(pipeline.text_det_model(image)), None)
        det_data = det_item if isinstance(det_item, dict) else getattr(det_item, "json", None)
        raw_polys = (det_data or {}).get("dt_polys")
        polys = raw_polys if raw_polys is not None else []
        if len(polys) == 0:
            return []
        sorter = getattr(pipeline, "_sort_boxes", None)
        if callable(sorter):
            polys = sorter(polys)
        cropper = getattr(pipeline, "_crop_by_polys", None)
        if not callable(cropper):
            return self.run(image)
        indexed = list(enumerate(polys))[:max_candidates]
        crops = cropper(image, [poly for _, poly in indexed])
        if not crops:
            return []
        rec_results = list(self._rec_model(crops))
        lines: List[OcrLine] = []
        for (idx, poly), rec_item in zip(indexed, rec_results):
            rec_data = rec_item if isinstance(rec_item, dict) else getattr(rec_item, "json", None)
            text = ((rec_data or {}).get("rec_text") or "").strip()
            score = float((rec_data or {}).get("rec_score") or 0.0)
            if not text or len(re.sub(r"\D", "", text)) < 6:
                continue
            arr = np.asarray(poly, dtype=float)
            if arr.ndim != 2 or len(arr) < 2:
                continue
            x0, x1 = float(arr[:, 0].min()), float(arr[:, 0].max())
            y0, y1 = float(arr[:, 1].min()), float(arr[:, 1].max())
            lines.append(OcrLine(text=text, score=score, bbox=(x0, y0, x1, y1)))
        return lines

    def run(self, image: np.ndarray) -> List[OcrLine]:
        """对单张图片（RGB ndarray）执行 OCR，返回文本行（含置信度）。"""
        if self._is_v3:
            return self._run_v3(image)
        return self._run_v2(image)

    def _run_v3(self, image: np.ndarray) -> List[OcrLine]:
        """3.x：ocr.predict([ndarray])，返回对象可直接取 dict。"""
        results = self._ocr.predict(image)
        lines: List[OcrLine] = []
        for item in results or []:
            data = item if isinstance(item, dict) else getattr(item, "json", None)
            if not isinstance(data, dict):
                continue
            texts = data.get("rec_texts") or []
            scores = data.get("rec_scores") or []
            polys = data.get("rec_polys") or data.get("dt_polys") or []
            for idx, (text, score) in enumerate(zip(texts, scores)):
                text = (text or "").strip()
                if text:
                    lines.append(
                        OcrLine(
                            text=text,
                            score=float(score),
                            bbox=_polys_to_bbox(polys, idx),
                        )
                    )
        return lines

    def _run_v2(self, image: np.ndarray) -> List[OcrLine]:
        """2.x：ocr.ocr(img, cls=True) → [[[box, (text, score)], ...], ...]。"""
        results = self._ocr.ocr(image, cls=True)
        lines: List[OcrLine] = []
        for page in results or []:
            for entry in page or []:
                # entry 结构：[box, (text, score)]
                text_score = entry[1] if len(entry) >= 2 else None
                if not text_score:
                    continue
                text = (text_score[0] or "").strip()
                if text:
                    lines.append(
                        OcrLine(
                            text=text,
                            score=float(text_score[1]),
                            bbox=_polys_to_bbox([entry[0]], 0) if len(entry) >= 1 else None,
                        )
                    )
        return lines


def join_raw_text(lines: List[OcrLine]) -> str:
    """按行拼接 OCR 全文（architecture 3.5 的 ocr_raw_text）。"""
    return "\n".join(line.text for line in lines)
