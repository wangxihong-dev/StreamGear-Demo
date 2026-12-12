# StreamGear 直播间设备清点系统 技术架构设计（architecture.md）

| 项目 | 内容 |
|---|---|
| 文档版本 | v1.2（v1.0 基于 PRD v0.2；**v0.3 增量**：第 13 章 PC 后台增强设计，覆盖 F-02 增强、F-18~F-24；原"风险与待确认"顺延为第 14 章；**v0.3.1 增量**：13.14 房间强制级联软删（迁移 0004）、3 处契约订正、橙分支手动输入门槛 3→1） |
| 编写日期 | 2026-10-18（v1.1 增量：2026-10-22） |
| 阅读对象 | 后端、前端、测试工程师；与 `api-contract.md`、`database.md`、`deployment.md` 共同构成开发事实源 |
| 需求依据 | `docs/PRD.md` v0.3（唯一需求依据，本文不修改任何需求口径） |
| 适用阶段 | 一期（P0：F-01~F-11、F-17；P1：F-12~F-16；**v0.3 PC 后台增强：F-02 增量、F-18~F-24**） |

> 本文出现的所有枚举值、字段名、错误码、模板文案均为冻结口径，与 PRD 第 8、9 章及 `api-contract.md`、`database.md` 一致；如需变更，必须先回写文档并通知后端、前端、测试三方。

---

## 1. 总体架构

### 1.1 架构图（Mermaid）

```mermaid
flowchart LR
    subgraph 客户端
        H5[手机 H5<br/>系统浏览器 / 微信内置浏览器<br/>Vant]
        ADM[PC 后台<br/>Element Plus]
    end
    subgraph 内网单机 Docker Compose
        N[Nginx<br/>静态资源 /h5 /admin<br/>反代 /api<br/>静态 /uploads]
        B[FastAPI 后端<br/>同步 SQLAlchemy 2.0<br/>单进程内识别引擎单例<br/>线程池处理同步端点]
        M[(MySQL 8.0<br/>utf8mb4 / utf8mb4_unicode_ci)]
        D[(本地磁盘卷<br/>uploads 原图 + 缩略图)]
    end
    H5 -->|拍照压缩后 multipart 上传| N
    ADM -->|口令 token 在 HttpOnly Cookie| N
    N -->|/api/| B
    B -->|PyMySQL 同步| M
    B -->|临时文件→正式目录移动| D
    N -->|/uploads/ 缓存7天| D
    B -->|纯文本消息 出站 HTTPS| F[飞书自定义机器人<br/>技术群 / 店长群]
```

### 1.2 ASCII 架构与请求链路

```
手机 H5 / PC 浏览器
        │  HTTP（内网）
        ▼
┌──────────────────────────────────────────────┐
│ Nginx（容器，80 端口，唯一对外入口）            │
│  · /h5/、/admin/   前端静态资源（Vite 构建产物）│
│  · /api/           反代 → backend:8000        │
│  · /uploads/       照片静态服务（只读卷，缓存） │
└──────────────────────────────────────────────┘
        │ /api/
        ▼
┌──────────────────────────────────────────────┐
│ FastAPI（容器，单 uvicorn worker，同步）        │
│  lifespan 启动：初始化并预热识别引擎（单例）     │
│  同步 def 端点 → anyio 线程池；OCR 并发受信号量 │
│  分层：api → services → repositories → DB      │
│  识别：app/recognition（EXIF→解码→OCR→提取）    │
└──────┬───────────────────────────────┬───────┘
       │ 同步 SQLAlchemy 2.0 / PyMySQL  │ 本地磁盘
       ▼                                ▼
┌──────────────┐              ┌──────────────────┐
│ MySQL 8.0    │              │ uploads 命名卷    │
│ 5 张表 + 种子 │              │ 原图永久 + 缩略图 │
└──────────────┘              └──────────────────┘
       │ 出站（仅发送群消息时）
       ▼
  飞书自定义机器人 Webhook ×2（技术群、店长群，纯文本）
```

### 1.3 为什么是这个形态

- 单机内网、4–6 人低并发、无公网依赖，**没有任何必要引入消息队列、对象存储、缓存、微服务**；
- 识别（尤其 PaddleOCR）是本系统唯一重负载，且为 CPU 原生计算，**单进程内单例 + 线程池**即可吃下并发（论证见第 4 节）；
- 照片写本地磁盘并由 Nginx 直接静态服务，后端不需要承担图片流量；
- 飞书 Webhook 是唯一出站调用，且仅在用户点击"发送"时触发。

### 1.4 技术栈（已决策，不得更改或增减重型组件）

| 层 | 选型与约束 |
|---|---|
| 后端 | Python 3.13、FastAPI、**同步 SQLAlchemy 2.0（禁止 async session / async ORM）**、Alembic、Pydantic v2 |
| 数据库 | MySQL 8.x，utf8mb4 / utf8mb4_unicode_ci，PyMySQL 驱动 |
| 识别 | pyzbar（条形码）、OpenCV `QRCodeDetector`（二维码）、PaddleOCR（`use_angle_cls=True, lang='ch'`，3.x 兼容见 14.2 第 13 条）、Pillow（`ImageOps.exif_transpose`） |
| 前端 | Vue3 + Vite + TypeScript；H5 用 Vant，PC 用 Element Plus；axios；compressorjs 拍照压缩；兼容系统浏览器与微信内置浏览器 |
| 导出 | openpyxl（损坏清单内嵌缩略图） |
| 飞书 | 自定义机器人 Webhook ×2（技术群、店长群），纯文本；兼容"关键词"与"加签"两种安全设置 |
| 部署 | Docker Compose 单机内网：mysql、backend、nginx 三服务；照片本地磁盘，Nginx 静态服务 |
| 配置 | 环境变量（.env）；任何密钥不上传仓库 |
| 禁止 | Redis、Celery/任何消息队列、MinIO/对象存储、微服务、异步 ORM、RAG/向量库、登录账号与 RBAC（PC 仅一个固定口令） |

---

## 2. 完整目录结构

> 代码工程师按此骨架落地；本文只冻结结构与职责，不写实现代码。

### 2.1 后端 `backend/`

```
backend/
├── Dockerfile                 # 后端镜像（apt 装 libzbar0；内网 pip 镜像构建参数）
├── requirements.txt           # 依赖（锁定大版本）
├── alembic.ini                # 后端工程师 alembic init 生成后按 deployment.md 改 sqlalchemy.url
├── alembic/
│   ├── env.py                 # 迁移环境（导入 db.base 与全部 models）
│   ├── script.py.mako
│   └── versions/
│       ├── 0001_create_tables.py      # 迁移1：建 5 张表（含全部索引约束）
│       ├── 0002_seed_data.py          # 迁移2：84 个预置房间 + 11 类资产类型
│       └── 0003_v03_batch_device_admin.py  # v0.3 迁移3：stocktake 地图/软删/active_key、device_record dup_handle_*（database.md 9.3）
├── app/
│   ├── main.py                # FastAPI 实例、lifespan（引擎初始化/预热/关闭）、路由注册、统一异常处理；启动时确保 uploads/maps 目录存在
│   ├── core/
│   │   ├── config.py          # pydantic-settings 读取环境变量（含默认值与校验；v0.3 增 BATCH_MAPS_MAX=20）
│   │   ├── response.py        # 统一响应体 {code,message,data}、业务异常类、错误码常量（v0.3 增 4095/4096）
│   │   ├── security.py        # 后台口令校验、itsdangerous token 签发/校验
│   │   └── deps.py            # 同步 Session 依赖、admin 口令依赖、分页参数
│   ├── db/
│   │   ├── base.py            # DeclarativeBase、统一命名约定（索引/约束名）
│   │   ├── session.py         # create_engine + sessionmaker（同步）
│   │   └── models/            # 5 个 SQLAlchemy 模型：stocktake（v0.3 +batch_maps/is_deleted/deleted_at/active_key）/room/room_claim/device_record（v0.3 +dup_handle_*）/asset_type_dict
│   ├── schemas/               # Pydantic v2 请求/响应模型（按 api-contract.md 定义，是前后端契约的代码形态）
│   │   ├── common.py          # 统一响应、分页包装
│   │   ├── batch.py、room.py、claim.py、record.py、submit.py、dashboard.py、dict.py、export.py、admin.py
│   │   ├── batch_admin.py     # v0.3：自主创建/重开/删除/地图请求与 BatchMapImage DTO
│   │   ├── room_detail.py     # v0.3：房间详情响应（房间+认领+异常汇总+明细分页）
│   │   ├── admin_record.py    # v0.3：手动新增（JSON/multipart）、编辑补全、dup-handle 请求
│   │   ├── todo.py            # v0.3：待办计数与条目
│   │   ├── ledger.py          # v0.3：台账搜索结果、历史轨迹
│   │   └── reminder.py        # v0.3：催办请求与文案响应
│   ├── api/
│   │   └── v1/                # 路由层（薄）：参数校验、调用 service、包装响应
│   │       ├── batches.py rooms.py claims.py managers.py recognition.py records.py
│   │       ├── submit.py feishu.py dashboard.py asset_types.py exports.py admin.py
│   │       ├── admin_batches.py   # v0.3【admin】POST /admin/batches、reopen、DELETE、maps 增删；batches.py 内增 GET /{id}、GET /{id}/maps（H5 只读）
│   │       ├── admin_rooms.py     # v0.3【admin】GET /admin/rooms/{id}/detail（F-18）、POST /admin/rooms/{id}/records（F-19 手动新增）
│   │       ├── admin_records.py   # v0.3【admin】PUT /admin/records/{id}（F-20 编辑补全）、PUT /admin/records/{id}/dup-handle（F-23）
│   │       ├── admin_todos.py     # v0.3【admin】GET /admin/todos（F-21）
│   │       ├── admin_ledger.py    # v0.3【admin】GET /admin/ledger/search、/history（F-22）
│   │       └── admin_reminders.py # v0.3【admin】POST /admin/reminders（F-24，仅返回文案）
│   ├── recognition/           # 识别引擎（纯计算，无 DB）
│   │   ├── engine.py          # RecognitionEngine 单例：lazy 初始化 + 预热 + 并发信号量
│   │   ├── pipeline.py        # 流水线编排：EXIF→解码→OCR→提取，返回统一识别结果
│   │   ├── decode.py          # pyzbar 条码 + OpenCV 二维码，0/90 双向解码（可恢复四方向）
│   │   ├── ocr.py             # PaddleOCR 封装（角度分类、中文模型、3.x 参数兼容、原始文本收集）
│   │   ├── extract.py         # 编号正则、多方向一致性、置信度分级、A/B 型字段提取
│   │   └── images.py          # Pillow 工具：EXIF 校正、JPEG 归一化、缩略图生成
│   ├── services/              # 业务逻辑（无框架依赖，可单测）
│   │   ├── batch_service.py   # 当日批次幂等创建、daily 懒创建、结束批次；**v0.3 扩展：自主创建（任意日期/默认名）、重开、删除（空硬删/非空级联软删事务）、地图增删、批次详情**
│   │   ├── claim_service.py   # 认领/追加/改派，并发冲突靠 DB 唯一约束兜底；**v0.3 增按批次失效认领（级联软删用）**
│   │   ├── recognition_service.py  # 上传事务：临时文件→识别→查重→建草稿→落正式目录
│   │   ├── record_service.py  # 手动建记录、无码登记、黄确认、编辑、损坏、软删除；**v0.3 扩展：后台手动新增（不识别）、编辑补全（损坏+照片管理）、dup-handle 标记**
│   │   ├── dedup_service.py   # 编号规范化与三级查重（同房间/跨房间/跨批次）；**v0.3 手动新增/编辑必须复用，不另写查重**
│   │   ├── submit_service.py  # 未处理项检查、提交回写、待补录
│   │   ├── message_service.py # 群消息纯函数（5 模板）+ 统计口径；**v0.3 增催办文案纯函数 build_reminder（不发网络）**
│   │   ├── feishu_service.py  # 加签/关键词兼容、httpx 同步发送、失败可重试
│   │   ├── dashboard_service.py # 看板行模型、异常计数、负责人汇总、待补录筛选；**v0.3 房间状态/异常计数函数下沉供 room_detail、todo 复用**
│   │   ├── room_detail_service.py # v0.3 新增：房间详情聚合（房间+认领+提交状态+异常汇总+明细分页），F-18
│   │   ├── todo_service.py    # v0.3 新增：6 类待办计数与明细分页（uncertain/duplicate_code/no_code/damaged/recheck/unsubmitted），F-21
│   │   ├── ledger_service.py  # v0.3 新增：跨批次台账搜索（编号分组）、按编号历史轨迹，F-22
│   │   ├── dict_service.py    # 类型搜索/沉淀/停用/合并、名称自动补全
│   │   ├── export_service.py  # openpyxl 盘点表与三类异常清单（缩略图内嵌）
│   │   └── storage_service.py # 临时文件、正式路径、JPEG 与缩略图、失败清理；**v0.3 增 save_map/delete_map/delete_batch_maps（uploads/maps）**
│   ├── repositories/          # 数据访问（同步查询/写入，唯一约束冲突转业务错误）
│   │   ├── batch_repo.py      # **v0.3：批次查询统一 is_deleted=0 收口；active 唯一查询、地图 JSON 读写、有效计数、级联软删**
│   │   ├── record_repo.py     # **v0.3：手动新增落库、dup_handle 更新、待办/台账聚合查询**
│   │   ├── claim_repo.py      # **v0.3：按批次统计 active 数、按批次置 released**
│   │   ├── room_repo.py、dict_repo.py
│   └── tests/                 # pytest 单测（message_service 纯函数、dedup 顺序、正则为重点；v0.3 追加：删除/重建/级联、地图、待办、台账）
├── scripts/
│   └── eval_recognition.py    # 离线识别评测脚本（不依赖 MySQL，职责见第 11 节）
└── tests/ （如与 app/tests 合并，由后端工程师二选一，本文以 app/tests 为准）
```

