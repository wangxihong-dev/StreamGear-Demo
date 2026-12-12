# -*- coding: utf-8 -*-
"""E2E 总入口：重置 streamgear → 顺序跑 技术员/店长/PC后台 三条用户流。

用法：python -m e2e.run_e2e_all（在 qa/ 目录下）
"""
from __future__ import annotations

import os
import subprocess
import sys

MYSQL = r"C:\Demo\bin\mysql\mysql-8.0.29-winx64\bin\mysql.exe"
PY = r"D:\StreamGear-Demo\.venv\Scripts\python.exe"


def reset_db() -> None:
    """DROP/CREATE streamgear + alembic upgrade head（84 房 / 11 类型）。"""
    subprocess.run(
        [MYSQL, "--host=127.0.0.1", "--user=root", "-e",
         "DROP DATABASE IF EXISTS streamgear; "
         "CREATE DATABASE streamgear CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"],
        check=True, capture_output=True)
    env = dict(os.environ)
    env["DATABASE_URL"] = "mysql+pymysql://demo:example_password@localhost/streamgear"
    env["APP_ENV"] = "dev"
    subprocess.run([PY, "-m", "alembic", "upgrade", "head"],
                   check=True, capture_output=True, env=env, cwd=r"D:\StreamGear-Demo\backend")
    print("[ok] streamgear 已重置并迁移")


def main() -> int:
    reset_db()
    results = []
    for mod in ("e2e.test_tech_flow", "e2e.test_manager_flow", "e2e.test_admin_flow"):
        print(f"\n===== {mod} =====")
        rc = subprocess.call([PY, "-m", mod])
        results.append((mod, rc))
        print(f"===== {mod} -> {'PASS' if rc == 0 else 'FAIL'}({rc}) =====")
    failed = [m for m, rc in results if rc != 0]
    print("\n[E2E 汇总] " + " | ".join(f"{m}={'OK' if rc==0 else 'FAIL'}" for m, rc in results))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
