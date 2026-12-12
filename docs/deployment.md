# StreamGear 部署方案（deployment.md）

| 文档版本 | v1.2（v1.0 对应 PRD v0.2；**v0.3 增量**：0003 迁移、uploads/maps 目录与备份、BATCH_MAPS_MAX；**v0.3.1 增量**：0004 房间软删迁移；房间级联软删不新增上传目录、复用既有照片/地图备份） |
|---|---|
| 部署形态 | 内网单机 Docker Compose：mysql、backend、nginx 三服务 |
| 不依赖 | 任何公网服务（构建阶段需内网镜像源；运行时模型/依赖都本地） |
| 唯一入口 | Nginx 80 端口；H5 地址 `http://<内网IP>/h5/`，后台 `http://<内网IP>/admin/` |

---

## 1. 拓扑与端口

```
              内网 WiFi / 有线
                    │
        ┌───────────▼────────────┐
        │ 宿主机（建议固定内网 IP）│
        │  Nginx 容器  :80       │◄── 唯一对外端口
        │   ├─ /h5/    静态 H5    │
        │   ├─ /admin/ 静态后台   │
        │   ├─ /api/   → backend  │
        │   └─ /uploads/ 照片与批次地图静态 │
        │  Backend 容器 :8000（不发布）│
        │  MySQL 容器  :3306（不发布）│
        └────────────────────────┘
```

- MySQL 3306、Backend 8000 只在 compose 内网 `streamgear-net` 可达，不映射宿主机端口；
- 出站：只有 backend 向飞书 Webhook 发 HTTPS POST（若内网有代理白名单，给机器开通对 `open.feishu.cn` 的出站 443；若飞书机器人在公司网络不可达，消息只能走"复制"兜底，不影响其他功能）。

## 2. 三服务说明（与 docker-compose.yml 对应）

### 2.1 mysql 服务

- 镜像 `mysql:8.0`；
- 启动参数强制 `character-set-server=utf8mb4`、`collation-server=utf8mb4_unicode_ci`；
- 命名卷 `mysql_data` 持久化 `/var/lib/mysql`；
- 临时库名由 `MYSQL_DATABASE`（默认 streamgear）；
- 健康检查 `mysqladmin ping`，每 10s 一次，start_period 30s；
- 不发布端口；需要本机调试时临时加 `ports: ["127.0.0.1:3306:3306"]`，调试完去掉。

### 2.2 backend 服务

- 由 `backend/Dockerfile` 构建：python:3.13-slim + `libzbar0 libgl1 libglib2.0-0`（pyzbar/OpenCV 运行库）；
- 命名卷 `uploads_data:/app/uploads` 持久化照片（**v0.3 起同时承载批次地图 `uploads/maps/{batch_id}/`，目录布局见 architecture 5.4**）；
- 模型目录以只读卷挂载 `HOST_MODEL_DIR:/app/models/paddleocr:ro`；
- 启动命令：`alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1`；
  - **自动迁移幂等**：Alembic 版本表保证迁移只执行一次；0002 种子迁移自身幂等（database.md 9.2）；容器重启/升级镜像时重复执行无副作用；
  - **v0.3 升级自动执行 0003**（stocktake 加 batch_maps/is_deleted/deleted_at/active_key 与唯一约束改造、device_record 加 dup_handle_*；database.md 9.3）；0003 为在线 DDL，新列均有默认值，存量数据无需回填；升级前必须完成第 5 节备份，升级后按 7 节清单验证 `alembic current` 为 0003 且 `alembic check` 零漂移；
  - **v0.3.1 升级自动执行 0004**（room 加 is_deleted/deleted_at/active_key 与 uk_room_name 改造；database.md 9.4）；0004 同为在线 DDL，新列有默认值、旧唯一约束对未删除数据等价，存量无需回填；升级后验证 `alembic current` 为 0004、`alembic check` 零漂移；房间级联软删仅标记数据，不新增/删除 uploads 文件目录；
  - **uploads 目录自举**：应用启动（lifespan）确保 `uploads/.tmp`、照片日期目录所需父级以及 `uploads/maps` 存在（不存在则创建），无需手工 mkdir；卷需保持可写；
  - 依赖 mysql 健康检查通过后才启动；
- 单 worker 理由见 architecture 4.3；lifespan 内完成 PaddleOCR 初始化与预热（首启可能耗时数十秒，期间识别接口 5030）。

### 2.3 nginx 服务