### 2.2 前端 `frontend/`（单 Vite 工程，两套入口）

```
frontend/
├── package.json               # 依赖与脚本（已交付，只写依赖，不实现页面）
├── vite.config.ts             # 前端工程师实现：base=/h5/ 与 /admin/ 多页/多入口、按需引入插件、dev 代理 /api 与 /uploads
├── tsconfig.json
├── index.html                 # H5 入口页（/h5/）
├── admin.html                 # PC 后台入口页（/admin/）
├── public/
└── src/
    ├── main-h5.ts             # H5 启动：Vant 按需、pinia、/h5 路由
    ├── main-admin.ts          # 后台启动：Element Plus 按需、pinia、/admin 路由
    ├── App-h5.vue / AppAdmin.vue
    ├── router/
    │   └── index.ts           # 两套路由树（懒加载）：/h5/* 与 /admin/*
    ├── api/
    │   ├── http.ts            # axios 实例：baseURL、统一解包 {code,message,data}、错误码弹窗/跳转、超时；v0.3 处理 4095（弹级联确认）/4096（已存在提示）
    │   ├── batches.ts claims.ts rooms.ts managers.ts recognition.ts records.ts
    │   ├── submit.ts feishu.ts dashboard.ts assetTypes.ts exports.ts admin.ts
    │   ├── adminBatches.ts    # v0.3：4.5 自主创建、4.6 重开、4.7 删除(force)、4.8/4.9 地图增删
    │   ├── batchMaps.ts       # v0.3：4.10 批次详情、4.11 地图列表（H5 认领页与 PC 共用）
    │   ├── roomDetail.ts      # v0.3：17.1 房间详情
    │   ├── adminRecords.ts    # v0.3：18.1 手动新增、18.2 编辑补全、18.3 dup-handle
    │   ├── todos.ts           # v0.3：19.1 待办
    │   ├── ledger.ts          # v0.3：20.1 搜索、20.2 历史
    │   └── reminders.ts       # v0.3：21.1 催办文案
    ├── views/
    │   ├── h5/                # 欢迎页、技术首页、颜色认领（v0.3 内嵌地图查看）、房间清点、结果卡片、无码登记、提交预览
    │   └── admin/             # 口令登录、批次管理、看板、房间管理、字典管理、待补录、导出
    │       ├── Batches.vue    # v0.3 增强：新建批次弹窗、重开/删除（4095 级联确认）、地图上传/管理
    │       ├── Dashboard.vue  # v0.3 增强：房间名/详情点击跳 RoomDetail、未提交催办入口
    │       ├── RoomDetail.vue # v0.3 新增：房间信息卡+异常汇总+设备明细分页+新增/编辑/重复处理（F-18~F-20、F-23）
    │       ├── Todos.vue      # v0.3 新增：6 类待办（Recheck 并入；删除原 Recheck.vue 独立导航与路由）
    │       └── Records.vue    # v0.3 重定位：跨房间/全局记录查询；台账搜索与历史轨迹并入此页（单一搜索入口）
    ├── components/            # 拍照/相册按钮、压缩上传、四级分支卡片、损坏编辑、大图预览
    ├── stores/                # Pinia：identity（身份+姓名 localStorage）、currentBatch、roomContext
    ├── utils/
    │   ├── compress.ts        # compressorjs 参数（见 5.2）
    │   ├── upload.ts          # 上传队列、"识别中"、失败重试（不做离线自动补传）
    │   └── format.ts          # 时间/枚举展示文案
    └── styles/
```

### 2.3 部署 `deploy/`

```
deploy/
├── docker-compose.yml         # 三服务编排（已交付）
├── nginx.conf                 # 静态 + 反代 + /uploads（已交付）
├── Dockerfile.nginx           # node 构建前端 → nginx 托管（多阶段，已交付）
├── backup/
│   ├── db_backup.sh           # mysqldump 定时脚本（deployment.md 第 5 节给脚本）
│   └── restore.sh             # 恢复说明脚本（后端/运维补全）
└── mysql/                     # 如需自定义 my.cnf 放这里（一期默认参数即可，留空）
```

---

## 3. 识别流水线（核心，必须可实现）

### 3.1 总流程

```
前端拍照/相册 → compressorjs 压缩 → multipart 上传
   │
   ▼
[1] 接收为字节流，写临时文件 uploads/.tmp/{uuid}.jpg（先不建任何记录）
   │
   ▼
[2] Pillow 打开；ImageOps.exif_transpose 按 EXIF Orientation 校正方向；
    统一转 RGB；得到"校正后原图"
   │
   ▼
[3] 条形码通道：pyzbar.decode 在 0°/90° 两张图上依次尝试（一维条码对 180°
    旋转对称，0° 即可读出上下颠倒的条码；90° 同时覆盖 270° 侧躺），
    任一方向解码成功即停止整个解码阶段
   │ 失败
   ▼
[4] 二维码通道：cv2.QRCodeDetector().detectAndDecode 同样在 0°/90° 两张图上
    依次尝试（二维码本身方向无关），任一方向成功即停止
   │ 均失败
   ▼
[5] PaddleOCR（仅解码失败时）：开启行内角度分类(use_textline_orientation)、
    中文模型，按方向对 (0,180)→(90,270) 处理：首方向完整 OCR 命中编号后，
    对其旋转 180° 的"编号行裁剪"做一次轻量复核（约 100ms）得到第二方向独立
    读数，替代完整 OCR 再跑一遍（约 1.5~2s）；侧躺竖排走 90/270 裁剪复核；
    首方向无候选才补跑反方向完整 OCR；无候选兜底方向受 4.5s 总预算保护
   │
   ▼
[6] 编号提取（正则仅用于置信度判定，不拦截任何格式）
   → 置信度分级 → 统一返回结构（含 branch=green/yellow/orange）
   │
   ▼
[7] 服务层按分支处理：绿→查重→建记录；黄→建 uncertain 草稿返回确认；
    橙→删临时文件、不建记录；随后成功的记录把临时文件原子移动到正式路径
```

### 3.2 方向与解码约定（26 张样本标定后定稿）

- 旋转通过 `Image.transpose(Image.ROTATE_90/180/270)`（或 numpy `np.rot90`）生成，不修改原图；
- **解码阶段只扫 0°/90°**（`decode.DEFAULT_ANGLES=(0,90)`），顺序固定：**先条码（pyzbar）0/90，再二维码（OpenCV）0/90**，命中即停。理由：
  - 一维条码对 180° 旋转对称（条码上下颠倒，pyzbar 在 0° 仍可解码）；
  - 二维码本身方向无关；90° 与 270° 同属侧躺方向类，扫一个即可；
  - 26 张真实样本上，0/90 与四方向的解码命中**完全一致**，解码耗时减半；
  - 极少数 180/270 漏网由后续 OCR 兜底（PaddleOCR 行内角度分类 + 方向对裁剪复核），不影响最终识别率；
  - 排查/调参时可传 `full_four_angles=True` 恢复完整四方向（`FULL_ANGLES=(0,90,180,270)`）。
- **OCR 方向策略**：方向对 `(0,180)→(90,270)`，每对先在首方向跑一次完整 OCR（行内角度分类负责行内倒置，故首方向已能读出倒置标签）；命中横排编号后，对首方向旋转 180° 的编号行裁剪（外扩 `CROP_PAD=4px`）做一次轻量复核（角度分类 + 单行识别，约 100ms）取得第二方向独立读数，不再完整 OCR 一遍；编号行竖排（高 > 宽 × `VERTICAL_BBOX_RATIO=1.4`）时裁剪转 90/270 复核；首方向无候选才补跑反方向完整 OCR。无候选兜底方向的完整 OCR 受 `OCR_FALLBACK_BUDGET_SECONDS=4.5` 总预算保护（首个方向不受限），避免无标签照片跑满四方向（约 6s）。
- 解码结果明文即资产编号，直接作为 `asset_no`，`code_type=barcode/qrcode`；
- 解码结果同样做 trim（见第 6 节），但**不做大小写转换**；
- EXIF 校正后仍倒置的照片（如某些安卓相机不写 Orientation）由上述 OCR 方向兜底覆盖（PRD 场景 11）。

### 3.3 编号正则（只用于置信度，不用于拦截）

在 `extract.py` 中定义以下规则，覆盖 PRD 给出的历史编号形态：

| 形态 | 示例 | 正则（Python，对 OCR 文本去空格干扰后匹配） |
|---|---|---|
| 10 位数字（2024 开头） | 2091071463、2091070760 | `(?<!\d)20\d{8}(?!\d)` |
| 8 位数字（1000 开头） | 10991108、10995631 | `(?<!\d)10\d{6}(?!\d)` |
| WJ-X-xxxx 前缀 | WJ-X-0001 | `WJ-[A-Za-z]-\w+` |

规则：

1. 正则命中 → 视为"位数/形态可疑度低"的证据之一；**正则未命中绝不拦截、绝不判橙**，只影响 high/medium 分级（见 3.4）；
2. OCR 文本可能含空格，可在匹配前**仅对数字序列内部**做去空格尝试（如 `2091 0714 63`），但最终落库的编号仍按 OCR 识别到的字符 trim 后呈现，由人工确认；
3. 手动输入（橙分支/点改）不做任何正则校验（PRD Q-23：格式提示但不硬拦）。

### 3.4 置信度分级（可执行规则）

记 OCR 单方向结果为该方向的"候选编号 + 逐字符置信度"（PaddleOCR 返回字符/文本框置信度，按字符取平均或最小值）。

