# StreamGear 后端（FastAPI + 同步 SQLAlchemy 2.0）

直播间设备清点系统后端。技术栈：Python 3.13、FastAPI、**同步** SQLAlchemy 2.0、
Alembic、PyMySQL、Pydantic v2、pyzbar + OpenCV + PaddleOCR。

> 冻结接口契约见 `docs/api-contract.md`，表结构见 `docs/database.md`，
> 架构与识别流水线见 `docs/architecture.md`，部署见 `docs/deployment.md`。
> 阶段 0 的环境实装细节（版本、Windows zbar、3.x API 兼容、坑）见 **`SETUP-NOTES.md`**。

## 1. 本地环境准备（Windows）

```powershell
# 仓库根目录创建虚拟环境（Python 3.13）
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 安装依赖（必须带 -c 约束文件，锁定 paddleocr 传递依赖）
cd backend
pip install -r requirements.txt -c constraints.txt
```

### 1.1 pyzbar 原生库（Windows）

`pyzbar` 只是封装，需要系统 zbar 原生库：

- **Windows**：按 `SETUP-NOTES.md` 第 5 节，将 `libzbar-64.dll`、`libiconv.dll`、
  `libiconv-2.dll` 以及 MSVC 2013 运行库（`msvcr120.dll` 等）放到
  `.venv/Lib/site-packages/pyzbar/`；或直接安装 VC++ 2013 Redistributable。
- **Linux / 容器（部署形态）**：`apt-get install -y libzbar0`（Dockerfile 已含）。

### 1.2 预置 PaddleOCR 模型（禁止运行时公网下载）

仓库在 `backend/models/paddleocr` 提供三组模型文件。目录应包含以下内容。

```
backend/models/paddleocr/
├── det/   # PP-OCRv5_mobile_det
├── rec/   # PP-OCRv5_mobile_rec
└── cls/   # PP-LCNet_x1_0_textline_ori
```

每个子目录含 `inference.json`、`inference.pdiparams`、`inference.yml`。
模型目录通过环境变量 `OCR_MODEL_DIR` 指定，容器内由 compose 只读挂载到
`/app/models/paddleocr`（见 `docs/deployment.md` 6.3）。首次部署的挂载配置见[安装指南](../docs/install.md)。

## 2. 配置

复制环境变量模板并按实际填写（密钥、口令、数据库、飞书 Webhook 等）：

```powershell
Copy-Item ../.env.example ../.env
```

环境变量全表见 `docs/deployment.md` 第 3 节。`.env` 不提交 Git。

识别调参相关（均有默认值，见 `app/core/config.py`；定稿依据见 `SETUP-NOTES.md` 第 11~16 节）：
`OCR_GREEN_MIN_SCORE=0.85`、`OCR_YELLOW_MIN_SCORE=0.60`、
`OCR_DET_LIMIT_SIDE_LEN=1280`、`OCR_FALLBACK_BUDGET_SECONDS=4.5`、`OCR_CONCURRENCY=2`。

## 3. 数据库迁移、启动、评测

迁移连接串由环境变量 `DATABASE_URL` 注入（alembic.ini 不写死口令）。

```powershell
# 方式一：docker compose 起 MySQL（见 docs/deployment.md 6.1）
# 方式二：本机无 Docker 时，按 SETUP-NOTES.md 第 9 节起 MySQL 8 免安装版
#   建库：CREATE DATABASE streamgear CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

# 配置本次终端的连接串（PowerShell；本地 root 空口令示例）
$env:DATABASE_URL = "mysql+pymysql://root:replace_with_random_database_password@127.0.0.1:3306/streamgear?charset=utf8mb4"

# 建表与种子数据（84 房间 + 11 资产类型），重复执行幂等
python -m alembic -c alembic.ini upgrade head

# 验证种子数量（应为 84 / 11）
mysql --host=127.0.0.1 --user=root streamgear -e `
  "SELECT (SELECT COUNT(*) FROM room) AS rooms, (SELECT COUNT(*) FROM asset_type_dict) AS types;"

# 核对模型与库结构零漂移
python -m alembic -c alembic.ini check

# 启动开发服务（APP_ENV=dev 时挂载 /uploads 静态目录）
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 识别流水线离线评测（阶段 3 落地；不连 DB、不发网络）
python -m scripts.eval_recognition --samples ../samples --out eval.csv
```

## 4. 测试

```powershell
python -m pytest
```

## 5. 目录结构

```
backend/
├── app/
│   ├── api/           # 路由层（薄）：按 api-contract 分模块
│   ├── core/          # config、统一响应、异常、安全、依赖
│   ├── db/            # base、session、models
│   ├── recognition/   # images/decode/ocr/extract/engine/pipeline
│   ├── repositories/  # 数据访问
│   ├── schemas/       # Pydantic DTO
│   └── services/      # 业务逻辑
├── alembic/versions/  # 迁移脚本
├── scripts/           # eval_recognition.py 等离线脚本
├── tests/             # pytest 单元测试
├── requirements.txt   # 直接依赖
├── constraints.txt    # 传递依赖版本锁定
├── SETUP-NOTES.md     # 环境实装与各阶段验证记录
└── CONTRACT-ISSUES.md # 冻结文档矛盾/与运行时不符之处及处理建议
```