- 由 `deploy/Dockerfile.nginx` 多阶段构建：node:20 装依赖、`npm run build` → nginx:1.27-alpine 托管 `dist`；
- 配置 `deploy/nginx.conf` 以只读卷挂载，便于不重建镜像调整；
- 80 端口发布；`client_max_body_size 12m`；
- `/uploads/` 以只读卷共享同一个 `uploads_data` 卷（backend 写、nginx 读）；**v0.3 批次地图位于 `/uploads/maps/`，已被该 location 覆盖，无需新增任何 nginx location 或配置**；目录列举（autoindex）保持关闭，与照片同口径（architecture 第 12 节）；
- `/api/` 反代并设置 60s 读超时（覆盖 OCR 排队；地图多图上传为单请求多 part，12m 为单文件上限、60s 超时沿用）。

## 3. 环境变量全表（同步 .env.example）

| 变量 | 必填 | 默认/示例 | 用在哪 | 说明 |
|---|---|---|---|---|
| MYSQL_ROOT_PASSWORD | 是 | change_me_xxx | mysql + backend | 容器 MySQL root 口令；后端 DATABASE_URL 要同步使用 |
| MYSQL_DATABASE | 否 | streamgear | mysql + backend | 数据库名，容器首启自动创建 |
| DATABASE_URL | 是 | mysql+pymysql://root:pwd@127.0.0.1:3306/streamgear?charset=utf8mb4 | backend（本地开发） | 容器内被 compose 覆盖为 `@mysql:3306` |
| ADMIN_PASSWORD | 是 | change_me_admin | backend | PC 后台唯一固定口令；建议 12 位以上 |
| ADMIN_TOKEN_TTL_HOURS | 否 | 12 | backend | 口令 token 有效期 |
| FEISHU_WEBHOOK_TECH_URL | 否 | 空 | backend | 技术群机器人地址；空则技术消息仅能复制 |
| FEISHU_WEBHOOK_STORE_URL | 否 | 空 | backend | 店长群机器人地址；空则店长消息仅能复制 |
| FEISHU_WEBHOOK_SECRET | 否 | 空 | backend | 非空=加签模式（HMAC-SHA256）；空=关键词模式（关键词设"设备"） |
| UPLOAD_DIR | 否 | ./uploads（本地）/app/uploads（容器） | backend | 照片根目录；v0.3 批次地图存其下 `maps/` 子目录 |
| BATCH_MAPS_MAX | 否 | 20 | backend | v0.3 单批次地图张数上限；单张仍受 12MB、jpg/jpeg/png 限制（architecture 14.1 第 14 条） |
| OCR_DEVICE | 否 | cpu | backend | 一期固定 CPU |
| OCR_MODEL_DIR | 否 | ./models/paddleocr（本地）/app/models/paddleocr（容器） | backend | PaddleOCR 模型目录，禁止运行时公网下载 |
| HOST_MODEL_DIR | 否 | ./models/paddleocr | compose | 宿主机模型目录（compose 挂载源） |
| OCR_CONCURRENCY | 否 | 2 | backend | 同时进行 OCR 推理的请求数，压测标定（architecture 4.2/4.5） |
| RECOGNIZE_TIMEOUT_SECONDS | 否 | 30 | backend | 识别接口总超时（含排队），超时返回 5040 |
| APP_ENV | 否 | dev | backend | dev/prod |
| APP_HOST | 否 | 0.0.0.0 | backend | 监听地址 |
| APP_PORT | 否 | 8000 | backend | 监听端口（容器内） |
| TZ | 自动 | Asia/Shanghai | 全部 | compose 已写死 |

> 任何真实值只放 `.env`（已被 .gitignore 忽略）；`.env.example` 里禁止出现可用密钥与真实 Webhook。

## 4. 内网从零部署步骤

### 4.1 机器要求与申请

- 建议配置：**4 核 CPU、8GB 内存、100GB 以上磁盘**（照片永久保留，按每次盘点约 3000~5000 张、每张约 1~2MB 估算，一年约 20~40GB，由 IT 按盘点频次复核）；
- 操作系统：Windows 内网服务器可装 Docker Desktop（需 WSL2）或 Linux（推荐 Ubuntu 22.04 + Docker Engine / Docker Compose v2）；
- 安装 Docker 与 Docker Compose 插件（安装包提前从内网软件源拷贝）；
- **向 IT 申请固定内网 IP**（如 192.168.x.x），手机连公司内网 WiFi 即可访问；
- 若机器在飞书网络白名单外，申请对 `open.feishu.cn:443` 放行，否则只保留复制。

### 4.2 准备内网镜像源（关键，提前做）