| 分支 | branch | 判定条件（按顺序，先命中先生效） | code_type | confidence |
|---|---|---|---|---|
| 绿 | `green` | 条码或二维码任一方向解码成功 | barcode / qrcode | high |
| 绿 | `green` | 未解码，但 OCR 提取到编号且**同时满足**：① ≥2 个方向独立读数一致（首方向完整 OCR + 反方向编号行裁剪复核，或 90/270 裁剪复核）提取出**完全相同**的编号；② 编号逐字符置信度最小值 ≥ 0.85（阈值写配置，评测脚本标定）；③ 命中 3.3 任一正则 | ocr | high |
| 黄 | `yellow` | OCR 提取到疑似编号，但满足任一：① 仅 1 个方向命中；② 多方向结果有 1~2 位不一致（取并集，给出疑似位）；③ 逐字符置信度最小值在 0.60~0.85；④ 未命中任何正则（位数可疑） | ocr | medium |
| 橙 | `orange` | 解码与 OCR 均未提取到任何编号候选（或候选为空串） | — | — |

黄分支必须在返回中给出：

- `asset_no`：疑似编号（取置信度最高方向的结果；多方向有分歧的字符位用 `?` 占位，如 `20240?1463`）；
- `suspect_positions`：疑似字符位下标数组（0 起），供前端在输入框高亮；
- 前端放大展示照片、预填编号；**人工确认或修改后**再次提交，落库 `code_type=manual`、`confidence=manual`（PRD Q-25）。

**参数标定状态（26 张真实样本，详见 backend/SETUP-NOTES.md）**：

- 已用 `scripts/eval_recognition.py` 对 26 张样本评测：绿 18 / 黄 7 / 橙 1（唯一橙为无标签照片，分支正确），绿+黄 96.2%；阶段 5 复跑平均 1390ms、P95 2054ms（满足 3s 预算）。
- 定稿参数（均已落入 `app/core/config.py`）：
  - `OCR_GREEN_MIN_SCORE=0.85`、`OCR_YELLOW_MIN_SCORE=0.60`：实测阈值维持不变；
  - `OCR_DET_LIMIT_SIDE_LEN=1280`：检测网络输入长边（初始建议 960）。实测 1280 能检出标签上的小号资产编号，耗时与 960 基本持平；1600 检出率不再提升但耗时翻倍；
  - `OCR_FALLBACK_BUDGET_SECONDS=4.5`：无候选兜底方向的完整 OCR 总预算（秒），超时不再补跑剩余方向；成功路径（≤2 次完整 OCR）不受影响；
  - `CROP_PAD=4`：编号行裁剪复核外扩像素；外扩过大会导致固定宽高 resize 丢字；
  - `VERTICAL_BBOX_RATIO=1.4`：编号行高 > 宽 × 1.4 判为竖排，改走 90/270 复核；
  - 解码方向 `DEFAULT_ANGLES=(0,90)`（见 3.2）。
- 样本量尚未达到 30–50 张的准入建议，上线前继续补充模糊/反光/磨损/仅条码/仅文字各类样本，用同一脚本复核阈值后再冻结。

阈值（0.85 / 0.60、方向数、去空格策略）的初始值已按上述结果初步标定；任何参数调整都必须重跑 `scripts/eval_recognition.py` 并把结果与失败样本清单归档。

### 3.5 A/B 型标签字段提取

只自动带出、不逐项确认（PRD Q-28），允许粗糙，用户可直接改：

- **A 型**（条码 + 编号 + 资产类型 + 品牌 + SKU，如"圆刚 GC553-g2 采集卡 / 2091071463"）
  - `asset_type`：用 OCR 文本行与预置 11 类关键词表（含常见别名，如"采集卡/视频采集"）做包含匹配；命中则带出，未命中留空由用户选；
  - `brand`：维护品牌关键词表（圆刚/AVerMedia、金贝、大疆、铁三角等，可配置 json 或代码常量，后续可扩展）；
  - `sku`：在编号行之外、与品牌/类型词**版面邻近**（同文本行或上下相邻行）的字母数字混合短串（如 `GC553-g2`），正则 `[A-Za-z0-9]+-[A-Za-z0-9\-]+` 邻近匹配；
  - `asset_name`：A 型用"品牌 + SKU + 类型"拼接（如 `圆刚 GC553-g2 采集卡`），拼接任一段缺失则跳过该段；
- **B 型**（条码 + 二维码 + 编号 + 资产名称，如"大疆无线麦克风 / 10991108"）
  - `asset_name`：取与编号行版面邻近（通常在编号上方）的最长中文文本行；
  - 类型、品牌、SKU 留空/按关键词表顺带匹配，不做强行推断。
- 关键词表只做"带出"，匹配不到不报错、不阻塞；所有带出字段在结果卡片上都可直接编辑。
- `ocr_raw_text`：保留 OCR 全部文本行（按行拼接，含换行），用于溯源与待补录核对。

### 3.6 识别统一返回结构

识别引擎与上传接口对识别部分统一返回以下对象（JSON 字段名冻结）：

```json
{
  "asset_no": "2091071463",
  "code_type": "barcode",
  "confidence": "high",
  "asset_type": "采集卡",
  "asset_name": "圆刚 GC553-g2 采集卡",
  "brand": "圆刚",
  "sku": "GC553-g2",
  "ocr_raw_text": "AVerMedia 圆刚 GC553-g2 采集卡\n2091071463",
  "branch": "green",
  "suspect_positions": []
}
```

- 橙分支：`asset_no=""`、`code_type=null`、`confidence=null`、`branch="orange"`，其余字段能取到就带、取不到为空；
- 黄分支：`branch="yellow"`、`confidence="medium"`、`code_type="ocr"`，携带 `suspect_positions`；
- 该结构是引擎输出；**是否建记录、建什么状态由 `recognition_service` 决定**（见第 7 节生命周期）。

### 3.7 与 PRD 分支的对应

| PRD 分支 | 颜色 | 引擎输出 | 服务层动作 |
|---|---|---|---|
| ① 识别成功 | 绿 | branch=green | 查重后自动建记录（normal 或 duplicate_code），直接回显 |
| ② 低置信度 | 黄 | branch=yellow | 建 `status=uncertain` 草稿并返回 record_id；人工确认后改 manual 并重新查重 |
| ③ 完全未识别 | 橙 | branch=orange | **不建记录**，删临时文件；前端引导重拍，计数由前端维护 |
| ④ 无标签/残缺 | 灰 | 无识别调用（或识别为橙后用户主动转灰） | 由"无码登记"接口建 `status=no_code` 记录（设备照片 + 类型 + 名称必填） |

---

## 4. 应用启动与请求线程模型

### 4.1 lifespan 启动（模型预热必须在启动时完成）

`app/main.py` 使用 FastAPI lifespan：

1. 创建同步 engine 与连接池（`pool_size=10`、`max_overflow=10`，对 4–6 人足够）；
2. 实例化 `RecognitionEngine` 单例（进程内全局唯一）：
   - 构造 PaddleOCR 实例（`use_angle_cls=True, lang='ch'`，3.x 参数兼容见 14.2 第 13 条），模型目录取 `OCR_MODEL_DIR`，禁止运行时公网下载；
   - 构造 OpenCV `QRCodeDetector`；
   - **预热**：用内置一张 10x10 合成条码/文字测试图（或包内预置小图）完整跑一次"解码 + OCR"，触发模型加载与首次推理编译；
3. 预热完成前，`/api/v1/recognition/upload` 直接返回 `503 服务初始化中`（前端识别卡片可重试）；普通查询接口不受影响；
4. 关闭事件释放资源（无特殊句柄时可省略）。

### 4.2 同步端点 + 线程池

- 所有路由与 service 一律用同步 `def`（SQLAlchemy 同步 Session），FastAPI 自动把同步端点放入 anyio 线程池（默认 40 线程），**禁止 `async def` 里调用同步阻塞 IO**；
- 数据库操作为毫秒级，线程池容量对 4–6 人绰绰有余；
- OCR/解码为 CPU 原生计算，PaddlePaddle/OpenCV/Pillow 的 C++ 层在推理时释放 GIL，因此多线程可并行使用多核；
- 但 CPU 推理线程过多会互相抢核导致单次耗时劣化，`RecognitionEngine` 内设一把 `threading.BoundedSemaphore(OCR_CONCURRENCY)`，**OCR 阶段**（不含解码与落库）最多并发 N 个推理：
  - 初始 N=2（4–6 人、多数照片走解码即可命中，OCR 只占少数）；
  - 超出的请求在信号量处排队（队列即线程池工作线程，请求仍处于"识别中"，无需消息队列）；
  - N 必须经压测在部署机器上标定（见 4.5）。

### 4.3 单 worker 论证与 3 秒预算

**结论：单 uvicorn worker + 上述线程池即可，一期不按 CPU 数开多 worker。**

理由：

1. 识别引擎是重对象（模型常驻内存数百 MB），多 worker 会复制多份模型、争抢 CPU 且预热多次；
2. 同步端点线程池已能并发处理 4–6 人上传，瓶颈是 OCR 推理而不是事件循环；
3. 多 worker 还会让后台 token 内存方案失效（本方案改用 itsdangerous 无状态签名，见第 10 节，故即便将来扩容也不冲突）。

单张 3 秒预算（部署机 4C 级别、单张压缩后约 1~3MB）：

| 阶段 | 预算 | 说明 |
|---|---|---|
| 前端压缩 + 网络上传 | 0.5~1.2s | 局域网；compressorjs 压缩在手机本地完成 |
| 后端接收 + EXIF + 存临时文件 | ≤0.2s | Pillow 读图、落盘 |
| 条码/二维码 0/90 双向解码 | 0.1~0.3s | 多数清晰标签在此命中，**不再触发 OCR**；180/270 交 OCR 兜底 |
| PaddleOCR 推理（仅解码失败时） | 1.2~2.2s | CPU 单张；受信号量限流，排队时间另计 |
| 字段提取 + 查重 + 落库 + 移动文件 | ≤0.3s | 全部为索引查询/单行写入 |
| 合计（走 OCR 的最差路径） | ≤ ~3.0s | 走解码路径通常 < 1.5s |

若压测显示 OCR 排队导致 P95 超 3 秒，按优先级处理：① 在部署机上把 `OCR_CONCURRENCY` 调到 3 复测；② 缩小上传图尺寸/提高压缩率；③ 再考虑 2 个 worker（此时 token 已是无状态签名，无需改设计）。**禁止以引入队列/异步 ORM 的方式解决。**

### 4.4 超时与失败约定

- Nginx：`proxy_read_timeout 60s`（含 OCR 排队）；`client_max_body_size 12m`；
- 后端识别接口：整体处理上限 30s（含排队），超时返回 `504 / code=5040 识别超时，请重试`，**此时保证没有半截记录**（见 5.3）；
- 前端 axios 上传超时 35s；任何失败（网络/超时/5xx）照片停留在"失败"卡片并显示"重试"按钮，不自动补传（PRD Q-20）；
- 页面任何时刻必须有"识别中/上传中"状态，不允许白屏卡死（PRD 非功能 4）。

### 4.5 压测验证方法（上线前必做）

1. 用 30–50 张真实样本（见 `samples/README.md` 分类）；
2. 评测脚本先得出单机**单张**解码/OCR 耗时分布；
3. 用 Locust（或等价脚本）以 4、6、8 并发持续向 `/api/v1/recognition/upload` 推样本 5 分钟，记录上传→响应的 p50/p95/p99 与错误率；
4. 分别在 `OCR_CONCURRENCY=1/2/3` 下复测，选定 P95 ≤ 3s 且 CPU 不饱和的取值；
5. 同时验证 4–6 人混合操作（穿插查询、提交、发消息）下接口无相互阻塞。

---

## 5. 照片存储

### 5.1 路径与文件

