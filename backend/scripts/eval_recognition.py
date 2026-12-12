# -*- coding: utf-8 -*-
"""
识别评测脚本（离线调参工具）
================================================

本脚本是识别流水线的**离线调参工具**，不启动 FastAPI、不连接 MySQL，
仅依赖 recognition 包中的纯识别能力（EXIF 校正、双通道解码、PaddleOCR、
编号提取与置信度判定），可在开发机上独立运行。

职责
----
1. 遍历项目根目录 ``samples/`` 下全部真实标签照片（jpg/jpeg/png，递归子目录）；
2. 对每张照片完整执行与线上完全一致的识别流水线（不含入库、不去重）：
   Pillow EXIF 校正 → ZXing-C++ 原图扫描与有效预处理变体投票，pyzbar 最后兼容
   → OpenCV 二维码兼容 → 条码下方 ROI / 方向感知的最多两次局部 OCR
   → 连续十位数字提取与置信度分级；
3. 逐张输出一行（控制台表格 + 可选 --out eval.csv）：
   - 文件名
   - 解码码类型（barcode / qrcode / none）
   - 识别编号（asset_no；未识别为空）
   - 置信度（high / medium / 未识别）
   - 分支（green / yellow / orange）
   - 耗时（毫秒，分阶段：解码耗时 / OCR 耗时 / 总耗时）
   - 是否成功（绿=成功；黄、橙=失败并注明原因）
   - 原始文本（ocr_raw_text，CSV 中需转义）
4. 汇总输出：样本总数、成功数、成功率（按分支分别统计）、
   平均耗时 / P95 耗时、黄分支与橙分支的文件名清单（便于补样本与调参）；
5. 支持按子目录/文件名关键字过滤（--filter 倒置、磨损、反光……），
   支持对同一批样本反复运行，用于对比预处理参数、正则、置信度阈值的效果。

建议命令行：
    python -m scripts.eval_recognition --samples ../samples --out eval.csv
    python -m scripts.eval_recognition --samples ../samples --filter 倒置

约束：不写 uploads、不写数据库、不发网络；禁止另写识别逻辑；
输出含资产编号，eval.csv 禁止提交 Git、禁止外传。
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from pathlib import Path

# 允许从 backend 目录直接 `python scripts/eval_recognition.py` 运行
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import get_settings  # noqa: E402
from app.recognition import images as imgutil  # noqa: E402
from app.recognition.engine import RecognitionEngine  # noqa: E402
from app.recognition.pipeline import recognize_image_timed  # noqa: E402

IMAGE_EXTS = {".jpg", ".jpeg", ".png"}


def percentile(values, p: float) -> float:
    if not values:
        return 0.0
    xs = sorted(values)
    k = (len(xs) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(xs) - 1)
    if lo == hi:
        return xs[lo]
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def collect_samples(root: Path, keyword: str | None) -> list[Path]:
    files = [
        p for p in sorted(root.rglob("*"))
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    ]
    if keyword:
        files = [p for p in files if keyword.lower() in str(p).lower()]
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description="识别流水线离线评测")
    parser.add_argument("--samples", default="../samples", help="样本目录（递归）")
    parser.add_argument("--out", default="", help="输出 CSV 路径（不写则只打印）")
    parser.add_argument("--filter", default="", dest="filter_kw", help="按路径关键字过滤")
    args = parser.parse_args()

    samples_dir = Path(args.samples)
    if not samples_dir.is_dir():
        print(f"样本目录不存在：{samples_dir}", file=sys.stderr)
        return 2
    files = collect_samples(samples_dir, args.filter_kw or None)
    if not files:
        print("未找到样本图片", file=sys.stderr)
        return 2

    settings = get_settings()
    print(f"样本数 {len(files)}；阈值 green={settings.OCR_GREEN_MIN_SCORE} "
          f"yellow={settings.OCR_YELLOW_MIN_SCORE}；模型目录 {settings.OCR_MODEL_DIR}")
    print("初始化识别引擎（含预热，约 10s）...")
    engine = RecognitionEngine()
    t0 = time.time()
    engine.initialize()
    if not engine.ready:
        print("识别引擎初始化失败：", engine.error, file=sys.stderr)
        return 3
    print(f"引擎就绪（预热 {time.time() - t0:.1f}s），开始评测\n")

    rows = []
    for i, path in enumerate(files, 1):
        data = path.read_bytes()
        try:
            image = imgutil.load_image(data)
            payload, tim = recognize_image_timed(
                image,
                engine,
                green_min=settings.OCR_GREEN_MIN_SCORE,
                yellow_min=settings.OCR_YELLOW_MIN_SCORE,
            )
        except Exception as exc:  # noqa: BLE001 - 评测脚本单张失败不中断
            print(f"[{i}/{len(files)}] 处理异常 {path.name}: {exc}", file=sys.stderr)
            rows.append({
                "file": path.name, "code_type": "error", "asset_no": "",
                "confidence": "", "branch": "error", "decode_ms": "",
                "ocr_ms": "", "total_ms": "", "ocr_runs": "",
                "ok": "异常", "ocr_raw_text": str(exc),
            })
            continue

        ok = "成功" if payload.branch == "green" else (
            "疑似" if payload.branch == "yellow" else "失败"
        )
        code_type = payload.code_type or "none"
        rows.append({
            "file": path.name,
            "code_type": code_type,
            "asset_no": payload.asset_no,
            "confidence": payload.confidence or "-",
            "branch": payload.branch,
            "decode_ms": tim.decode_ms,
            "ocr_ms": tim.ocr_ms,
            "total_ms": tim.total_ms,
            "ocr_runs": tim.ocr_runs,
            "ok": ok,
            "ocr_raw_text": payload.ocr_raw_text.replace("\n", " | "),
        })
        print(f"[{i}/{len(files)}] {path.name[:46]:46s} "
              f"{code_type:7s} {payload.branch:6s} "
              f"编号={payload.asset_no or '-':<12s} 解码{tim.decode_ms:7.1f}ms "
              f"OCR{tim.ocr_ms:7.1f}ms 总{tim.total_ms:7.1f}ms {ok}")

    # ---- 控制台表格已逐条打印；下面汇总 ----
    print("\n" + "=" * 78)
    total = len(rows)
    greens = [r for r in rows if r["branch"] == "green"]
    yellows = [r for r in rows if r["branch"] == "yellow"]
    oranges = [r for r in rows if r["branch"] == "orange"]
    errors = [r for r in rows if r["branch"] == "error"]
    timed = [r for r in rows if isinstance(r["total_ms"], (int, float))]
    totals = [r["total_ms"] for r in timed]
    green_rate = len(greens) / total * 100 if total else 0
    gy_rate = (len(greens) + len(yellows)) / total * 100 if total else 0
    print(f"总数 {total}  绿 {len(greens)}  黄 {len(yellows)}  橙 {len(oranges)}  异常 {len(errors)}")
    print(f"绿成功率 {green_rate:.1f}%   绿+黄合计 {gy_rate:.1f}%")
    if totals:
        print(f"平均耗时 {sum(totals) / len(totals):.0f}ms  "
              f"P50 {percentile(totals, 0.50):.0f}ms  "
              f"P95 {percentile(totals, 0.95):.0f}ms  最大 {max(totals):.0f}ms")
    if yellows:
        print("\n黄分支（疑似，需人工确认）：")
        for r in yellows:
            print(f"  - {r['file']}  编号={r['asset_no']}")
    if oranges:
        print("\n橙分支（未识别，需重拍/人工）：")
        for r in oranges:
            print(f"  - {r['file']}")
    if errors:
        print("\n处理异常：")
        for r in errors:
            print(f"  - {r['file']}  {r['ocr_raw_text']}")

    if args.out:
        out_path = Path(args.out)
        fields = ["file", "code_type", "asset_no", "confidence", "branch",
                  "decode_ms", "ocr_ms", "total_ms", "ocr_runs", "ok", "ocr_raw_text"]
        with out_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nCSV 已写入：{out_path.resolve()}（含资产编号，禁止提交/外传）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