1. 内网 PyPI 镜像（devpi/nexus 或 Artifactory 均可）：确认有 Python 3.13 轮子，重点是 `paddlepaddle==3.0.0`、`paddleocr~=3.0.0`、`paddlex==3.0.3`、`opencv-contrib-python==4.10.0.84`（paddlex 强制 contrib，与 headless 同 cv2 命名空间，二选一，勿混装）、`numpy>=2.1,<2.2`（Python 3.13 无 numpy 1.26 预编译轮）、`setuptools`（paddle 运行时隐式依赖）、`pymysql`、`cryptography`；安装时带 `-c constraints.txt` 锁定 paddlex 的大批传递依赖，防止漂移（版本选择理由见 backend/SETUP-NOTES.md）；
2. 内网 npm 镜像（nexus/verdaccio）：同步 vue/vite/vant/element-plus 等包；
3. 内网容器镜像仓库（Harbor）或预先 `docker pull` 导出的镜像：`mysql:8.0`、`python:3.13-slim`、`node:20-slim`、`nginx:1.27-alpine`；
4. 模型预置见 6.3。

### 4.3 构建与启动

在**项目根目录**：

```bash
# 1) 准备配置
cp .env.example .env
# 编辑 .env：设置 MYSQL_ROOT_PASSWORD、ADMIN_PASSWORD、两个 Webhook（可后补）、HOST_MODEL_DIR

# 2) 构建（在内网镜像源可达的机器上）
#    后端镜像传内网 pip 源：
docker compose -f deploy/docker-compose.yml build \
  --build-arg PIP_INDEX_URL=https://pypi.org/simple \
  --build-arg NPM_REGISTRY=https://registry.npmjs.org/
# （Dockerfile 中 PIP_TRUSTED_HOST 若内网源为 http，后端工程师构建时补 --trusted-host 或改 https）

# 3) 启动
docker compose -f deploy/docker-compose.yml up -d

# 4) 观察后端日志，确认迁移与模型预热完成
docker logs -f streamgear-backend
# 看到 "Application startup complete" 且无模型下载相关报错即就绪

# 5) 验证（命令在宿主机另开终端执行）
curl -I http://127.0.0.1/h5/
curl -I http://127.0.0.1/admin/
curl    http://127.0.0.1/api/v1/batches/current?batch_type=full_zone   # 期望 code=0,data=null
```

### 4.4 初始化与访问

1. 首次启动迁移自动写入 84 个预置房间（7101–7122、7201–7231、7332–7362）与 11 类资产类型；
2. 队长打开 `http://<固定IP>/admin/`，输入 `ADMIN_PASSWORD` 进入后台；
3. 房间管理里批量勾选停用跳号房间、新增库房（Q-31）；
4. 技术人员/店长手机连内网 WiFi 打开 `http://<固定IP>/h5/`；
5. 微信内置浏览器同样访问该地址（建议把地址生成二维码贴在办公区）。

### 4.5 升级流程

```bash
# 在部署机本地更新代码（由项目负责人提供新版本文件，不做任何远程拉取，禁止 git pull/fetch）
docker compose -f deploy/docker-compose.yml build --build-arg ...   # 同上
docker compose -f deploy/docker-compose.yml up -d                   # 重建变更的服务
# backend 启动时自动执行新增迁移；照片与数据在命名卷中，不受影响
```

升级前先执行第 5 节备份；若迁移需要回滚，由后端工程师按 Alembic downgrade 预案操作（一期评审后再开放 downgrade，默认只向前修复）。

- **v0.3 升级专项（0003）**：0003 提供可回退 downgrade（database.md 9.3），但 downgrade 要求库内不存在多条同日期同类型的已软删批次（否则恢复旧唯一约束 `(batch_date, batch_type)` 会冲突）；回滚前先在测试库演练，并按 9.3 的前置条件处理软删数据。
- **v0.3.1 升级专项（0004）**：0004 提供可回退 downgrade（database.md 9.4），但 downgrade 恢复旧单行唯一约束 `uk_room_name(room_name)` 时，要求库内不存在多条软删同名房间（is_deleted=1），否则冲突；回滚前在测试库演练。房间级联软删不删照片文件，uploads 备份范围不变。

## 5. 备份方案

### 5.1 数据库定时备份

`deploy/backup/db_backup.sh`（随仓库交付，Linux 宿主机/cron 使用）：

