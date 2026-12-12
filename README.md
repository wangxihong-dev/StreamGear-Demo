# StreamGear 直播间设备智能清点系统

面向直播团队的设备清点系统：现场人员用手机 H5 拍摄设备资产标签，系统通过 OCR 自动识别资产编号并生成清点记录；管理员在 PC 后台完成批次管理、进度看板、待办处理、记录台账与四类清单导出，清点结果可一键发送到飞书群。

- 当前版本：v0.3.1
- 运行形态：本地化私有部署（MySQL + FastAPI + Vite 三进程）
- **本目录为完整自包含运行包（2026-11-16）**：源码、Python 虚拟环境、Node 运行时、便携 MySQL（含数据）、OCR 模型全部内置，本机双击即用；全部启动脚本使用相对路径，整个文件夹可整体移动。

## 快速开始（本机）

双击桌面「启动StreamGear.bat」即可。脚本按 MySQL(3306) → 后端(8000) → 前端(5173) 顺序启动，全部组件均从本文件夹加载，已在运行的服务自动跳过，就绪后自动打开 H5 页面。

三个服务窗口出现以下字样即就绪，使用期间保持窗口打开：

| 窗口 | 就绪字样 |
| --- | --- |
| StreamGear-1-MySQL | ready for connections |
| StreamGear-2-Backend | Uvicorn running on http://0.0.0.0:8000 |
| StreamGear-3-Frontend | Local: http://localhost:5173/ |

后端首次启动 OCR 引擎需预热，期间拍照接口返回 5030「识别服务启动中」，稍候即可，不影响其他功能。

## 访问入口

| 入口 | 地址 | 说明 |
| --- | --- | --- |
| H5 清点页 | http://localhost:5173/h5/ | 免登录，选择身份并填姓名；手机访问用 http://<电脑IP>:5173/h5/（同一 WiFi，电脑查 IP 用 ipconfig） |
| PC 后台 | http://localhost:5173/admin/ | 口令登录（默认 change_me_admin），Cookie 有效期 12 小时 |

后台口令配置在 `backend/app/core/config.py`，正式使用前建议修改并重启后端。

## 功能特性

- 拍照识别：PaddleOCR 本地推理（CPU），识别结果四色分流（绿-直接入库 / 黄-人工确认 / 橙-重拍后手动输入 / 无码登记）
- 集中盘点：按批次、房间、颜色认领组织多人协同清点，同批次同房间同编号硬拦截去重
- 房间管理：新增、编辑、启停用、删除（含"仅当前批次 / 全部历史"范围对话框）
- 进度看板：按楼层、区域、认领人筛选的实时进度与统计，支持房间改派
- 待办工作台：未处理项与待补录记录聚合处理，支持催办
- 记录台账：查询、编辑、补录、软删除与台账历史追溯
- 导出：按房间盘点表、无码清单、重复编码清单、损坏清单
- 飞书集成：群消息预览与发送（按身份路由 webhook，可配加签）

## 技术栈

| 层 | 技术 |
| --- | --- |
| 后端 | Python、FastAPI、SQLAlchemy、Alembic（迁移至 0004）、PaddleOCR |
| 前端 | Vue 3、TypeScript、Vite、Element Plus（后台）、Pinia（H5 双端同一工程） |
| 数据库 | MySQL 8.0.29 便携版（库名 streamgear，root 空密码，仅本机开发使用） |
| 运行时 | 内置 .venv（Python 虚拟环境）、runtime\node（Node 运行时）、runtime\mysql（便携 MySQL 含数据） |
| 部署 | 本地三进程启动脚本；另附 Docker Compose / Nginx 部署配置（deploy/） |

## 目录结构

```
StreamGear/
├── README.md                  # 本文件
├── .env.example               # 环境变量模板（其他环境部署时复制为 .env 填真实值）
├── .gitignore
├── start-streamgear.ps1       # 一键启动主控脚本（相对路径，桌面 bat 调用它）
├── scripts/                   # 三个服务的启动批处理（MySQL / 后端 / 前端）
├── .venv/                     # 内置 Python 虚拟环境（后端依赖，含 PaddleOCR）
├── runtime/
│   ├── mysql/                 # 便携 MySQL 8.0.29（含 data 数据目录，my.ini 已指向本目录）
│   └── node/                  # Node.js 运行时（前端 dev server 使用）
├── backend/                   # FastAPI 后端 v0.3.1
│   ├── app/                   #   应用源码（API、服务、识别引擎、核心配置）
│   ├── alembic/               #   数据库迁移（当前 0004）
│   ├── models/paddleocr/      #   OCR 模型资源（det/rec/cls 三套，约 27MB，已预置无需下载）
│   ├── scripts/               #   后端辅助脚本
│   ├── tests/                 #   测试
│   ├── requirements.txt       #   Python 依赖清单
│   ├── constraints.txt        #   依赖版本约束
│   ├── .env                   #   开发配置（DATABASE_URL、OCR_MODEL_DIR）
│   ├── alembic.ini / Dockerfile
│   └── README.md / SETUP-NOTES.md 等开发文档
├── frontend/                  # Vue3 前端 v0.3.1（H5 与 PC 后台双端）
│   ├── src/                   #   源码（views、api、router、store、mock）
│   ├── public/ / docs/
│   ├── node_modules/          #   前端依赖（已内置，dev server 直接可用）
│   ├── package.json / package-lock.json
│   ├── vite.config.ts / tsconfig.json
│   ├── index.html / admin.html
│   └── .env.development / .env.production
├── deploy/                    # docker-compose.yml、nginx.conf、备份脚本
├── docs/                      # 设计文档（最新版）
│   ├── PRD.md                 #   产品需求
│   ├── api-contract.md        #   接口契约 v1.2（前后端唯一事实来源）
│   ├── architecture.md        #   架构设计
│   ├── database.md            #   数据库设计
│   ├── deployment.md          #   部署文档
│   └── StreamGear新手使用说明书.docx  # 面向使用者的图文说明书
├── samples/                   # 测试用标签照片样本（26 张）与说明
├── manual/                    # 说明书生成脚本与素材（build_manual.py、截图等）
├── portfolio/                 # 方案书、PPT、架构图等展示材料
├── prompts/                   # 多 Agent 协作提示词记录
└── qa/                        # 测试资产
```

## 在其他电脑全新部署（参考）

本运行包内的 .venv、node_modules、便携 MySQL 均为本机 Windows 环境构建，在其他电脑上建议按源码重新搭建：Python 3.10+、Node.js 18+、MySQL 8。

1. 数据库：创建空库 `streamgear`（utf8mb4）。
2. 后端：`cd backend` → 新建 venv → `python -m pip install -r requirements.txt` → 按实际修改 `.env` 的 `DATABASE_URL`（OCR 模型已预置，保持 `OCR_MODEL_DIR=./models/paddleocr`）→ `alembic upgrade head` → `python -m uvicorn app.main:app --host 0.0.0.0 --port 8000`。
3. 前端：`cd frontend` → `npm install` → 设置 `VITE_USE_MOCK=false` → `npm run dev`。
4. Docker 部署可参考 `deploy/` 与 `docs/deployment.md`。

## 说明

- 数据库数据位于 `runtime/mysql/data`，上传照片运行时写入 `backend/uploads`（自动生成）。
- 未包含 dist 构建产物、.git 版本库、日志与缓存；原 D 盘各 project 历史目录已在验证本包可独立运行后移入回收站。
- 接口细节以 `docs/api-contract.md` 为准；新手操作步骤见 `docs/StreamGear新手使用说明书.docx`。