- 正式路径（规则冻结）：

  ```
  uploads/{batch_date}/{room_id}/{record_id}_{uuid}.jpg
  ```

  - `batch_date` 取记录所属批次日期，格式 `YYYYMMDD`（如 `20261018`）；
  - `room_id` 为数字主键（如 `7208` 号房间的真实 room_id）；
  - `record_id` 为入库后主键；`uuid` 为 uuid4 十六进制，防同名与路径猜测；
- 缩略图与原图同目录，文件名加后缀：`{record_id}_{uuid}_thumb.jpg`；
- 损坏照片：`{record_id}_{uuid}_dmg{序号}.jpg`（原图）与 `_dmg{序号}_thumb.jpg`；
- 数据库只存相对路径（`tag_photo_path`、`damage_photo_paths`），对外 URL 由后端/前端拼 `/uploads/...` 前缀；Nginx 负责静态服务。

### 5.2 图像处理参数

- 前端 compressorjs：`quality≈0.8`、`maxWidth≈1600`、`mimeType='image/jpeg'`、`exif:false`（方向在压缩前由 compressor 按 EXIF 摆正；后端仍做一次 EXIF 校正兜底）；
- 后端 Pillow 归一化：统一转 RGB、`img.save(path, 'JPEG', quality=85, optimize=True)`；
- 缩略图：`ImageOps.contain(img, (320, 320))` 后 quality=80 保存，**H5 清单与 xlsx 内嵌共用同一缩略图**（PRD Q-18，损坏清单内嵌缩略图）；
- 前端压缩后上传的图即视为"原图"，后端不做放大、不做二次有损压缩以外的处理；**原图永久保留，一期不自动清理**（PRD Q-21，IT 手工维护）。

### 5.3 失败不留半截记录/半截文件

上传接口严格按以下顺序（核心事务边界）：

1. 接收字节流 → 写 `uploads/.tmp/{uuid}.jpg`（不建 DB 记录）；
2. 跑识别；
3. 绿分支：查重通过 → 同一 DB 事务内插入记录拿到 `record_id` → 事务提交后把临时文件 `os.replace` 到正式路径（同盘 rename，原子）；
4. 黄分支：插入 `uncertain` 草稿后移动文件（同 3）；
5. 橙分支：**不插记录**，删除临时文件；
6. 同房间硬拦截（409）：不插记录、删除临时文件（对方记录缩略图随 409 返回仅用于展示）；
7. 任何异常：删除临时文件、回滚事务、返回错误，确保"无记录无文件、有记录必有文件"。

### 5.4 批次地图存储（v0.3 新增，F-02，仅展示不解析）

- 路径（规则冻结）：`uploads/maps/{batch_id}/{map_id}.jpg`（`map_id` 为 32 位 uuid hex，扩展名按实际类型 jpg/png）；
- 复用 storage_service 的落盘与校验能力：同一套 12MB 大小限制、jpg/jpeg/png 类型校验（api-contract 1.5）；
- **地图与设备照片的差异**：
  - 不做缩略图（只做整图查看、多图切换、放大）；不跑任何识别引擎、不做颜色识别、不做房间自动对应（PRD 不做清单第 3 项）；
  - 元数据落 `stocktake.batch_maps` JSON（`{map_id, path, url, uploaded_at, uploaded_by}`，见 database.md 第 2 节），不建独立表；
  - 静态服务复用 `/uploads`（dev 后端 `app.mount('/uploads')`、生产 Nginx 只读卷），URL 形如 `/uploads/maps/12/xxx.jpg`；
- 生命周期：
  - 上传走 `.tmp` 临时文件 → JSON 写入成功后移动到 `maps/{batch_id}/`（与 5.3 同风格，失败清理）；
  - 逐张删除：删文件 + 从 JSON 移除元素（api-contract 4.9）；
  - **空批次物理删除**：`storage_service.delete_batch_maps(batch_id)` 一并删除整个 `maps/{batch_id}/` 目录；
  - **非空级联软删**：保留地图文件（数据可恢复，恢复由管理员直接操作库）；
- 地图属内部资料，不纳入 Git、禁止外传（PRD 非功能 7）；备份范围与设备照片相同（deployment.md 5.2）。

---

## 6. 编号规范化与去重

### 6.1 编号规范化

- 入库前统一：`asset_no = asset_no.strip().strip('\u3000').strip()`（半角与全角空格都去首尾）；
- **不转大小写**、不改前导零、不做任何字符替换（PRD Q-23）；
- 解码、OCR、手动输入、黄分支确认四条来源走同一规范化函数；
- 查重按规范化后的值；无码记录 `asset_no` 为空，不参与查重。

### 6.2 应用层判断顺序（每次"编号入账"都执行）

触发时机：绿分支自动入账前、黄分支人工确认后、橙分支手动输入提交后、编辑记录改编号后。

按顺序查：

1. **同批次 + 同房间 + 同编号 + 未删除记录存在** → **硬拦截**：
   - 不建/不改记录，返回 HTTP 409、`code=4090`；
   - 响应体必须带已拍记录：`record_id`、缩略图 URL（`thumb_url`）、拍照人 `photographer_name`、拍照时间 `shot_at`、状态；
2. **同批次 + 不同房间 + 同编号 + 未删除记录存在** → **保存为重复编码异常**：
   - 当前记录保存，`status=duplicate_code`，`duplicate_ref_room=先入账记录的房间名`、`duplicate_ref_record_id=先入账记录 record_id`（指向最早一条）；
   - 返回 200，数据带 `duplicate_code=true` 与对方房间/记录信息，前端弹"知道了，记为异常"；
   - 第三个房间再拍到同编号时，同样 `duplicate_code` 并指向最早一条；
   - **重复编码清单如何包含双方**：导出/看板以 `(batch_id, asset_no)` 分组、筛"涉及 ≥2 个不同 room_id"的组，组内全部记录都进清单（最早那条 status 可以仍是 normal，靠分组查询保证双方都在清单内，避免回写历史记录状态）；
3. **跨批次（不同 batch_id，含 daily 与 full_zone 之间、不同日期之间）同编号** → **正常保存**：
   - 不拦截、不写 `duplicate_code`、不写 duplicate_ref；
   - 返回 200，数据带 `cross_batch_warning=true` 及先出现批次的简要信息（批次日期、房间名），前端弱提示；
4. 都不命中 → 正常保存 `status=normal`。

### 6.3 与数据库约束的配合

- 唯一索引 `uk_record_dedup (batch_id, room_id, asset_no, deleted_at)` 作为最后防线（设计见 `database.md`）：
  - `deleted_at` 参与索引，未删除为 NULL，MySQL 唯一索引允许多个 NULL，因此软删除后同编号可再次入账，且不会与历史软删除记录冲突；
  - 无码记录 `asset_no` 为 NULL，MySQL 唯一索引中多个 NULL 互不冲突，无码记录不会被误拦；
- 应用层先查给出友好 409（含缩略图等数据）；并发下若应用层漏判，INSERT 触发唯一索引冲突，repository 层把 `IntegrityError` 转成同一个 `4090` 错误，保证绝不产生重复记录；
- 跨房间/跨批次查询走 `(batch_id, asset_no)` 与 `(asset_no)` 索引。

---

## 7. 记录生命周期

### 7.1 各时刻字段取值表（冻结，测试据此用例）

| 时刻 | status | is_damaged | need_recheck | is_deleted | submitted_at | room_name_snapshot | code_type/confidence |
|---|---|---|---|---|---|---|---|
| 绿分支自动入账 | normal（跨房间重复时 duplicate_code） | 0 | 0 | 0 | NULL | NULL（页面实时显示当前名） | barcode/qrcode/ocr + high |
| 黄分支识别后草稿 | uncertain | 0 | 0 | 0 | NULL | NULL | ocr + medium |
| 黄分支人工确认/修改后 | normal（跨房间重复时 duplicate_code） | 0 | 0 | 0 | NULL | NULL | **manual / manual** |
| 橙分支（识别失败） | **不建记录** | — | — | — | — | — | — |
| 橙分支手动编号提交后 | normal（再按查重三态修正） | 0 | 0 | 0 | NULL | NULL | **manual / manual** |
| 灰分支无码登记 | no_code | 0 或 1 | 0 | 0 | NULL | NULL | none / manual |
| 任意记录标记损坏 | 状态不变 | **1** | 0 | 0 | NULL | 同前 | 不变 |
| 取消损坏 | 状态不变 | 0（清空损坏照片/描述） | 0 | 0 | NULL | 同前 | 不变 |
| 提交前本人软删除 | 保留原值 | 保留 | 保留 | **1** | NULL | — | 保留 |
| 房间提交（无未处理项） | 维持 normal/no_code/duplicate_code | 不变 | 0 | 0 | **回写提交时间** | **写入当前 room_name** | 不变 |
| 房间提交（选"仍要提交"） | 未确认黄草稿保持 uncertain | 不变 | 相关记录 **1** | 0 | 回写提交时间 | 写入 | 不变 |
| 提交后当天本人修改/再提交 | 按修改结果 | 可改 | 补录完成可改回 0 | 0 | 再提交时刷新 | 再提交时刷新 | 改编号则 manual/manual |
| 隔天队长 PC 补录 | 同上（走后台接口） | 可改 | 可清零 | 0 | 已提交则保留原值 | 已提交保留原快照 | 同上 |
| 队长 PC 删除已提交记录 | 保留 | 保留 | 保留 | **1** | 保留（留痕） | 保留 | 保留 |
| 批次结束（closed） | 全部只读（H5 与 18.1/18.2 写操作 4230；dup-handle 与地图管理除外） | — | — | — | — | — | — |
| **v0.3 后台手动新增（F-19）** | normal / duplicate_code / no_code（无编号） | 0 或 1 | 0 | 0 | **NULL（不写提交时间）** | NULL（提交时写） | **manual / manual**（不走 OCR） |
| **v0.3 dup-handle 处理（F-23）** | 不变（duplicate_code） | 不变 | 不变 | 0 | 不变 | 不变 | 不变；写 dup_handle_status/remark/by/at |
| **v0.3 批次级联软删（F-02）** | 保留 | 保留 | 保留 | **1（整批）** | 保留 | 保留 | 保留 |
| **v0.3 批次重开（F-02）** | 全部恢复可写（H5 认领/上传/编辑/提交解锁） | — | — | — | — | — | — |

补充口径：

- 损坏与状态正交：有码损坏 `normal + is_damaged=1`；无码损坏 `no_code + is_damaged=1`；重复码损坏 `duplicate_code + is_damaged=1`（PRD 9.3）；
- 服务端可识别的"未处理项"= 本房间本批次未删除记录中 `status=uncertain` 的记录；橙分支失败片在前端本地，不产生记录；无码记录因三必填（设备照片/类型/名称）在保存时已完整，不存在"半条无码记录"；
- 提交权限：技术人员只能提交**本人有效认领**（active claim 的 claimer_name 与提交人一致）的房间；店长只能提交其 `owner_store_manager` 命中本人姓名的房间；
- 房间提交状态由记录推导（不另建第六张表）：有效记录中 `submitted_at` 全部非空 → 已提交；其中任一 `need_recheck=1` → 已提交（含待补录）；有 active 认领但未全部提交 → 清点中；无 active 认领 → 未认领（daily 批次无认领概念，看板按记录与拍照人聚合）。
- **空房间口径（业务已确认 2026-10-18：空房间不用清点）**：提交要求房间至少有 1 条有效记录（N≥1 才生成得了文案与"已提交"状态）；空房间不提交、不建房间提交表，由队长在看板"未提交房间"名单线下核对。

### 7.2 编辑权限与时间