```bash
#!/usr/bin/env bash
# StreamGear MySQL 定时备份（由 IT 配 crontab，如每天 23:30）
# 用法： db_backup.sh <保留天数>
set -euo pipefail
KEEP_DAYS="${1:-30}"
BACKUP_DIR="/data/streamgear-backup/db"
mkdir -p "$BACKUP_DIR"
TS=$(date +%Y%m%d_%H%M%S)
OUT="$BACKUP_DIR/streamgear_$TS.sql.gz"

# 容器内 mysqldump（容器名 streamgear-mysql，口令从 .env 同源获取，这里用 root 配置）
docker exec streamgear-mysql sh -c \
  'exec mysqldump --single-transaction --routines --triggers \
     -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"' \
  | gzip > "$OUT"

echo "backup ok: $OUT"
find "$BACKUP_DIR" -name 'streamgear_*.sql.gz' -mtime "+$KEEP_DAYS" -delete
```

crontab（每天 23:30）：

```
30 23 * * * /opt/streamgear/deploy/backup/db_backup.sh 30 >> /var/log/streamgear-backup.log 2>&1
```

恢复演练：

```bash
gunzip -c streamgear_YYYYMMDD_HHMMSS.sql.gz | docker exec -i streamgear-mysql \
  sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"'
```

> 必须**每季度做一次恢复演练**（在测试机上恢复并抽查记录数），备份不可恢复等于没备份。

### 5.2 照片与批次地图目录备份

- 照片与批次地图均在命名卷 `uploads_data`（宿主机路径用 `docker volume inspect streamgear_uploads_data` 查看，通常在 `/var/lib/docker/volumes/`）；
  - 照片：`uploads/{batch_date}/{room_id}/`；
  - **v0.3 批次地图：`uploads/maps/{batch_id}/`（与照片同属一个卷，下述 rsync 已整体覆盖，无需单独任务）**；
- 建议每日 rsync 到内网存储（NAS/备份服务器）：

```bash
# /etc/cron.daily/streamgear-uploads 或 crontab 每天 00:30
30 0 * * * rsync -a --delete /var/lib/docker/volumes/streamgear_uploads_data/_data/ \
  demo@backup.example.invalid::streamgear/uploads/
```

- 照片与地图不做自动清理（Q-21），但 IT 需监控容量（df 告警阈值 80%；地图按每批次最多 20 张、每张 ≤12MB 估算，集中盘点增量很小）；
- 注意：批次级联软删（force=1）保留地图文件以备恢复，rsync `--delete` 只同步"物理删除"（空批次硬删会删目录），软删批次的地图文件仍在卷内并继续备份；
- 模型目录 `HOST_MODEL_DIR` 随安装包备份一次即可，日常不变。

### 5.3 整机迁移

新机器安装 Docker → 拷贝 `.env`、`models/` 目录 → 恢复 db 备份与 uploads 卷 → 启动 compose；可作为灾难恢复预案。

## 6. 本地开发指南

### 6.1 后端

```powershell
# Windows PowerShell（项目根目录）
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip -i https://pypi.org/simple --trusted-host pypi.org
pip install -r backend/requirements.txt -i https://pypi.org/simple --trusted-host pypi.org
```

- **pyzbar 原生依赖（Windows）**：需安装 ZBar（建议安装 64 位 zbar Windows 安装包，把 zbar.dll 所在目录加入 PATH；或改用 conda 安装 `pyzbar`）；
- 本地 MySQL 8：可用 Docker 单独起：

  ```bash
  docker run -d --name streamgear-mysql-dev -p 3306:3306 \
    -e MYSQL_ROOT_PASSWORD=dev_pwd -e MYSQL_DATABASE=streamgear \
    mysql:8.0 --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci
  ```

- 配置本地 `.env`（DATABASE_URL 指向 127.0.0.1:3306）；
- 初始化 Alembic（后端工程师操作）：

  ```bash
  cd backend
  alembic init alembic            # 生成 alembic.ini、alembic/ 骨架（已在仓库预留目录，可直接补 env.py）
  # 修改 alembic.ini：sqlalchemy.url 由 env.py 从环境变量 DATABASE_URL 读取，不写死口令
  # alembic/env.py 导入 app.db.base 与 app.db.models 全部模型
  alembic revision --autogenerate -m "0001 create tables"
  alembic upgrade head
  ```

- 启动：`uvicorn app.main:app --reload --port 8000`（开发期可用多线程默认配置；`--reload` 只在 dev 用）；
- 本地 `/uploads/` 静态服务由 FastAPI `app.mount("/uploads", StaticFiles(...))` 仅在 APP_ENV=dev 时挂载（生产由 Nginx 负责）。

### 6.2 前端

```powershell
cd frontend
npm config set registry https://registry.npmjs.org/   # 内网源
npm install
npm run dev      # Vite dev server，配置 server.proxy 把 /api、/uploads 代理到 http://127.0.0.1:8000
```

