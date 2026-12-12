# -*- coding: utf-8 -*-
"""阶段4 排障：连续完整识别管线复现 5000（进程内，逐张打印）。"""
import glob
import os
import sys
import time
import traceback

os.environ["DATABASE_URL"] = "mysql+pymysql://demo:example_password@localhost/streamgear"
os.environ["APP_ENV"] = "dev"
sys.path.insert(0, r"D:\StreamGear-Demo\backend")

from app.recognition.images import load_image  # noqa: E402
from app.recognition.engine import get_engine  # noqa: E402
from app.recognition.pipeline import recognize_image  # noqa: E402

files = sorted(glob.glob(r"D:\StreamGear-Demo\samples\*.jpg"))
print(f"[init] 开始加载引擎，样本 {len(files)} 张", flush=True)
t0 = time.perf_counter()
engine = get_engine()
print(f"[init] 引擎就绪 {time.perf_counter()-t0:.1f}s", flush=True)

seq = (files * 3)[:60]
fails = 0
for i, f in enumerate(seq):
    t = time.perf_counter()
    try:
        with open(f, "rb") as fp:
            image = load_image(fp.read())
        payload = recognize_image(image, engine)
        dt = (time.perf_counter() - t) * 1000
        print(f"[{i+1:02d}/60] {os.path.basename(f)[:20]} {payload.branch:6} {payload.asset_no or '-':12} {dt:6.0f}ms", flush=True)
    except Exception as e:
        fails += 1
        print(f"[{i+1:02d}/60] FAIL {os.path.basename(f)}: {type(e).__name__}: {e}", flush=True)
        traceback.print_exc()
        sys.stdout.flush()
print(f"=== fails={fails} / {len(seq)} ===", flush=True)