- 提交前、提交后当天：本人（H5，拍照人姓名一致）可编辑本房间记录、点改编号、标记/取消损坏、软删除未提交记录；
- 隔天：H5 只读，补录与删除已提交记录走 PC 后台（队长/管理员）；
- 编辑改编号后必须重新执行 6.2 完整查重，可能返回 409；
- 后台删除同样是软删除（`is_deleted=1, deleted_by_name, deleted_at`），物理删除不提供给设备记录。

---

## 8. 群消息生成（纯函数）

### 8.1 五种模板（room_type × 身份，共 5 种）

`message_service.build_messages(records, room, role)` 为**纯函数**，输入本房间有效记录（未软删除）与房间信息，输出文本；不含网络、不读请求对象。

| # | 身份 | room_type | 模板 |
|---|---|---|---|
| 1 | 技术 tech | live_room | `{room_name} 直播间设备 / {异常明细}` |
| 2 | 技术 tech | storage | `{room_name} 设备 / {异常明细}` |
| 3 | 技术 tech | other | `{room_name} 设备 / {异常明细}` |
| 4 | 店长 store_manager | live_room | `{room_name} 直播间设备自查：共 N 台 / 损坏 X / 无码 X` |
| 5 | 店长 store_manager | storage / other | `{room_name} 设备自查：共 N 台 / 损坏 X / 无码 X` |

- 库房 storage 与其他 other 共用"设备"文案（不含"直播间"三字），共 5 种而非 6 种（PRD F-10）；
- 技术人员异常明细按记录拼接、多条以 ` / ` 连接，顺序：无码 → 损坏 → 重复编码：
  - 无码：`{名称}无码`，名称取 `asset_name`，为空时取 `asset_type`（如 `散热器无码`、`铁三角麦克风无码`）；
  - 损坏：同类型聚合，数量 1 → `一损坏{类型}`；数量 ≥2 → `{中文数量}个{类型}损坏`（如 `两个灯罩损坏`）；数量由系统统计，预览允许人工微调（PRD Q-08）；
  - 重复编码：`编号{asset_no}与{duplicate_ref_room}重复`；
  - 无异常：明细固定为 `无异常`（如 `7208 直播间设备 / 无异常`，PRD Q-07）。
- 店长文案统计口径（PRD Q-30，与清单顶部统计一致）：
  - N = 本房间本批次有效记录条数（`is_deleted=0`，**含无码、损坏、重复码、待补录**）；
  - 损坏 X = `is_damaged=1` 计数；无码 X = `status=no_code` 计数。

### 8.2 预览与发送分离

- **提交接口不自动发群**：提交成功后返回由纯函数生成的预览文本（可一次传多个 room_id 批量生成）；
- 前端把文本放进可编辑文本框，用户可改写、可删除某条（PRD Q-07/Q-08）；
- 发送接口接收**用户确认后的最终文本**，后端不再重新生成、不覆盖用户修改；
- 支持逐条发送与"全部发送"；复制按钮走剪贴板，不依赖 Webhook；
- 未配置对应群的 Webhook 时，前端不显示发送按钮，只保留复制（PRD 场景 23）。

### 8.3 飞书发送与两种安全设置

- 路由：`photographer_role=tech` → `FEISHU_WEBHOOK_TECH_URL`；`store_manager` → `FEISHU_WEBHOOK_STORE_URL`；默认不 @ 任何人（PRD Q-16）；
- 消息体（自定义机器人 v2 纯文本）：`{"msg_type":"text","content":{"text":"<最终文本>"}}`；
- **加签模式**（`FEISHU_WEBHOOK_SECRET` 非空）：
  - `timestamp = 当前秒级时间戳`；
  - `string_to_sign = f"{timestamp}\n{secret}"` 作为 HMAC key；
  - `sign = base64(hmac_sha256(key=string_to_sign, msg=""))`；
  - 顶层附带 `"timestamp": timestamp, "sign": sign`；
- **关键词模式**（secret 为空）：不加签；要求机器人安全设置里配置的关键词必须出现在消息中——五条模板均含"设备"二字，部署时将关键词设为"设备"即可（部署文档写明，若业务改关键词需保证模板含该词）；
- 用 httpx 同步 POST，超时 10s；飞书返回 `StatusCode!=0` 或网络异常时，接口返回 200 但 `success=false` + 飞书原始错误码，前端提示可重试，**不影响提交与复制**；
- 发送不做服务端去重（用户可能多房间连发）；重试由用户在前端点击触发。

---

## 9. 批次与日界线（补充）

- `full_zone`：一天一个，`(batch_date, batch_type)` 唯一约束保证；H5/PC 一键创建接口幂等（并发下靠唯一约束，后到者返回已存在批次）；
- `daily`：每天一个全局批次，店长无感；当天**第一条店长记录**写入时由 service 懒创建（同样受唯一约束保护，并发创建只成功一条）；
- 批次只由队长手动结束（`status=closed`、写 `closed_by_name/closed_at`）；结束后认领、上传、编辑、提交一律返回 `423/code=4230 批次已结束`；历史批次查询与导出不受影响；
- 不跨天：创建接口一律使用服务器当天日期（Asia/Shanghai）；技术人员在 00:00 后继续操作自然落到新批次；
- **v0.3 修订**：
  - 唯一约束改为 `(batch_date, batch_type, active_key)`，其中 active_key 是 STORED 生成列（`is_deleted=0 → 1；否则 NULL`），保证"有效批次同日同类型唯一、软删批次不占位、删除后可重建"（AT-89，DDL 与 downgrade 见 database.md 9.3）；
  - PC 可自主创建任意日期批次（4.5），与一键创建/daily 懒创建共用 `batch_repo.get_active_by_date_type` 与同一套 4096 返回，三处入口不得各写一套查重；
  - closed 可重新打开（4.6，清空结束人/时间、幂等、不留痕）；
  - 批次删除分空硬删/非空级联软删（4.7，事务设计见 13.3）；
  - 所有批次查询在 repository 层收口 `is_deleted=0`，看板/H5/待办/台账/导出不再出现软删批次。

---

## 10. PC 后台口令与鉴权边界

- H5 全程**无鉴权**：身份与姓名仅作为业务字段（`photographer_role/photographer_name`、`claimer_name`），不发 token；
- PC 后台固定口令存 `ADMIN_PASSWORD`：
  - `POST /api/v1/admin/auth/login` 校验口令（用 `hmac.compare_digest` 常量时间比较）；
  - 成功后用 **itsdangerous** `URLSafeTimedSerializer`（密钥取口令的加盐派生或独立环境值，一期用 `ADMIN_PASSWORD + 固定盐` 派生即可）签发无状态 token，载荷 `{"role":"admin"}`，有效期 `ADMIN_TOKEN_TTL_HOURS`（默认 12h）；
  - 通过 `Set-Cookie: admin_token=...; HttpOnly; Path=/api; SameSite=Lax; Max-Age=...` 下发（内网 HTTP 不强制 Secure）；axios 默认带 cookie；
  - 所有 `/api/v1/admin/**` 路由（除 login）依赖 `require_admin` 校验签名与有效期，失败返回 `401/code=4010`；
  - `POST /api/v1/admin/auth/logout` 清除 cookie（无状态 token 自然过期，不做服务端黑名单）；
- 选无状态签名而不是"随机 token 存内存"的原因：单 worker 下两者都行，但签名 token 不占内存、重启不丢登录、将来扩多 worker 也兼容；
- 导出接口与看板、房间管理、字典合并/停用、改派、批次结束、PC 补录/删除均在 `/admin/**` 下。

---

## 11. 识别评测脚本 `backend/scripts/eval_recognition.py`

职责（**代码由后端工程师实现**，文件内已写入同样的职责说明）：

1. **离线独立运行**：不启动 FastAPI、不连 MySQL、不发网络请求；直接 import `app.recognition` 的纯识别模块；
2. 遍历项目根 `samples/` 真实照片（递归，jpg/jpeg/png），完整执行与线上同一条流水线（EXIF → 0/90 双向解码 → PaddleOCR 方向对+裁剪复核 → 正则/置信度/字段提取）；
3. 逐张输出：文件名、解码码类型、识别编号、置信度、分支（green/yellow/orange）、分阶段耗时（解码/OCR/总耗时，毫秒）、是否成功、`ocr_raw_text`；同时输出到控制台表格与 `--out eval.csv`；
4. 汇总：总数、绿/黄/橙数量、成功率、平均耗时、P95 耗时、黄/橙文件清单；支持 `--filter` 按文件名分类过滤（倒置/磨损/反光/仅条码/仅文字/A型/B型等）；
5. 用途：对 30–50 张样本集（清晰/模糊/倒置/反光/磨损/仅条码/仅文字/二维码/A型/B型）反复调参（置信度阈值、方向数、邻近匹配、压缩尺寸），参数定稿后回填本文 3.4 节与配置；
6. 纪律：不允许在脚本里另写一套识别逻辑；输出含资产编号，禁止提交 Git、禁止外传（samples 已被 gitignore）。

建议通过标准：清晰样本绿 ≥95%；倒置/侧躺绿+黄 ≥90%；端到端 P95 满足 3 秒预算；不达标进风险清单，不带病上线。

---

## 12. 安全与数据边界

- 全系统内网运行，无公网依赖；Nginx 是唯一入站点，MySQL 端口不发布宿主机；
- 飞书 Webhook 地址、加签密钥、MySQL 口令、后台口令只存在于 `.env`，`.env` 不入库；
- 照片与导出 xlsx 含资产信息，按内部资料管理；`/uploads/` 不开放目录列举、无鉴权但仅内网可达（二期可加签名 URL，本期不做）；
- **v0.3 批次地图同属内部资料**：`/uploads/maps/` 与照片同口径（不鉴权、仅内网、关闭目录列举）；文件名服务端 uuid 生成，map_id 不可由用户指定路径；批次地图 URL 随 H5 批次详情返回，软删批次的地图 URL 不通过任何接口列出（文件仍在磁盘，恢复由管理员操作）；
- 文件名全部使用服务端生成的 uuid，不接受用户传入文件名/路径，杜绝路径穿越；
- 不做账号体系、不做操作审计表（PRD Q-32 默认口径）；软删除记录保留删除人姓名与时间；
- **v0.3 批次重开不记日志、批次删除只记 deleted_at 不记删除人（PRD 字段字典明确）**；级联软删的记录沿用 deleted_by_name 记操作者（既有字段，不新增）。

---

## 13. v0.3 PC 后台增强设计（F-02 增量 / F-18~F-24）

> 本章为 v0.3 增量。硬约束不变：Python 3.13 + FastAPI + 同步 SQLAlchemy 2.0 + MySQL 8 + Alembic + Pydantic v2；**不引入 Redis/MQ/MinIO/微服务/异步 ORM/账号 RBAC**；**仍为 5 张表**（地图存 stocktake.batch_maps、重复处理存 device_record.dup_handle_*）；照片与地图存本地磁盘走 `/uploads`；PC 仅固定口令。字段与错误码逐条对齐 `api-contract.md` 第 4 章 4.5~4.11、第 17~22 章与 `database.md` 9.3。

### 13.1 模块职责总览