- 前端工程师需按 architecture 2.2 实现 `vite.config.ts`：两套构建入口（H5 `base:'/h5/'`、后台 `base:'/admin/'`）、unplugin 按需引入 Vant/Element Plus、dev 代理；
- 真机调试：手机与电脑同内网，访问 `http://<电脑内网IP>:5173/h5/`；微信内打开同样地址测试相机/相册/压缩（architecture 14.2 第 16 条）。

### 6.3 PaddleOCR 模型预置（不走公网）

1. 在一台**能联网的同架构机器**上，安装与内网完全一致版本的依赖（`paddlepaddle==3.0.0`、`paddleocr~=3.0.0`（解析为 3.0.3）、`paddlex==3.0.3`，见 backend/requirements.txt）；
2. 下载/准备三套 **mobile 模型**（约 24MB，目录名固定为 `det`/`rec`/`cls`），官方模型名如下（须与各目录 `inference.yml` 内 `Global.model_name` 一致，3.x 会做一致性校验）：

   | 子目录 | 用途 | 模型名 |
   |---|---|---|
   | `det` | 文本检测 | `PP-OCRv5_mobile_det` |
   | `rec` | 文本识别 | `PP-OCRv5_mobile_rec` |
   | `cls` | 文本行方向分类 | `PP-LCNet_x1_0_textline_ori` |

   每个子目录含 `inference.yml`/`inference.json`、`*.pdiparams`、`*.pdmodel` 等文件。开发机已在 `backend/models/paddleocr/{det,rec,cls}/` 预置并跑通评测，可直接整目录拷贝，不必重新下载。
3. 整个 `paddleocr/` 目录拷贝到内网部署机，按 `.env` 的 `HOST_MODEL_DIR` 放置（如 `/opt/streamgear/models/paddleocr`），容器内只读挂载为 `/app/models/paddleocr`；后端 `app/recognition/ocr.py` 以 3.x 参数显式传入三套 `*_model_dir` + `*_model_name`（从 inference.yml 读取），并设 `use_doc_orientation_classify=False`、`use_doc_unwarping=False`、`use_textline_orientation=True`、`text_det_limit_side_len=1280`，**禁止运行时公网下载**；
4. 验收：断网启动后端，识别接口能正常出结果；日志中不出现任何下载模型的 HTTP 请求。

### 6.4 识别评测（上线准入）

```bash
cd backend
python -m scripts.eval_recognition --samples ../samples --out eval.csv
```

- 样本 30–50 张，分类见 `samples/README.md`；
- 标准：清晰绿 ≥95%、倒置绿+黄 ≥90%、P95 满足 3 秒预算（architecture 第 11 节）；
- 结果与阈值调整记录在调参记录中，阈值回写 architecture 3.4。

## 7. 上线检查清单

- [ ] `.env` 已改默认口令，未提交 Git；
- [ ] 模型目录已预置，断网启动验证无公网下载；
- [ ] 迁移自动执行成功，84 房间 + 11 类型可查；
- [ ] `/h5/`、`/admin/`、`/api/v1/batches/current` 均可访问；
- [ ] 安卓/iOS 系统浏览器 + 微信内置浏览器拍照/相册/压缩真机通过；
- [ ] 4–6 并发压测 P95 ≤ 3 秒（architecture 4.5）；
- [ ] 30–50 张样本识别评测达标；
- [ ] 两个飞书群（或仅复制兜底）验证通过；关键词模式关键词为"设备"；
- [ ] db_backup 与 uploads rsync 已排期，完成一次恢复演练；
- [ ] 固定内网 IP；磁盘容量监控告警就位。

### 7.1 v0.3 升级检查项

- [ ] 已完成第 5 节数据库与 uploads 卷备份（备份含 `uploads/maps/`）；
- [ ] 升级后 `alembic current` 指向 0003，`alembic check` 零漂移；
- [ ] 容器内 `/app/uploads/maps` 存在且可写（lifespan 未建则手工创建并赋权）；
- [ ] H5 颜色认领页可查看批次地图（`GET /api/v1/batches/{id}/maps` 返回 map_images）；
- [ ] PC 自主创建批次（4096 拦截）、重开、空批次删除（硬删+地图目录删除）、非空批次删除（4095→force=1 级联软删）、删除后同日重建各验证一次；
- [ ] 房间详情、手动新增、编辑补全（含损坏与照片）、重复处理、待办 6 类计数、台账搜索/历史、催办文案冒烟通过；
- [ ] 一期 91 个测试全部通过（architecture 13.13）。