| 模块 | 职责 | 复用/新增 |
|---|---|---|
| api/v1/admin_batches.py | 自主创建、重开、删除、地图增删（均 require_admin）；H5 只读详情/地图挂在 batches.py | 新增路由 |
| api/v1/admin_rooms.py | 房间详情 GET（F-18）、手动新增 POST（F-19） | 新增路由（原 5.2~5.7 房间主数据管理保持不动） |
| api/v1/admin_records.py | 编辑补全 PUT（F-20，8.6 超集）、dup-handle PUT（F-23） | 新增路由；H5 继续走 records.py 的 8.6/8.7/8.8 |
| api/v1/admin_todos.py | 待办 6 类计数+分页（F-21） | 新增路由 |
| api/v1/admin_ledger.py | 台账搜索、历史轨迹（F-22） | 新增路由 |
| api/v1/admin_reminders.py | 催办文案（F-24，只返回文本） | 新增路由 |
| batch_service | 自主创建/重开/删除/地图/详情；删除事务编排 | 扩展 |
| room_detail_service | 房间详情聚合（房间+认领+状态+异常汇总+明细分页） | 新增 |
| record_service | 手动新增（无识别）、编辑补全（损坏+照片）、dup-handle | 扩展 |
| todo_service | 6 类待办计数与明细 | 新增 |
| ledger_service | 跨批次搜索、按编号历史 | 新增 |
| message_service | build_reminder 催办纯函数 | 扩展（无网络） |
| storage_service | save_map / delete_map / delete_batch_maps | 扩展 |
| dashboard_service | 房间状态与异常计数函数下沉为共享查询 | 重构（不改返回口径） |
| batch_repo / record_repo / claim_repo | 见 13.3~13.8 | 扩展 |

> 纪律：**不新写第二套查重/计数/状态推导**。手动新增/编辑必须复用 dedup_service；房间详情、看板、待办、8.5 列表的异常计数必须复用同一组 repository 聚合函数（dashboard_service 下沉，各方调用）。

### 13.2 批次自主创建（F-02 / 4.5）

```
POST /admin/batches（batch_type, batch_date, batch_name?）
  → batch_service.create_batch_manual
      1. 校验 batch_type ∈ {full_zone, daily}、batch_date 合法（4000）
      2. name 缺省：full_zone「YYYY-MM-DD 集中盘点」/ daily「YYYY-MM-DD 店长自查」
      3. batch_repo.get_active_by_date_type(date, type)
           └─ WHERE batch_date=? AND batch_type=? AND is_deleted=0
           命中 → 4096，data=已存在 Batch DTO
      4. 未命中 → INSERT stocktake（status=open）
           └─ 并发兜底：IntegrityError 命中 uk_stocktake_date_type → 同样回 4096
      5. 返回 Batch DTO（map_images=[]，is_deleted=0）
```

- 4.2 一键创建、daily 懒创建改为同样调用"先查 active 再插、冲突转 4096/返回已存在"的内部函数（一键/懒创建对外语义保持 200 返回已有批次，不把 4096 抛给 H5 用户；只有 PC 自主创建显式返回 4096）。

### 13.3 批次删除（F-02 / 4.7）——关键事务

**空批次判定（batch_repo.count_effective）**：

- `device_count` = 该批次 `device_record.is_deleted=0` 计数；
- `claim_count` = 该批次 `room_claim.status='active'` 计数。

**分支一：空批次（device_count=0 且 claim_count=0）物理删除**：

```
batch_service.delete_batch(batch_id, force, operator)
  1. 加锁读取批次（FOR UPDATE，避免并发）；不存在/已软删 → 4040
  2. 统计 device_count / claim_count
  3. 非空且 force≠1 → 4095（data 含两个计数）
  4. 空批次：
     a. storage_service.delete_batch_maps(batch_id)（删目录，文件删除失败不阻断 DB 删除，记录 warning）
     b. DELETE FROM stocktake（物理行）
     注：无有效记录/认领时 FK RESTRICT 不触发；若存在历史软删记录（is_deleted=1），
         按业务定义它们不属"有效"，但物理上仍 FK 指向批次——
         此时空批次不成立（存在历史记录），走 4095/级联软删分支；见 14.1 待确认项。
```

**分支二：非空且 force=1 —— 级联软删（单事务，失败整体回滚）**：

```
with db.begin():  # 同一事务
  1. UPDATE stocktake SET is_deleted=1, deleted_at=now
     WHERE batch_id=? AND is_deleted=0
  2. UPDATE device_record SET is_deleted=1, deleted_at=now(6),
       deleted_by_name=:operator
     WHERE batch_id=? AND is_deleted=0
     └─ dedup_key 生成列随 deleted_at 自动变化，同房同编号唯一约束自动释放
  3. UPDATE room_claim SET status='released'
     WHERE batch_id=? AND status='active'
     └─ active_key 生成列随 status 自动变 NULL，房间认领占用自动释放
  4. commit；地图文件保留（可恢复）
```

- 删除后"各处默认不显示"由三处过滤共同保证（repository 收口）：
  - 批次：`stocktake.is_deleted=0`；
  - 记录：`device_record.is_deleted=0`（一期已收口）；
  - 认领：`room_claim.status='active'`（一期已收口）；
- 恢复：一期不做 UI，管理员直接 SQL 反向置回（`is_deleted=0`、active_key 自动恢复为 1；`status='active'`、active_key 自动恢复）——**前提是恢复后同日同类型不存在另一个有效批次**，否则唯一约束冲突，需业务先处理新建批次；
- **active_key 如何保证 AT-89（删除后可重建）**：软删批次行的键为 `(batch_date, batch_type, NULL)`，MySQL 唯一索引中 NULL 不参与唯一性，因此① 多条软删批次互不冲突；② 新建同日期同类型批次键为 `(batch_date, batch_type, 1)` 可直接插入成功。该模式与 room_claim.active_key 完全同构（见 database.md 第 2、4 节）。

### 13.4 批次地图（F-02 / 4.8、4.9、4.10、4.11）

- **写（PC）**：`batch_service.add_maps`：校验批次存在且未软删（4040）→ 校验张数上限（BATCH_MAPS_MAX=20）→ 逐张走 `.tmp` 保存（复用大小/类型校验）→ 组装 `{map_id, path, url, uploaded_at, uploaded_by}` 追加 batch_maps JSON（读改写一次 UPDATE，单 worker 无并发问题）→ 移动文件到 `maps/{batch_id}/`；任一步失败，本次落盘文件全部清理；
- **删（PC）**：`delete_map`：定位 map_id → 删文件（幂等）→ 从 JSON 移除 → UPDATE；
- **读（H5 只读）**：`GET /batches/{id}` 与 `GET /batches/{id}/maps` 不挂 require_admin；软删/不存在批次 → 4040；
- 地图不做缩略图、不做 OCR；PC 在 open/closed 批次均可管理（地图是批次资料，非盘点写操作）。

### 13.5 房间详情（F-18 / 17.1）

`room_detail_service.get_detail(room_id, batch_id, page, page_size)`：

1. 取 room（停用房间也可查，支持历史 drill-down；4040）；
2. batch_id 缺省 → 当天 full_zone；当天无则 `batch_id=null`、`batch=null`，房间字段照返、claim=null、summary 全 0、items 空；
3. 取 active claim（claim_repo 现有查询）；
4. 状态与计数：**调用 dashboard_service 下沉的共享函数**（复用看板房间状态推导与 5 类异常计数；recheck 口径与看板一致）；
5. 明细分页：record_repo 现有房间列表查询（is_deleted=0、异常置顶排序）；
6. 返回结构对齐 api-contract 17.1。daily 批次 claim=null、state 由记录推导。

### 13.6 后台手动新增（F-19 / 18.1）——不走识别引擎

```
POST /admin/rooms/{room_id}/records（JSON 或 multipart）
  → record_service.admin_create_manual
      1. 批次校验（batch_repo）：
         - 系统无任何批次且未传 batch_id → 4000「先创建批次」（AT-106）
         - batch_id 不存在/软删 → 4040；status=closed → 4230（AT-102）
      2. 校验 asset_type、asset_name 必填（4000）；损坏条件同 8.3（desc+照片≥1）
      3. 快照：room 主数据（room_type/room_no/floor）；
         有 active 颜色认领 → claim_type=zone + zone_color；否则 claim_type=self、zone_color=null
      4. 构造 DeviceRecord（code_type=manual, confidence=manual, ocr_raw_text=null,
         retry_count=0, photographer_role=tech, photographer_name=操作者,
         shot_at=now, submitted_at=null, dup_handle_status=pending）
      5. 分支：
         - asset_no 非空（trim 后）→ dedup_service 三级查重（复用，不另写）：
             same_room 4090；cross_room 落 duplicate_code + ref；cross_batch 正常 + warning
         - asset_no 空 → 无码：status=no_code、code_type=none；类型/名称必填；
             照片可选（F-19 放宽），未传时 tag_photo_path=''、tag_photo_url=null，后续 18.2 补传
      6. 新类型走 dict_service 沉淀（同 8.3）
      7. multipart 照片走 storage_service（复用正式路径 uploads/{batch_date}/{room_id}/）
      8. INSERT 返回 DeviceRecord DTO + duplicate + cross_batch_warning
```

要点：

- **严禁调用 recognition_service / OCR 引擎**（不排队、不占用 OCR 并发信号量、不产生 ocr_raw_text）；
- JSON 模式不能传照片；`is_damaged=1` 用 JSON 提交时 4000 提示改 multipart；
- 不写 submitted_at：后台新增不改变房间提交状态；已提交房间后续由"提交"动作/服务端派生逻辑统一回写（沿用现有提交补录机制）。

### 13.7 编辑补全（F-20 / 18.2）与重复处理（F-23 / 18.3）

**18.2 编辑补全（PUT /admin/records/{id}，8.6 超集）**：

- 文本：operator_name、asset_no、asset_type、asset_name、brand、sku、is_damaged、damage_desc（非 None 更新，与 8.6 一致）；
- 改编号 → trim 后重新三级查重（复用 dedup_service，可能 4090/duplicate_code/warning，落 manual/manual）；
- 损坏照片（multipart）：最终集合 = `keep_damage_urls` 保留集 + 新传 damage_files；不在保留集的旧文件从磁盘删除（复用 storage_service 删除）；缺省字段=全部保留；
- 取消损坏（is_damaged=0）：清空 damage_desc/damage_photo_paths/damage_thumb_paths 并删磁盘文件（与 8.7 cancel 同函数）；
- 标记损坏最终必须有 ≥1 张损坏照片 + 描述，否则 4000；
- 标签/设备照片：`tag_file` 单张，为空则补传、已有则更换（旧原图+缩略图删磁盘）；不提供删除标签照片操作，保存后至少 1 张（F-20 规则）；
- 权限：admin（4010）；closed 批次 → 4230；记录软删/不存在 → 4040；
- 保存后计数/看板/异常清单**实时派生、无需同步接口**（无冗余计数表）。

**18.3 重复处理（PUT /admin/records/{id}/dup-handle）**：

- 仅 `status=duplicate_code` 可处理，否则 4094；
- 写 dup_handle_status/remark/by_name/at；pending 回置时清空 by/at；
- 不改 status、不合并编号、不建工单；closed 批次允许（管理闭环动作）；
- 待办侧 `duplicate_code + pending` 自动消失（19.1 过滤）。

### 13.8 待办工作台（F-21 / 19.1）

`todo_service.list_todos(batch_id, type, page, page_size)`：

- **计数**：一次聚合返回 6 类计数，全部基于有效记录（`is_deleted=0`）与看板同口径函数：

| type | 条件 |
|---|---|
| uncertain | status=uncertain |
| duplicate_code | status=duplicate_code AND dup_handle_status='pending' |
| no_code | status=no_code |
| damaged | is_damaged=1 |
| recheck | need_recheck=1 OR status=uncertain（沿用 10.2） |
| unsubmitted | full_zone：启用房间（含已产生数据的停用房间）中 room_state ∈ unclaimed/claimed；daily：有有效记录但未全部提交的房间 |

- 分类允许重叠，计数各自独立；
- type 不传只返 counts；传 type 返明细分页（记录类复用 DeviceRecord DTO 映射 + jump 定位；unsubmitted 房间类条目见 api-contract 19.1）；
- 处理动作**不新建写接口**：uncertain→8.4/18.2；no_code/damaged/recheck→18.2；duplicate_code→18.3；unsubmitted→线下提交或 21.1 催办；前端处理后重查；
- **Recheck 并入**：10.2 待补录接口保留（看板复用），前端删除独立 Recheck 路由/导航/菜单项。

### 13.9 全局台账（F-22 / 20.1、20.2）

- 搜索（ledger_service.search）：
  - 有码：`asset_no` 相等/包含或 `asset_name` 包含，跨全部有效批次（stocktake.is_deleted=0）；按 asset_no 分组，每组取最新一条（shot_at/批次时间倒序）作为"当前设备"行；
  - 无码：asset_type/asset_name 命中，仅在 batch_id 范围（缺省当天 full_zone）内按记录返回，`trackable=false`；
  - 房间名：优先 room_name_snapshot，未提交实时 join room；
  - 软删记录、软删批次排除；命中 idx_record_asset / idx_record_batch_asset（见 database.md 第 10 节）；
- 历史轨迹（ledger_service.history）：asset_no 必填（空/无码 4000）；join stocktake 取批次名/日期，按 shot_at、batch_date 倒序；
- 不做跨批次差异比对（二期不做项）。

### 13.10 催办文案（F-24 / 21.1）

- `message_service.build_reminder(batch_id, room_ids, claimer_names)` **纯函数**：
  - 展开：room_ids ∪ claimer_names 名下 active 认领房间，去重；
  - 仅保留 room_state ∈ unclaimed/claimed；已提交进 skipped_rooms；
  - 已认领：`{claimer}，你好，请尽快完成 {room} 房间的设备清点并提交。`；未认领：`{room} 房间尚未认领，请尽快安排认领并完成设备清点与提交。`；
  - merged_text 汇总一条；
- 路由层不做任何飞书调用、不发网络；前端复制/自行发送（PRD F-24）。

### 13.11 前端页面/路由/API 模块规划（交付前端对齐）

| 页面 | 调整 | 主要接口 |
|---|---|---|
| Batches 批次管理 | 新建批次弹窗（类型/日期/名称联动，4096 提示并跳转）、重开二次确认、删除（4095 弹级联确认 → force=1）、地图多图上传/预览/逐张删除 | 4.5~4.9 |
| Dashboard 看板 | 房间名/详情可点 → RoomDetail；行选择"生成催办"入口；房间集合/计数口径不变 | 17.1、21.1、4.6/4.7 |
| RoomDetail（新增） | 信息卡（房间/认领/提交）、异常汇总、设备明细分页、批次切换；新增设备弹窗（18.1）、编辑补全（18.2，含损坏与照片管理）、删除（沿用 8.8 admin）、重复处理（18.3） | 17.1、18.1、18.2、18.3、8.8 |
| Todos（新增） | 6 类 tab + 角标计数；记录类点击跳 RoomDetail 定位记录；未提交类跳看板/催办；**Recheck 页与其导航/路由删除** | 19.1、21.1 |
| Records 记录总览 | 重新定位为跨房间/全局查询；**台账搜索并入此页（单一搜索框，禁止顶部+页内两个入口）**；结果点编号弹历史轨迹 | 10.3（保留）、20.1、20.2 |
| H5 颜色认领 | 顶部"查看本批次地图"：多图切换、放大；无图置灰 | 4.10/4.11 |
| Rooms/Dict/导出 | 沿用 | 5.x、11.x、12.x |

新增/改动 `src/api` 模块与 DTO：

- 新增：adminBatches.ts、batchMaps.ts、roomDetail.ts、adminRecords.ts、todos.ts、ledger.ts、reminders.ts；
- types.ts 增：BatchMapImage（map_id/url/uploaded_at/uploaded_by）、Batch 增 map_images/is_deleted、DeviceRecord 增 dup_handle_status/dup_handle_remark/dup_handle_by_name/dup_handle_at、RoomDetail、TodoItem、TodoCounts、LedgerRow、LedgerHistory、ReminderResult；
- http.ts 错误码：4095 → 级联确认弹窗（回传 force=1）；4096 → toast"已存在"并提供跳转；
- 路由：admin 路由树新增 `/admin/batches`（沿用页增强）、`/admin/rooms/:id`（RoomDetail）、`/admin/todos`；删除 `/admin/recheck`（组件可保留代码但不入导航与路由，或直接并入 Todos 目录）；Records 增台账 tab；
- 导航：待办工作台为 Todos 唯一入口；看板不再放 Recheck 链接。

### 13.12 路由与权限总览（v0.3）

| 方法 | 路径 | 鉴权 | 批次 closed |
|---|---|---|---|
| POST | /api/v1/admin/batches | require_admin | — |
| POST | /api/v1/admin/batches/{id}/reopen | require_admin | — |
| DELETE | /api/v1/admin/batches/{id}?force= | require_admin | open/closed 均可 |
| POST | /api/v1/admin/batches/{id}/maps | require_admin | open/closed 均可 |
| DELETE | /api/v1/admin/batches/{id}/maps/{map_id} | require_admin | open/closed 均可 |
| GET | /api/v1/batches/{id}、/maps | **无**（H5 只读） | 均可 |
| GET | /api/v1/admin/rooms/{id}/detail | require_admin | 均可 |
| POST | /api/v1/admin/rooms/{id}/records | require_admin | **4230** |
| PUT | /api/v1/admin/records/{id} | require_admin | **4230** |
| PUT | /api/v1/admin/records/{id}/dup-handle | require_admin | 均可（管理闭环） |
| GET | /api/v1/admin/todos | require_admin | 均可 |
| GET | /api/v1/admin/ledger/search、/history | require_admin | 均可 |
| POST | /api/v1/admin/reminders | require_admin | 均可 |

### 13.13 兼容性（一期 91 测试不被破坏）

- 0003 全部新列有默认值、旧唯一约束对未删除数据等价；一期接口路径、字段、状态流转不变；
- 批次软删过滤是 v0.3 行为：一期测试无软删批次，断言不受影响；
- 8.6/8.7/8.8 继续保留，H5 流程不改；18.2 为新增 admin 超集，不改 8.6 响应；
- 新增能力通过追加测试覆盖：4095/4096、空硬删/非空级联/删除后重建、地图增删、详情聚合、手动新增（含无码/4090/closed/无批次）、编辑补全（损坏+照片）、dup-handle、6 类待办口径、台账搜索/历史、催办纯函数。

### 13.14 v0.3.1 增量（房间强制级联软删 / 契约订正 / 手动输入门槛 1 次）

> 来源：项目负责人现场反馈并拍板（2026-10-24），包含①房间管理"有记录房间也能删"、②橙分支"肉眼能读但 OCR 认不出"的门槛过高，以及走查发现的 3 处后端契约偏差。属对已冻结 PRD 的补充决议（不改 PRD 正文，差异在此登记）。迁移 **0004**（仅改 room 表），不新增表、不引入新依赖。

#### 13.14.1 房间强制级联软删（F-17 增补 / 5.7，迁移 0004）

**现状问题**：一期 5.7 对"有任何记录（含软删）或认领"的房间一律 4093 硬拦截，建错房间/错误测试数据无法清理；管理员只能停用。

**新行为（删除范围由操作者在二次确认时自行选择）**：

1. 空房间（无任何记录/认领行，含历史）→ 物理删除（mode=hard），逻辑同旧 5.7。
2. 非空房间、未带 force → 4093，data 携带 `record_count`/`claim_count`/`batch_count`/`current_batch`（字段见 api-contract 5.7），前端弹范围对话框。
3. force=1 同事务级联：
   - `scope=current_batch`（需 batch_id）：仅软删该房间在**当前批次**的有效记录（复用 device_record 软删口径）、释放该批次 active 认领；**房间保持 enabled、不软删**，其他批次/历史轨迹与台账保留；适用于"该房间在这批被错误认领/拍照"。
   - `scope=all_history`：软删该房间全部有效记录（跨批次）、释放全部 active 认领，并把 **room 置 is_deleted=1/deleted_at**（active_key 自动置 NULL，释放 uk_room_name，之后可重建同名房间）；适用于"房间号本身建错，应彻底消失"。
4. 任一子步失败整体回滚（沿用批次 13.3 的单事务 try/except IntegrityError + rollback 模式）。

**新增/复用的 repository（沿用 0003 批次级联的命名与软删口径，不新建表）**：

- `room_repo`：新增 `mark_deleted(db, room, now)`（is_deleted=1）；`get_by_id`/`list_enabled`/`list_paged`/`list_for_*`/名称查重（4092）全部**默认过滤 is_deleted=0**；新增 `usage_counts(db, room_id)`（跨批次有效记录数、active 认领数、覆盖批次数、当前批次计数）。
- `record_repo`：新增 `soft_delete_effective_by_room(db, room_id, operator, now)`、`soft_delete_effective_by_room_batch(db, room_id, batch_id, operator, now)`（已有按批次的 `soft_delete_effective_by_batch`，按 room 维度补同构方法）。
- `claim_repo`：新增 `release_active_by_room(db, room_id, operator, now)`、`release_active_by_room_batch(db, room_id, batch_id, operator, now)`（同构于现有 `release_active_by_batch`）。

**查询收口（repository 层，与批次/记录软删一致）**：软删房间不出现在 5.2 列表、5.3 详情（命中 id 4040）、H5 认领/房间列表、看板 10.1、房间详情 17.1、待办 19.1、台账 20.1/20.2（经 room_id 关联）；软删记录不进上述统计。`current_batch` 因房间仍 enabled，仅其当前批次数据消失、看板回到该房间"未认领/0 记录"。

**与停用的边界**：停用（enabled=0）是"不再参与但保留可见"；强删（all_history）是"从一切视图消失"。日常跳号房间仍首选停用；强删仅用于建错房间/错误数据清理。

#### 13.14.2 契约一致性订正（后端对齐，前端撤除兼容层）

真实后端联调走查发现 3 处后端实现偏离冻结契约（后端测试把偏差写死，导致"全绿"未拦截）。v0.3.1 后端必须改为契约口径并修正测试断言：

1. **4096 批次已存在**：`data` 必须是完整 Batch DTO（含 `batch_name`），现状仅返回 `{batch_id,batch_type,batch_date}` 导致前端弹窗"空括号"。改 `batch_service` 用统一 `batch_to_dict`。
2. **4.11 地图列表**：响应键名必须为 `map_images`（现状误为 `images`）；4.10 完整 DTO 内同样为 `map_images`。
3. **4.9 删除一张地图**：响应必须直接带剩余 `map_images`（现状仅 `{deleted,map_id,batch_id}`）。
4. 分页：`page_size` 统一硬上限 **100**（现状已在 `deps.py` 限制，契约补写明）。

对应测试 `tests/test_admin_batches.py` 中把 `data["images"]`、删图后重新 GET、4096 不验 batch_name 等断言改为契约口径。前端在后端修复后撤除 `batchMaps.ts` 的 `map_images ?? images` 兼容、4.9 可改用响应剩余列表（不再强制重拉）。

#### 13.14.3 橙分支手动输入门槛 3 → 1（覆盖 PRD 第 425 条）

- 现场存在"肉眼清晰可读、OCR 反复识别失败"的标签，3 次重拍门槛拖慢清点。经项目负责人确认：**橙分支重拍 1 次仍失败即开放"手动输入编号"入口**（原 3 次）。
- **纯前端 H5 改动**：`RoomInventory.vue` 的 `openManual` 门槛 `retryCount < 3` 改为 `< 1`；橙分支重拍弹窗的计数/文案（"第 n/3 次"、引导按钮可用态）同步为新阈值；手动输入仍**强制保留标签照片**、仍过完整三级查重、落库 manual/manual。
- 后端 8.2 `create_manual` **不做次数校验**（仅记录 retry_count），无需改动。
- 不变："无标签/残缺"灰分支始终可主动选择；但有编号设备仍应走手动输入而非无码。

#### 13.14.4 前端规划（v0.3.1）

- **Rooms 房间管理**：删除非空房间时改为"删除范围"二次确认弹窗（参考 4095 批次删除的级联确认）：展示 record_count/claim_count/batch_count；单选项"仅当前批次（默认，带 current_batch.batch_id）/全部历史（红字警示）"，确认后带 force=1+scope 重试；空房间走普通确认。
- **H5 清点**：橙分支门槛与计数文案 3→1（13.14.3）。
- **地图**：后端订正后撤除 `batchMaps.ts` 的 `images` 兼容、4.9 改用响应剩余列表。
- `src/api/rooms.ts` 扩展删除方法签名（force/scope/batch_id）；新增 4093 范围确认的交互处理（复用 adminErrorHandler 的弹窗模式）。

#### 13.14.5 兼容性与测试

- 0004 仅给 room 加列（有默认值、旧唯一约束对未删除数据等价），v0.3 全部 **172 个测试**不受影响；新增能力以追加测试覆盖（见 database.md 9.4.3）；`alembic check` 零漂移、upgrade/downgrade 各演练一次；
- 契约订正只改响应键名/补字段，属向后兼容方向（超集/对齐），但必须同步修正固化偏差的测试；
- 不新建表、不引入 Redis/MQ/MinIO/微服务/异步 ORM/账号体系；照片/地图仍走本地 `/uploads`。

---

## 14. 风险与待确认清单

> 以下条目**不改变 PRD 口径**，供 MainAgent 提交业务方/IT 确认；标注【默认口径】的按 PRD 决议先行实现。

### 14.1 需求侧待确认（PRD Q 项的默认实现口径）

1. **Q-04 店长—房间长期负责关系初始名单**【默认口径】：一期无初始名单，店长在 H5 多选自填，写入 `room.owner_store_manager`（单人字段，多店长同名时按姓名精确匹配）；管理员可在 F-17 编辑覆盖。风险：一个房间多个店长负责时单字段无法表达，需业务确认是否允许逗号分隔多人（当前按单值实现）。
2. **Q-05 队长是否拍照**【默认口径】：队长以技术人员身份走 H5 拍照，无特殊角色。
3. **Q-15 重复编码线上闭环（v0.3 已更新）**：PRD v0.3 已在 device_record 增加 dup_handle_* 字段与 F-23 闭环（pending/relabeled/resolved，18.3 接口），不建工单；核实与贴新码仍在线下完成。
4. **Q-21 照片保留期限**【默认口径】：不自动清理，原图永久保留，IT 手工维护磁盘容量；需 IT 给出磁盘容量与巡检周期（见部署文档备份章节）。**v0.3 批次地图同样不自动清理，纳入同一份备份**。
5. **Q-27 店长历史自查**【默认口径】：H5 只看当天记录；全部历史在 PC 后台按 daily 批次查询/导出。
6. **Q-31 库房清单**【默认口径】：不预置任何库房，管理员在 F-17 自行新增；不阻塞开发。
7. **Q-32 房间主数据审计**【默认口径】：仅保留 `created_at/updated_at/enabled`，不做审计表；二期视决议再补。**v0.3 批次重开/删除同样不做操作日志（PRD 不做清单第 13 项）**。
8. **空房间提交（业务已确认 2026-10-18）**：**空房间不用清点**。维持现状：房间至少 1 条有效记录才能提交并生成文案；不新增房间提交表（仍为 5 张表）。空房间/空库房由队长通过看板"未提交房间"名单线下核对，系统不做"0 设备无异常"提交。
9. **店长与房间多对多关系（业务已确认 2026-10-18）**：**按单字段实现**。`room.owner_store_manager` 一名店长可负责多个房间、一个房间仅一名负责店长（查询按姓名反查）；店长自填覆盖时按 api-contract 7.2 返回覆盖提示；管理员可在 F-17 编辑。不建关联表（仍为 5 张表）；将来若出现共管房间再按二期变更处理。
10. **损坏明细文案的数量格式**：现网同时存在"一损坏补光灯""两个灯罩损坏"两种句式，系统按类型聚合生成默认文案且预览可编辑；若业务要求固定句式，请在联调前给出样例。
11. **v0.3 待确认：含历史软删记录的批次如何删除**【默认口径】：空批次判定只看"有效记录 + active 认领"。若批次只存在历史软删记录（如误拍后删除），严格按判定它仍非空（device_count=0 但有 is_deleted=1 的行，FK RESTRICT 会阻止物理删除），因此删除按钮在该批次上走"非空"分支：4095 计数为 0/0 时前端弹窗会出现"记录数 0、认领数 0 却要求级联"的体验矛盾。**默认实现：device_count/claim_count 只计有效；物理删除前额外检查是否存在任意 device_record/room_claim 行（含软删/非 active），存在则改走 force=1 软删（不再物理删除）**。请业务确认此口径；该边界不影响 4095 主体场景（正常非空批次 N、M > 0）。
12. **v0.3 待确认：open 批次是否允许删除/地图管理**【默认口径】：PRD 未限定仅 closed 可删，默认 open/closed 均可删除（同样二次确认）、均可管理地图；4230 只拦截盘点写操作（认领/上传/编辑/提交/手动新增）。
13. **v0.3 待确认：手动新增无照片记录**【默认口径】：F-19 明确标签/设备照片"可选"，DB 列 tag_photo_path 为 NOT NULL，默认以空字符串 `''` 落库（DTO tag_photo_url=null），由 18.2 补传；H5 无码登记仍强制 1 张照片（Q-11）不变。需前端在清单与导出中兼容"无照片"占位。
14. **v0.3 待确认：地图张数上限与格式**【默认口径】：单批次 20 张（BATCH_MAPS_MAX）、单张 12MB、jpg/jpeg/png；地图多为手机截图/拍照，不做缩略图。若队长实际地图数量超 20，再调整配置。
15. **v0.3 待确认：催办按负责人展开的 daily 口径**【默认口径】：full_zone 按 active 认领的 claimer_name 展开；daily 无认领，按 claimer_names 催办时按 photographer_name 匹配当天未提交房间（一期催办入口主要挂在集中盘点看板，daily 命中为空则不报错、items 为空）。
16. **v0.3 待确认：待办分类重叠展示**【默认口径】：一条记录可同时计入 uncertain/damaged/recheck 等多个分类，计数不去重、各 tab 独立；PRD 未要求去重，保持与看板/异常清单同口径。

### 14.2 技术风险与验证要求

11. **PaddlePaddle 安装包体积与内网镜像构建**：PaddlePaddle wheel 体积大（数百 MB），内网构建必须准备内网 PyPI 镜像（Dockerfile 已留 `PIP_INDEX_URL` 构建参数）；`paddlepaddle==3.0.0` 与 `paddleocr~=3.0.0` 的版本配对必须在内网环境实装验证（3.13 轮子可用性、与 numpy/opencv 共存）。
12. **PaddleOCR 模型文件预置**：模型不得运行时走公网。须在部署前于联网环境 `paddleocr` 下载模型（检测/方向分类/识别三套）后整体拷贝到内网 `OCR_MODEL_DIR`，并以只读卷挂载进容器；具体模型版本随 paddleocr 版本确定，由后端工程师在联网机导出目录清单并交 IT 预置（deployment.md 6.3 给步骤）。
13. **PaddleOCR 3.x API 变更（3.x 兼容点）**：PRD 冻结的 `PaddleOCR(use_angle_cls=True, lang='ch')` 是 2.x 参数名，PaddleOCR 3.x 角度分类参数为 `use_textline_orientation`。`app/recognition/ocr.py` 必须在封装层用 try/except 或参数签名探测兼容两种参数名，**对外只暴露统一构造方式**，不允许该差异泄漏到 service 层；若 3.x 最终无法兼容 Python 3.13，则需业务/架构共同评审降级 paddleocr 2.x + Python 版本的可行性（与"Python 3.13"既定决策冲突，故列为风险而非默认选项）。
14. **小字号中文标签 OCR 准确率未知**：覆膜反光、小字号、磨损标签上的中文识别率必须靠真实样本评测（第 11 节），未达标前不得承诺绿分支自动入账准确率；评测结果是上线准入条件。
15. **pyzbar 原生依赖**：Windows 本地开发需安装 zbar（推荐通过安装包或 conda），Linux 镜像已在 Dockerfile 装 `libzbar0`；需在团队开发机实测安装路径。
16. **微信内置浏览器兼容**：`<input type="file" accept="image/*" capture="environment">` 的相机/相册行为在 iOS/安卓微信各版本不一致（部分版本 capture 会直接开相机而隐藏相册）；前端必须实测"只拍照、只相册、拍照+相册"三种调起方式，相册入口必须显式提供（PRD Q-26）；compressorjs 在微信内核的 canvas 压缩与 EXIF 行为需真机回归。
17. **模型内存占用**：PaddleOCR 中文模型常驻内存数百 MB，需在目标部署机实测（建议 ≥8GB 内存）；若部署机内存不足，需更换更小模型或申请机器，不得通过裁剪功能规避。
18. **OCR 并发排队与 3 秒目标**：若 4–6 人同时上传的多为无码/磨损标签（全部走 OCR），信号量排队可能拖慢 P95；`OCR_CONCURRENCY` 必须按 4.5 压测标定，本文初始值 2 不承诺为最终值。
19. **前端压缩参数对识别的影响**：maxWidth 1600、quality 0.8 是初始值，过小会降低小字号 OCR 率；须结合评测脚本对压缩前后样本对比，必要时为标签照提高分辨率。
20. **MySQL 时区与时间口径**：容器固定 `TZ=Asia/Shanghai`，连接串与 MySQL 均按北京时间；API 时间统一 `YYYY-MM-DD HH:mm:ss` 字符串（见 api-contract.md），不向客户端返回 naive/aware 混合时间。
21. **并发认领与改派的边界**：改派时若新旧负责人同时操作，以 `room_claim` 的 active 唯一索引 + 事务为准；看板显示允许秒级延迟。
22. **群消息发送失败不入库**：一期不记录消息发送历史（PRD 无此产出物），发送失败仅前端可重试；若需要可追溯的发送记录，属二期需求。
23. **active_key 生成列与 MySQL 版本（v0.3）**：STORED 生成列在 MySQL 8.0 支持，与 room_claim.active_key 已实测的同构能力一致；风险在于 Alembic autogenerate 对生成列/索引改造的识别不可靠，0003 必须手写 SQL（database.md 9.3），落地后 `alembic check` 零漂移、并在测试库验证 upgrade/downgrade 各一次。
24. **级联软删与恢复的约束冲突（v0.3）**：软删后同日期同类型重建了新批次，再把旧批次 SQL 置回 is_deleted=0 会撞 uk_stocktake_date_type；一期不做恢复 UI，恢复指引中必须写明"先处理/删除重建批次"。同理 claim 置回 active 前要确认无新的 active 认领。
25. **batch_maps JSON 读改写并发（v0.3）**：单 worker 部署无并发写，但地图多图上传与删除并发请求理论上存在最后写覆盖（lost update）；默认不做乐观锁（低风险），必要时在事务内对 stocktake 行 SELECT ... FOR UPDATE 后再改 JSON。
26. **地图/手动新增与上传体积（v0.3）**：多图一次性上传总耗时与 Nginx 60s/12m 单文件限制需实测；前端逐张或小批量上传更稳，`BATCH_MAPS_MAX=20` 为上限不是一次必传数。
27. **台账跨批次聚合的性能（v0.3）**：asset_no 分组随记录量增长（一期数万级），idx_record_asset 足够；无码名称 LIKE '%kw%' 无法走索引，限定在单批次（batch_id）范围内执行，避免全表扫描。
28. **待办/看板计数口径分叉（v0.3）**：看板、房间详情、待办三处计数若各写 SQL 极易不一致；架构要求 dashboard_service 下沉共享函数，CR 与测试（91+新增）必须核对三处数字一致。
