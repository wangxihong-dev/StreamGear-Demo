# StreamGear API 契约（api-contract.md）

> 手机更新：主机照片接口接收整机高清图，直接保存。无码登记支持可选 UUID `request_id`，同一次登记重试须复用。房间提交成功会返回 `data.export_path` 并写入一小时的房间下载 Cookie。在提交时使用的浏览器中打开该路径即可下载本房间 Excel。

| 文档版本 | v1.3（一期 v1.0；v0.3/v0.3.1 增量；**v0.4 改造**：条码优先与局部十位数字 OCR、主机照片独立上传、盘点表合并导出、颜色分区与批次地图下线） |
|---|---|
| 端到端路径 | 客户端 → Nginx → FastAPI：所有接口前缀 `/api/v1` |
| 状态 | 当前生效契约为 v1.3；历史版本条款仅在明确标注“已废弃/历史”时供追溯，不再作为调用依据。字段变更必须先回写本文并通知后端/前端/测试 |
| H5 无鉴权 | 身份+姓名是业务字段而非登录态；仅 `/api/v1/admin/**` 需后台口令 token（HttpOnly Cookie）；普通设备识别与独立主机照片上传均按房间权限校验 |
| v0.4 增量索引 | 3.4 识别策略、3.6 HostPhoto DTO、6.4 主机上传、12.1 盘点表合并导出；4.8/4.9/4.11 与 12.2 独立无码导出已废弃；`zone_color`、`batch_maps` 不再属于任何现行 DTO |
| v1.3 变更摘要 | **新增** `POST /host-photos/upload`；**变更** `/recognition/upload` 为 ZXing 条码优先、有效预处理变体投票、局部 OCR 仅接受十位数字，`/admin/exports/stocktake` 合并有码/无码/主机照片，批次删除非空计数新增 `host_photo_count`；**废弃**批次地图三接口及 `/admin/exports/no-code`；**删除**认领、改派、看板、记录和批次 DTO 中所有房间颜色/地图字段 |

---

## 1. 统一约定

### 1.1 统一响应体

成功与业务失败都返回 HTTP 状态码 + 统一 Envelope（飞书发送结果除外，见 9.4）：

```json
{
  "code": 0,
  "message": "success",
  "data": { }
}
```

- `code`：业务码，0 成功，非 0 与 HTTP 状态码对齐（如 4090 对应 409）；
- `message`：中文提示文案，前端可直接展示；
- `data`：业务数据；列表/分页/无数据分别按下面统一形态。

### 1.2 时间与 ID 口径（全文档统一）

- 日期时间：**固定为字符串 `YYYY-MM-DD HH:mm:ss`**（北京时间，服务器 TZ=Asia/Shanghai）；
- 日期：`YYYY-MM-DD`；
- ID：BIGINT 在 JSON 中**以数字表达**（一期记录数万级以内，最大 record_id 远低于 JS 安全整数 2^53）；
- 照片字段：数据库存相对路径，但 Record DTO 统一以内部 URL（`/uploads/...`）给前端，即 `tag_photo_url`、`tag_thumb_url` 等；
- 照片 URL 不鉴权（内网），Nginx 关闭目录列举（architecture 第 12 节）。

### 1.3 枚举值（全文档统一，严格同 PRD 9.1~9.9）

| 字段 | 取值 |
|---|---|
| batch_type | `full_zone` / `daily` |
| batch_status | `open` / `closed` |
| room_type | `live_room` / `storage` / `other` |
| claim_type | `zone` / `self` |
| claim_status | `active` / `reassigned` / `released` |
| photographer_role | `tech` / `store_manager` |
| code_type | `barcode` / `qrcode` / `ocr` / `manual` / `none` |
| confidence | `high` / `medium` / `manual` |
| status（设备记录） | `normal` / `no_code` / `duplicate_code` / `uncertain`（**无 damaged**） |
| branch | `green` / `yellow` / `orange` |
| room_state（看板） | `unclaimed` / `claimed` / `submitted` / `submitted_recheck` |
| dup_handle_status（v0.3 新增，F-23，PRD 9.9） | `pending`（待处理，默认）/ `relabeled`（已贴新码）/ `resolved`（已处理）；仅 `pending` 进待办 |
| todo_type（v0.3 新增，F-21；仅查询参数，非库存枚举） | `uncertain` / `duplicate_code` / `no_code` / `damaged` / `recheck` / `unsubmitted` |

### 1.4 分页

请求参数（query）：`page`（从 1 开始，默认 1）、`page_size`（默认 20，最大 100）。

响应统一包装：

```json
{
  "code": 0,
  "message": "success",
  "data": { "page": 1, "page_size": 20, "total": 84, "items": [] }
}
```

### 1.5 multipart 与照片

- 所有上传走 `multipart/form-data`；
- 单张照片 ≤12MB（Nginx `client_max_body_size 12m`）；前端 compressorjs 压缩后通常 1~3MB；
- 支持 jpg/jpeg/png；不支持的格式返回 415；
- 店长上传不传 batch_id（后端懒创建当天 daily 批次并返回）；
- **主机照片（v0.4）**：同一套 multipart、12MB 与 jpg/jpeg/png 校验；字段名 `file`，一次一张。仅校验完整条码框与序列号区域，不做资产识别、不生成资产编码；原图与缩略图存独立 `uploads/hosts/` 目录。

### 1.6 后台鉴权

- 登录态为 HttpOnly Cookie：`admin_token`；
- `/api/v1/admin/**`（除 `/admin/auth/login`）无/错 token → 401 4010；
- 共享编辑接口（如 `PUT /records/{id}`）根据是否带有效 admin cookie 走不同权限分支（见 8.6、8.8）。

### 1.7 橙分支重拍计数

`retry_count` 为**前端本地状态**（橙分支不建记录，architecture 7.1）；手动建记录时由前端作为表单字段传入。

---

## 2. 统一错误码表

| HTTP | code | 含义 | message 示例 | 前端处理 |
|---|---|---|---|---|
| 200 | 0 | 成功 | success | 正常渲染 |
| 400 | 4000 | 请求参数校验失败（Pydantic 422 统一转 4000）；也用于无码查轨迹、催办缺参、主机照片完整性校验失败等 | 主机照片不完整，请完整拍摄条形码和序列号区域后重拍 | 表单内联提示，不弹窗；主机校验失败不建记录，提示重拍 |
| 400 | 4001 | 提交时存在未处理项，需要二次确认 | 还有 2 项未处理，确认提交？ | 弹 F-11 弹窗，选"仍要提交"后带 force=true 重试 |
| 401 | 4010 | 后台未登录 / token 过期 / token 无效 | 登录已过期，请重新输入口令 | 跳转后台登录页 |
| 401 | 4011 | 后台口令错误 | 口令错误，请重试 | 登录页报错 |
| 403 | 4030 | 业务权限不足：未认领房间拍照/提交、非本人当天记录、隔天 H5 操作 | 该房间不是你认领的，无法拍照 | 提示并阻止；隔天提示走 PC 补录 |
| 404 | 4040 | 资源不存在（房间/记录/批次） | 记录不存在或已删除 | 返回列表并刷新 |
| 409 | 4090 | 同批次同房间同编号硬拦截 | 该设备已拍过 | 弹硬拦截弹窗，展示 data 中已拍记录 |
| 409 | 4091 | 房间并发认领冲突 | 该房间已被 张三 认领 | 认领页置灰并刷新列表 |
| 409 | 4092 | 房间名称全局重复 | 房间名称已存在，请加区分 | 名称字段报错 |
| 409 | 4093 | 房间有记录（或认领历史）不能物理删除（v0.3.1 增强） | 该房间已有清点记录或认领，无法直接删除 | 弹"删除范围"确认（data 含 record_count/claim_count/batch_count/current_batch），由管理员选择 `scope=current_batch`（带 batch_id）或 `all_history`，force=1 重试（5.7）；不强制则可改用停用 |
| 409 | 4094 | 记录当前状态不允许该操作（如已提交非本人/非当天、非 uncertain 不能确认、对非 duplicate_code 记录做重复处理） | 该记录已提交，H5 不可修改 | 提示走 PC 补录 |
| 409 | 4095 | **批次非空**：存在有效设备记录、有效房间认领或主机照片，未带 force=1 不允许删除 | 该批次有设备记录、房间认领或主机照片，无法直接删除 | 展示 `data.device_count`/`data.claim_count`/`data.host_photo_count`；确认后以 `force=1` 重试（4.7） |
| 409 | 4096 | **同日期同类型批次已存在（v0.3，F-02，AT-80~AT-82）** | 该日期的集中盘点批次已存在 | 提示已存在；`data` 即**完整 Batch DTO**（含 `batch_id`/`batch_name`，与 4.5 一致，勿只返回三字段），前端取 `data.batch_name` 展示、`data.batch_id` 跳转该批次；一键/懒创建入口不重复创建 |
| 423 | 4230 | 批次已结束（closed）；手动新增设备、编辑补全、普通识别上传与主机照片上传均被拒绝 | 当天批次已结束，为只读状态 | 隐藏所有写操作入口；重复编码处理仍按既有管理规则执行 |
| 413 | 4130 | 照片超过 12MB | 照片过大，请压缩后重传 | 失败卡片重试 |
| 415 | 4150 | 不支持的图片格式 | 仅支持 jpg/png 照片 | 失败卡片提示 |
| 503 | 5030 | 识别引擎初始化/预热中 | 识别服务启动中，请稍候重试 | 识别卡片可重试 |
| 504 | 5040 | 识别超时（>30s） | 识别超时，请重试 | 失败卡片显示重试（Q-20） |
| 500 | 5000 | 服务器内部错误 | 服务繁忙，请稍后重试 | 失败卡片/全局 toast，不白屏 |

> 飞书发送失败**不是 HTTP 错误**：发送接口始终 200，逐条在 results 里标记 success=false（见 9.4），复制功能不受影响。

---

## 3. 数据传输对象（DTO，冻结）

### 3.1 Room DTO

```json
{
  "room_id": 88,
  "room_name": "7208",
  "room_no": "7208",
  "room_type": "live_room",
  "floor": 72,
  "owner_store_manager": null,
  "enabled": 1,
  "remark": null,
  "created_at": "2026-10-18 09:00:00",
  "updated_at": "2026-10-18 09:00:00"
}
```

### 3.2 Claim DTO

```json
{
  "claim_id": 101,
  "batch_id": 1,
  "room_id": 88,
  "claim_type": "zone",
  "claimer_name": "张三",
  "status": "active",
  "claimed_at": "2026-10-18 09:10:00",
  "reassigned_to_name": null,
  "reassigned_by_name": null,
  "reassigned_at": null
}
```

### 3.3 DeviceRecord DTO（设备记录，对齐 PRD 8.1）

```json
{
  "record_id": 102456,
  "batch_id": 1,
  "batch_type": "full_zone",
  "room_id": 88,
  "room_name": "7208",
  "room_name_snapshot": null,
  "room_no": "7208",
  "room_type": "live_room",
  "floor": 72,
  "claim_type": "zone",
  "photographer_role": "tech",
  "photographer_name": "张三",
  "asset_no": "2091071463",
  "asset_type": "采集卡",
  "asset_name": "圆刚 GC553-g2 采集卡",
  "brand": "圆刚",
  "sku": "GC553-g2",
  "code_type": "barcode",
  "confidence": "high",
  "status": "normal",
  "is_damaged": 0,
  "need_recheck": 0,
  "tag_photo_url": "/uploads/20261018/88/102456_8f3c.jpg",
  "tag_thumb_url": "/uploads/20261018/88/102456_8f3c_thumb.jpg",
  "damage_photo_urls": [],
  "damage_thumb_urls": [],
  "damage_desc": null,
  "duplicate_ref_room": null,
  "duplicate_ref_record_id": null,
  "dup_handle_status": "pending",
  "dup_handle_remark": null,
  "dup_handle_by_name": null,
  "dup_handle_at": null,
  "ocr_raw_text": "2091071463",
  "retry_count": 0,
  "is_deleted": 0,
  "shot_at": "2026-10-18 10:23:45",
  "submitted_at": null,
  "created_at": "2026-10-18 10:23:46",
  "updated_at": "2026-10-18 10:23:46"
}
```

说明：

- `room_name` 为后端实时关联的当前房间名（未提交记录用它显示）；`room_name_snapshot` 在提交后非空，历史以快照为准；
- 软删除记录默认不出现在任何 H5 列表，仅后台记录总览可按 `include_deleted=1` 查；
- 数据库内字段为 `tag_photo_path` 等，DTO 以 `_url` 呈现，映射由后端完成；
- **v0.3 新增（F-23，PRD 8.1/9.9）**：`dup_handle_status` / `dup_handle_remark` / `dup_handle_by_name` / `dup_handle_at` 四个字段为重复编码处理闭环字段，非 `duplicate_code` 记录统一为 `pending`（默认值，不表达待办含义）；仅 `duplicate_code + pending` 进待办，`relabeled`/`resolved` 默认不进待办。

### 3.4 RecognitionPayload（识别部分，对齐 architecture 3.6）

```json
{
  "asset_no": "2091071463",
  "code_type": "barcode",
  "confidence": "high",
  "asset_type": "",
  "asset_name": "",
  "brand": "",
  "sku": "",
  "ocr_raw_text": "",
  "branch": "green",
  "suspect_positions": []
}
```

- 先用 ZXing-C++ 扫描原图；原图未得到有效结果时，才使用旋转、缩放、灰度/二值化、条码 ROI 等真实预处理变体重试并投票，禁止同参数伪重试。
- 变体结果一致且证据充分 → green；不同变体得到有效但冲突的编码 → yellow，复用 confirm；条码不可读才进入 OCR。
- OCR 仅处理条码下方 ROI 或无坐标时的局部候选区，只接受 `(?<!\d)\d{10}(?!\d)`；不提取名称、品牌、SKU。单个高置信十位结果可 green，冲突或低置信结果 yellow，无有效结果 orange。
- `asset_type` / `asset_name` / `brand` / `sku` 仅为兼容旧 DTO 保留，识别接口固定返回空字符串；`ocr_raw_text` 只包含有助于人工确认的数字候选，不包含整图文本。

### 3.5 DuplicateInfo（重复校验附加信息）

```json
{
  "level": "same_room",
  "ref_record_id": 102301,
  "ref_room_id": 88,
  "ref_room_name": "7208",
  "ref_batch_id": 1,
  "ref_batch_date": "2026-10-18",
  "ref_photographer_name": "张三",
  "ref_shot_at": "2026-10-18 10:00:00",
  "ref_thumb_url": "/uploads/20261018/88/102301_aaaa_thumb.jpg"
}
```

`level` 取值：`same_room`（硬拦截）、`cross_room`（同批次跨房间，记 duplicate_code）、`cross_batch`（跨批次仅提示）。

### 3.6 HostPhoto DTO（v0.4 新增）

独立主机照片只关联批次与房间，不包含 `asset_no`，也不进入 `device_record`：

```json
{
  "host_photo_id": 501,
  "batch_id": 12,
  "room_id": 88,
  "photographer_role": "tech",
  "photographer_name": "张三",
  "photo_url": "/uploads/hosts/20261116/88/501_8f3c.jpg",
  "thumb_url": "/uploads/hosts/20261116/88/501_8f3c_thumb.jpg",
  "shot_at": "2026-11-16 10:23:45"
}
```

上传前仅校验完整条码框、图像清晰度与独立序列号区域；条码解码内容立即丢弃，不作为资产编码保存或返回。

### 3.7 Batch DTO（v0.4 修订）

```json
{
  "batch_id": 12,
  "batch_type": "full_zone",
  "batch_name": "2026-11-16 集中盘点",
  "batch_date": "2026-11-16",
  "status": "open",
  "created_by_name": "刘队长",
  "closed_by_name": null,
  "closed_at": null,
  "created_at": "2026-11-16 09:00:00",
  "is_deleted": 0
}
```

- `is_deleted` 仅后台管理接口可能返回；所有列表、看板与 H5 查询默认只返回 `is_deleted=0`，软删批次对前端表现为不存在（4040）；
- `deleted_at` 不进 DTO；历史地图字段已在 v0.4 数据库迁移中删除，不再序列化。

---

## 4. 批次接口（F-02）

### 4.1 查询当前批次

`GET /api/v1/batches/current?batch_type=full_zone`

- 不传 batch_type 默认 full_zone；
- daily 为懒创建，当天还没有店长提交时 data 为 null（不是错误）；
- 当天不存在 full_zone 批次 → `200 {code:0, data:null}`，前端显示"创建今日批次"。

响应 data（批次对象，字段同 3.7 Batch DTO）：

```json
{
  "batch_id": 1,
  "batch_type": "full_zone",
  "batch_name": "2026-10-18 集中盘点",
  "batch_date": "2026-10-18",
  "status": "open",
  "created_by_name": "刘队长",
  "closed_by_name": null,
  "created_at": "2026-10-18 09:00:00",
  "closed_at": null,
  "is_deleted": 0
}
```

> 所有批次对象统一返回 `is_deleted`；软删批次在任何查询中默认不出现（命中其 id 时返回 4040）。

### 4.2 一键创建当天集中盘点批次（幂等）

`POST /api/v1/batches/full-zone/today`

请求体：`{ "created_by_name": "张三" }`

响应 data：批次对象（同 4.1）。并发/重复点击：服务端按"同日期同类型有效批次唯一"校验返回已存在批次，不报错、不建第二个；v0.3 起该校验与 4.5 自主创建、店长 daily 懒创建**共用同一套 `get_active_by_date_type` 校验**（唯一约束改为含 `active_key` 的生成列，见 database.md 0003）。

### 4.3 结束批次【admin】

`POST /api/v1/admin/batches/{batch_id}/close`

请求体：`{ "closed_by_name": "刘队长" }`

- 已结束再调用 → 200 返回原批次（幂等）；
- 结束后任何盘点写操作（认领/上传/编辑/提交/手动新增）→ 423 4230；

### 4.4 历史批次列表

`GET /api/v1/batches?batch_type=full_zone&page=1&page_size=20`

分页返回批次 items（Batch DTO），按 batch_date 倒序。H5 只读、PC 可切换批次看板/导出（F-02、F-12）。**v0.3 起默认只返回 `is_deleted=0` 的批次**（repository 层统一过滤，见 architecture.md），不提供"查看已删除批次"参数。

### 4.5 自主创建批次【admin】（v0.3 新增，F-02，场景 34/AT-77~AT-82）

`POST /api/v1/admin/batches`

PC 批次管理页"新建批次"，支持任意日期（预建未来、补建过去）。

请求体（application/json）：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_type | string | 是 | `full_zone` / `daily` |
| batch_date | string | 是 | `YYYY-MM-DD`，默认当天、允许任意日期 |
| batch_name | string | 否 | 缺省按类型生成：full_zone→`YYYY-MM-DD 集中盘点`，daily→`YYYY-MM-DD 店长自查`；可手动改 |
| created_by_name | string | 否 | 操作人；不传取后台默认"管理员"（与 4.2 一致） |

规则：

- 同日期同类型**有效**批次已存在 → **409 4096**，`data` 为已存在的 Batch DTO（AT-80），前端提示"该日期的 XX 批次已存在"并可跳转；
- 与 4.2 一键、店长 daily 懒创建完全幂等（AT-81、AT-82）：任一入口先建，其余入口只返回已有批次；
- 软删批次（`is_deleted=1`）不占用"日期+类型"（active_key 为 NULL，见 database.md 0003），**删除后可重建**（AT-89）；
- 批次以 `open` 创建；字段缺失/日期非法 → 4000；

响应：`200 {code:0, data: <Batch DTO>}`。

### 4.6 重新打开批次【admin】（v0.3 新增，F-02，场景 33/AT-83~AT-85）

`POST /api/v1/admin/batches/{batch_id}/reopen`

请求体：可空（一期不记重开人/重开时间，回退不留痕）。

- `closed → open`：`status=open`，清空 `closed_by_name`、`closed_at`（AT-83）；
- 重开后该批次恢复认领、拍照、提交、编辑（AT-84）；
- 已是 open 再调用 → 200 返回原批次（幂等，AT-85）；
- 批次已被软删（`is_deleted=1`）→ 4040；不存在 → 4040。

响应：`200 {code:0, data: <Batch DTO>}`。

### 4.7 删除批次【admin】（v0.3 新增，F-02，场景 34/35/AT-86~AT-89）

`DELETE /api/v1/admin/batches/{batch_id}?force=0|1`

查询参数：

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| force | int | 否 | 默认 0；`force=1` 表示确认级联删除 |

空批次判定（**有效口径**）：该批次下有效设备记录数、有效认领数、主机照片数均为 0。

- **边界（历史软删行）**：若有效计数为 0 但仍存在历史软删记录或非 active 认领，因 FK RESTRICT 无法物理删除，按 force=1 软删分支处理。
- **空批次**：物理删除 stocktake 行；历史地图列与文件已在 v0.4 统一清理，不属于删除接口职责。
- **非空且 force ≠ 1**：**409 4095**（AT-87），响应：

```json
{
  "code": 4095,
  "message": "该批次含 32 个有效设备、4 个认领、2 张主机照片，无法直接删除",
  "data": { "batch_id": 12, "device_count": 32, "claim_count": 4, "host_photo_count": 2, "message": "该批次含 32 个有效设备、4 个认领、2 张主机照片，无法直接删除" }
}
```

- **非空且 force = 1**：**同一事务内级联软删**（AT-88，可恢复）：
  1. `stocktake`：`is_deleted=1`、`deleted_at=now`；
  2. 该批全部有效 `device_record`：`is_deleted=1`、`deleted_at=now`（微秒精度）、`deleted_by_name=操作者`（`dedup_key` 生成列由固定常量 `1970-01-01` 变为各自唯一的删除时间戳，释放同房同编号唯一约束；见 database.md 第 5 节）；
  3. 该批全部 active `room_claim`：`status='released'`（`active_key` 生成列自动置 NULL，释放房间认领占用；不写改派字段）；
  4. 该批主机照片记录物理删除，事务提交后删除对应原图与缩略图；
  任一步失败整体回滚。
- 删除后：批次列表、看板、H5 批次/认领/看板、待办、台账、导出均不再出现该批次及其记录/认领；恢复由管理员直接操作数据库（一期不做恢复 UI，PRD 8.2）；
- 删除后同日期同类型可重新创建（AT-89，原理见 database.md 0003 active_key）；
- 不存在/已软删批次 → 4040；一期不提供批量删除（PRD 不做清单第 14 项）。

响应（成功，两种模式）：

```json
{
  "code": 0,
  "message": "success",
  "data": { "batch_id": 12, "deleted": true, "mode": "hard", "device_count": 0, "claim_count": 0 }
}
```

`mode`：`hard`（空批次物理删除）/ `soft`（级联软删）。

### 4.8 / 4.9 / 4.11 批次地图接口【v0.4 已废弃】

以下历史接口不再注册，调用返回 404，不得继续用于新客户端：

- `POST /api/v1/admin/batches/{batch_id}/maps`
- `DELETE /api/v1/admin/batches/{batch_id}/maps/{map_id}`
- `GET /api/v1/batches/{batch_id}/maps`

旧 `stocktake.batch_maps` 列由 Alembic 0005 删除，历史图片在备份后清理；结构可通过 downgrade 恢复，业务数据恢复依赖备份。

### 4.10 批次详情【H5 可读，不 require_admin】

`GET /api/v1/batches/{batch_id}`

- 返回 Batch DTO，不包含任何地图字段；`is_deleted=1` 或不存在 → 4040。

> 4096 错误 `data` 必须是完整 Batch DTO（含 `batch_name`），不得只返回 `{batch_id,batch_type,batch_date}`。
>
> **分页上限（统一约定）**：所有 `page/page_size` 分页接口，`page_size` 取值范围 `1~100`，超过 100 由 FastAPI 校验拒绝（400）。

---

## 5. 房间接口（F-03 / F-04 / F-17）

### 5.1 H5 启用房间列表（含认领/店长归属状态）

- 技术人员勾选页：`GET /api/v1/rooms/enabled?batch_id=1`
- 店长选房页：`GET /api/v1/rooms/enabled?owner_name=李四`（不传 batch_id）

响应 data：

```json
{
  "items": [
    {
      "room_id": 88,
      "room_name": "7208",
      "room_no": "7208",
      "room_type": "live_room",
      "floor": 72,
      "claimed_by_name": "张三",
      "claimed_by_me": false,
          "owner_is_me": false
    }
  ]
}
```

- 只返回 enabled=1 的房间；按楼层分组由前端处理；
- 技术视图：未认领 claimed_by_name=null；已认领返回姓名与颜色，前端置灰；
- 店长视图：owner_is_me=true 标记其长期负责房间。

### 5.2 后台房间列表（筛选+搜索）【admin】

`GET /api/v1/admin/rooms?room_type=live_room&floor=72&enabled=1&keyword=15&page=1&page_size=20`

```json
{
  "page": 1, "page_size": 20, "total": 84,
  "items": [
    {
      "room_id": 88, "room_name": "7208", "room_no": "7208",
      "room_type": "live_room", "floor": 72,
      "owner_store_manager": null, "enabled": 1, "remark": null,
      "has_records": false,
      "updated_at": "2026-10-18 09:00:00"
    }
  ]
}
```

各筛选条件可任意组合；keyword 为 room_name 包含搜索；`has_records` 决定前端"删除"按钮是否置灰。

### 5.3 房间详情【admin】

`GET /api/v1/admin/rooms/{room_id}` → Room DTO。

### 5.4 新增房间【admin】

`POST /api/v1/admin/rooms`

```json
{
  "room_name": "演示库房",
  "room_no": null,
  "room_type": "storage",
  "floor": 72,
  "owner_store_manager": null,
  "remark": "直播设备总库"
}
```

校验：room_name 必填且全局唯一（违例 409 4092）；room_type 必选；floor 可空。返回 Room DTO（F-17）。

### 5.5 编辑房间【admin】

`PUT /api/v1/admin/rooms/{room_id}`，请求体同新增（全量更新，前端必须带全表单）。

- room_name 改成重名 → 4092；
- 改名不影响已提交记录快照（PRD 场景 30）。

### 5.6 启用/停用房间【admin】

单个：`POST /api/v1/admin/rooms/{room_id}/enabled`，请求体 `{ "enabled": 0 }`。

批量停用跳号：`POST /api/v1/admin/rooms/batch-disable`，请求体 `{ "room_ids": [92, 95, 99] }`（F-17、Q-01）。

停用后历史记录/看板/导出不受影响。

### 5.7 删除房间（物理删除 / 强制级联软删）【admin】（v0.3.1 增强，F-17 增补）

`DELETE /api/v1/admin/rooms/{room_id}?force=0|1&scope=current_batch|all_history&batch_id=`

> 背景：一期仅允许删除从未使用的房间，有记录/认领一律 4093。v0.3.1 起，管理员在二次确认后可**强制级联软删**，并由**管理员本人选择删除范围**（仅当前批次 / 全部历史）；删除均为软删可恢复（库内恢复，不做 UI 恢复）。日常"该房间不再参与清点"仍优先使用 5.6 停用。

**规则：**

1. **从未使用的房间**（不存在任何记录行含软删、不存在任何认领行）：与 force 无关，**物理删除**（`mode=hard`），前端二次确认。
2. **存在有效记录或认领历史、且 force≠1**：返回 **409 4093**，`data` 含影响面，供前端弹"删除范围"确认：

```json
{
  "code": 4093,
  "message": "该房间已有清点记录或认领，无法直接删除",
  "data": {
    "room_id": 7208,
    "room_name": "7208 直播间",
    "record_count": 12,
    "claim_count": 1,
    "batch_count": 2,
    "current_batch": { "batch_id": 7, "batch_name": "2026-10-24 集中盘点", "record_count": 10, "claim_count": 1 }
  }
}
```

- `record_count`：该房间**有效**设备记录数（跨所有批次）；`claim_count`：active 认领数；`batch_count`：有效记录覆盖的批次数；
- `current_batch`：缺省按当天 full_zone 计算的当前批次影响面（无当天批次时为 null），用于"仅当前批次"的默认 batch_id。

3. **force=1 强制级联软删（同一事务，失败整体回滚）**：

   - **`scope=current_batch`（仅当前批次，需带 `batch_id`）**：
     - 软删该房间在 `batch_id` 下的有效 device_record（`is_deleted=1`、`deleted_at` 微秒、`deleted_by_name=操作者`）；
     - 释放该房间在该批次的 active room_claim（`status=released`，写释放人/时间）；
     - **房间本身保持 enabled、不软删**（其他批次与未来批次仍可用）；
     - 响应：`{ "mode": "current_batch", "room_id": 7208, "batch_id": 7, "deleted_record_count": 10, "released_claim_count": 1 }`；
     - 该房间在该批次无有效记录/认领时返回 `mode=noop`（计数为 0，不报错）；`batch_id` 缺失 → **4000**；批次不存在/软删 → **4040**。

   - **`scope=all_history`（全部历史）**：
     - 软删该房间**全部**有效 device_record（跨批次）、释放**全部** active room_claim；
     - 将 room 软删（`is_deleted=1`、`deleted_at`；生成列 `active_key` 置 NULL，释放 `uk_room_name`，删除后允许重建同名房间）；
     - 响应：`{ "mode": "all_history", "room_id": 7208, "deleted_record_count": 12, "released_claim_count": 1, "room_deleted": true }`。

4. **删除后的可见性（repository 层统一过滤）**：
   - `all_history` 软删房间不出现在任何房间列表/下拉/详情/看板/H5（默认过滤 `is_deleted=0`，命中其 id 返 4040）；
   - 被软删记录不进看板/房间详情/待办/台账/历史轨迹/计数；
   - 照片/标签文件一期保留（同批次软删口径，不做物理文件清理）。
5. `scope` 取值非法（非 current_batch/all_history）→ **4000**；force=1 但未带 scope → **4000**。

**前端处理（4093 新增，区别于旧"置灰"）**：

- 删除非空房间时弹"删除范围"对话框，展示 `record_count / claim_count / batch_count`；
- 两个选项：**仅当前批次**（默认，带 `current_batch.batch_id`，危险度低）/ **全部历史**（红字警示，将永久从台账中移除该房间）；
- 确认后以 `force=1` 加 `scope`/`batch_id` 重试；取消则不动作。
- 空房间走普通二次确认（hard）。

> 与 4.7 批次强删一致：本接口仅软删，不做物理数据/文件删除；一期不提供 UI 恢复入口。

---

## 6. 认领接口（F-03 / F-13）

### 6.1 提交认领（含追加认领，同一接口）

`POST /api/v1/claims`

```json
{
  "batch_id": 1,
  "claimer_name": "李四",
  "room_ids": [88, 89, 90]
}
```

- 直接勾选房间认领，不再选择颜色；追加认领继续调本接口；
- 同一房间已被**本人** active 认领 → 幂等跳过，视为成功；
- 已被他人 active 认领 → 该房间进 conflicts；
- 部分成功（HTTP 200）响应：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "claimed": [ { "room_id": 89, "room_name": "7209" } ],
    "conflicts": [ { "room_id": 88, "room_name": "7208", "claimer_name": "张三" } ]
  }
}
```

- 全部冲突（含并发后到）→ **409 4091**，data 结构同上（claimed 为空）；并发正确性由 `uk_claim_active` 唯一索引兜底。

### 6.2 查询我的房间

`GET /api/v1/claims/mine?batch_id=1&claimer_name=李四`

```json
{
  "items": [
    {
      "claim_id": 102, "room_id": 89, "room_name": "7209",
      "room_no": "7209", "room_type": "live_room", "floor": 72,
      "status": "active", "claimed_at": "2026-10-18 09:20:00",
      "room_state": "claimed",
      "total_count": 0, "uncertain_count": 0, "no_code_count": 0,
      "damaged_count": 0, "duplicate_count": 0, "recheck_count": 0,
      "submitted_at": null
    }
  ]
}
```

计数口径同看板（10.1）；未认领房间不返回，H5 不可进入拍照。

### 6.3 房间改派【admin，F-13】

`POST /api/v1/admin/claims/reassign`

```json
{
  "batch_id": 1,
  "room_id": 88,
  "new_claimer_name": "王五",
  "operator_name": "刘队长"
}
```

同一事务：旧 active 行置 reassigned，插入新 active 行。已拍记录不丢、拍照人不变，返回新 Claim DTO；不再接收或处理颜色字段。

### 6.4 上传主机专用照片（v0.4 新增）

`POST /api/v1/host-photos/upload`（multipart）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_id | int | 技术人员必填 | 店长不传时懒创建当天 daily 批次 |
| room_id | int | 是 | 已启用房间 |
| photographer_role | string | 是 | `tech` / `store_manager` |
| photographer_name | string | 是 | 拍摄人，权限校验沿用普通房间拍照规则 |
| file | file | 是 | 单张 jpg/jpeg/png，≤12MB |

- 可以直接拍整机。服务校验图片尺寸与可读性，保留上传图片分辨率，按 EXIF 校正方向并另存预览图。
- 不调用资产识别流水线，不生成资产编码或 `device_record`；成功返回 HostPhoto DTO。
- 原图和缩略图保存到独立 `uploads/hosts/{batch_date}/{room_id}/`，记录写 `host_photo` 表。
- 批次关闭返回 4230；未认领越权返回 4030；文件过大/格式不支持分别返回 4130/4150。

---

## 7. 店长房间接口（F-04）

### 7.1 查询店长长期负责房间

`GET /api/v1/manager-rooms?store_manager_name=李四`

```json
{
  "items": [ { "room_id": 120, "room_name": "7101", "room_type": "live_room", "floor": 71 } ]
}
```

按 `room.owner_store_manager=姓名 AND enabled=1` 精确匹配（同名不处理，Q-22）。

### 7.2 保存店长负责房间（全量覆盖）

`PUT /api/v1/manager-rooms`

```json
{ "store_manager_name": "李四", "room_ids": [120, 121] }
```

- 选中房间置 owner_store_manager=该姓名；不在 room_ids 内但原 owner 为该姓名的房间置空；
- 目标房间原登记在其他店长名下时返回覆盖提示：

```json
{
  "code": 0,
  "data": {
    "saved_room_ids": [120, 121],
    "overwritten": [ { "room_id": 121, "room_name": "7102", "from_name": "赵六" } ]
  }
}
```

### 7.3 店长记录的批次归属

店长所有记录自动归入当天 daily 批次（后端懒创建，architecture 第 9 节）；前端不传 batch_id、不传颜色。

---

## 8. 识别与记录接口（F-05~F-09）

### 8.1 上传识别（绿/黄/橙总入口）

`POST /api/v1/recognition/upload`（multipart/form-data）

| 字段 | 必填 | 说明 |
|---|---|---|
| file | 是 | 照片（前端压缩后） |
| room_id | 是 | 当前房间 |
| batch_id | 技术必填 | 店长不传（懒创建 daily） |
| photographer_role | 是 | tech / store_manager |
| photographer_name | 是 | 拍照人姓名 |

业务校验：批次 closed → 4230；技术人员未 active 认领该房间或认领人不符 → 4030；格式/大小 → 4150/4130；引擎预热中 → 5030；超时 → 5040。

**① 绿分支（含跨房间异常、跨批次提示），200：**

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "branch": "green",
    "recognition": { "/* 见 3.4 */": "" },
    "record": { "/* DeviceRecord DTO，normal 或 duplicate_code */": "" },
    "duplicate": null,
    "cross_batch_warning": false
  }
}
```

同批次跨房间：200，`record.status=duplicate_code`、`duplicate.level=cross_room`、ref_room_name 等齐全（前端轻提示"记为异常"）；跨批次：200，`record.status=normal`、`cross_batch_warning=true`、`duplicate.level=cross_batch`（仅弱提示，不产生 duplicate_code）。

**② 黄分支，200：**

```json
{
  "code": 0,
  "data": {
    "branch": "yellow",
    "recognition": {
      "asset_no": "20240?1463", "code_type": "ocr", "confidence": "medium",
      "asset_type": "", "asset_name": "", "brand": "", "sku": "",
      "ocr_raw_text": "...", "branch": "yellow", "suspect_positions": [5]
    },
    "record": { "/* 已创建的 uncertain 草稿 DeviceRecord DTO */": "" },
    "duplicate": null,
    "cross_batch_warning": false
  }
}
```

**③ 橙分支，200：**

```json
{
  "code": 0,
  "data": {
    "branch": "orange",
    "recognition": {
      "asset_no": "", "code_type": null, "confidence": null,
      "asset_type": "", "asset_name": "", "brand": "", "sku": "",
      "ocr_raw_text": "", "branch": "orange", "suspect_positions": []
    },
    "record": null,
    "duplicate": null,
    "cross_batch_warning": false
  }
}
```

橙分支不建记录、不留文件（architecture 5.3）；前端引导重拍并本地计数，第 3 次后开放手动输入与转灰。

**④ 同房间硬拦截，409：**

```json
{
  "code": 4090,
  "message": "该设备在本房间已拍过",
  "data": {
    "level": "same_room",
    "existing": {
      "record_id": 102301,
      "asset_no": "2091071463",
      "tag_thumb_url": "/uploads/20261018/88/102301_aaaa_thumb.jpg",
      "photographer_name": "张三",
      "shot_at": "2026-10-18 10:00:00",
      "status": "normal"
    }
  }
}
```

### 8.2 橙分支手动输入编号建记录

`POST /api/v1/records/manual`（multipart）

| 字段 | 必填 | 说明 |
|---|---|---|
| file | 是 | 最后一张标签照片（重拍后的留底照片），作为 tag_photo，**必填** |
| room_id / photographer_role / photographer_name | 是 | 同 8.1 |
| batch_id | 技术必填 | 店长不传 |
| asset_no | 是 | 手动输入；自动 trim（含全角空格），不转大小写、不做格式硬拦截 |
| retry_count | 是 | 前端重拍计数（服务端仅记录、不做门槛校验）。**v0.3.1 起前端门槛由 3 次降为 1 次**：重拍 1 次仍失败即开放手动输入（见下"门槛决议"） |
| asset_type / asset_name / brand / sku | 否 | 用户顺手填写 |

> **门槛决议（v0.3.1，覆盖 PRD v0.3 第 425 条"重拍 3 次"）**：现场存在"肉眼可清晰读编号、但 OCR 反复识别不出"的标签，3 次门槛拖慢清点。经项目负责人确认（2026-10-24），**橙分支重拍 1 次仍失败后即出现"手动输入编号"入口**（原 3 次）。不变项：仍必须保留标签照片（file 必填）、手动输入仍执行完整三级查重、落库 `code_type=manual/confidence=manual`；"无标签/残缺"灰分支入口始终可主动选择，但若设备实际有编号仍应走手动输入。该门槛为纯前端 H5 策略，后端 8.2 不做次数校验。

落库：`code_type=manual`、`confidence=manual`；执行完整三级查重（same_room→4090；cross_room→duplicate_code；cross_batch→warning）。返回结构同绿分支（8.1 上传响应），其中 `branch="green"`（手动输入视为用户已确认，直接按绿/重复卡展示；`code_type` 仍为 `manual` 以保留人工录入来源）。

### 8.3 无码登记（灰分支）

`POST /api/v1/records/no-code`（multipart）

| 字段 | 必填 | 说明 |
|---|---|---|
| file | 是 | 设备本身照片 1 张（Q-11） |
| room_id / photographer_role / photographer_name | 是 | 同 8.1 |
| batch_id | 技术必填 | 店长不传 |
| asset_type | 是 | 字典项名称；字典没有时后端自动沉淀为 user 项（F-16） |
| asset_name | 是 | 资产名称 |
| brand / sku | 否 |  |
| is_damaged | 否 | 传 1 时以下两项条件必填 |
| damage_desc | is_damaged=1 必填 | 损坏描述 |
| damage_files | is_damaged=1 必填 | 损坏照片 ≥1 张（同 multipart 多文件） |

落库：`status=no_code`、`code_type=none`、`confidence=manual`、`asset_no=null`。校验失败 4000（提示"请选择资产类型/请填写资产名称/请拍摄设备照片/损坏需上传照片并填写描述"）。返回 DeviceRecord DTO。

### 8.4 黄分支确认/修改

`POST /api/v1/records/{record_id}/confirm`

```json
{ "asset_no": "2091071463", "photographer_name": "李四" }
```

- 仅 `status=uncertain` 草稿可调，否则 4094；
- trim 后重新三级查重：same_room→4090（草稿保留 uncertain，用户可再改或软删除）；cross_room/cross_batch 同 8.1；
- 成功：status 置 normal/duplicate_code，`code_type=manual`、`confidence=manual`。
- **返回体为 8.1 上传响应的超集**（`{branch, recognition, record, duplicate, cross_batch_warning}`，其中 `branch="green"`、`record` 为确认后的 DeviceRecord DTO），以便前端确认后复用与上传一致的绿卡/重复卡/跨批次提示处理逻辑；仅需 record 字段的调用方忽略其余字段即可。

### 8.5 本房间记录列表（离场自查）

`GET /api/v1/rooms/{room_id}/records?batch_id=1`

- 店长不传 batch_id（后端解析当天 daily，无则返回空清单）；
- 仅返回 is_deleted=0；排序后端完成：uncertain/no_code/is_damaged=1 置顶，其余按 shot_at 倒序（F-09）；
- 顶部统计一并返回：

```json
{
  "data": {
    "room_id": 88, "batch_id": 1,
    "room_name": "7208", "room_type": "live_room",
    "total_count": 12,
    "uncertain_count": 1,
    "no_code_count": 1,
    "damaged_count": 2,
    "duplicate_count": 1,
    "recheck_count": 0,
    "submitted_at": null,
    "items": [ { "/* DeviceRecord DTO */": "" } ]
  }
}
```

N=total_count：有效记录条数（含无码/损坏/重复码/待补录，不含软删除，Q-30）。

### 8.6 编辑记录（点改编号/类型/名称，H5 与后台共用）

`PUT /api/v1/records/{record_id}`

```json
{
  "operator_name": "张三",
  "asset_no": "2091071463",
  "asset_type": "采集卡",
  "asset_name": "圆刚 GC553-g2 采集卡",
  "brand": "圆刚",
  "sku": "GC553-g2"
}
```

- 只传需要改的字段（后端按非 None 更新）；
- 改 asset_no → trim 后重新三级查重，可能 4090/duplicate_code/warning，落库 code_type=manual、confidence=manual；
- H5 权限：当天、本人（拍照人姓名一致）；否则 4030/4094；隔天 → 4094 提示走 PC；带有效 admin cookie 走 PC 补录分支（不受当天/本人限制，closed 批次仍 4230）。
- **v0.3 起 PC 后台统一改用 18.2 `PUT /admin/records/{id}`**：在本接口文本字段基础上扩展损坏标记/描述/损坏照片增删、标签/设备照片更换与补传（F-20，AT-103/104）；本 8.6 接口保持一期契约不变，继续供 H5 与后台的文本补录使用。

### 8.7 标记损坏 / 取消损坏

- `POST /api/v1/records/{record_id}/damage`（multipart）：`damage_desc`（必填）+ `files`（≥1）+ `operator_name` → is_damaged=1，status 枚举不变（正交）。
- `POST /api/v1/records/{record_id}/damage/cancel`（JSON `{ "operator_name": "张三" }`）→ is_damaged=0，清空 damage_desc 与损坏照片字段（磁盘文件由 storage service 同步删除）。

任何 status（normal/no_code/duplicate_code/uncertain）都可标记损坏。

### 8.8 软删除误拍

`DELETE /api/v1/records/{record_id}`，请求体 `{ "operator_name": "张三" }`

- H5：仅未提交（submitted_at=null）且本人当天可删，否则 4094/4030；
- 后台（admin cookie）：队长可删已提交记录；
- 落库：is_deleted=1、deleted_by_name、deleted_at（DATETIME(6)）；不物理删、不删照片（留痕）；
- 软删除后同编号可重新入账（唯一索引含 deleted_at，database.md 第 5 节）。

---

## 9. 提交与群消息接口（F-10 / F-11）

### 9.1 未处理项检查

`GET /api/v1/rooms/{room_id}/pending?batch_id=1&operator_name=张三`

```json
{
  "data": {
    "uncertain_count": 2,
    "no_code_incomplete_count": 0,
    "total_count": 12,
    "can_commit_without_force": false
  }
}
```

说明：服务端不存在"半条无码记录"（无码三必填保存时已校验），橙分支失败片仅在前端本地，由前端在弹窗中补充"识别失败 W"计数。

### 9.2 提交预览（纯生成，不改状态，可多房间）

`POST /api/v1/submit/preview`

```json
{
  "batch_id": 1,
  "room_ids": [88, 89],
  "photographer_role": "tech",
  "photographer_name": "张三"
}
```

```json
{
  "data": {
    "items": [
      {
        "room_id": 88, "room_name": "7208", "room_type": "live_room",
        "text": "7208 直播间设备 / 散热器无码 / 一损坏补光灯 / 编号10995631与7222重复",
        "stats": { "total": 12, "damaged": 1, "no_code": 1, "duplicate": 1 }
      },
      {
        "room_id": 89, "room_name": "7209", "room_type": "live_room",
        "text": "7209 直播间设备 / 无异常",
        "stats": { "total": 8, "damaged": 0, "no_code": 0, "duplicate": 0 }
      }
    ]
  }
}
```

店长（store_manager）返回第 4/5 类模板：`7208 直播间设备自查：共 N 台 / 损坏 X / 无码 X`；storage/other 不含"直播间"三字。模板与统计口径见 architecture 第 8 节。

### 9.3 房间提交（逐间，写状态）

`POST /api/v1/rooms/{room_id}/submit`

```json
{
  "batch_id": 1,
  "photographer_role": "tech",
  "photographer_name": "张三",
  "force": false
}
```

有未处理项且 force=false → **400 4001**：

```json
{
  "code": 4001,
  "message": "还有 2 项未处理：待确认 2 / 无码待补全 0 / 识别失败 0",
  "data": { "uncertain_count": 2, "no_code_incomplete_count": 0 }
}
```

权限：技术人员须为该房间 active 认领人；店长须为 owner_store_manager；不符 → 4030；批次 closed → 4230。

成功（force=true 或无未处理项）200：

```json
{
  "data": {
    "room_id": 88,
    "submitted_at": "2026-10-18 10:41:02",
    "recheck_count": 0,
    "message": {
      "room_id": 88, "room_name": "7208", "room_type": "live_room",
      "text": "7208 直播间设备 / 无异常",
      "stats": { "total": 8, "damaged": 0, "no_code": 0, "duplicate": 0 }
    }
  }
}
```

提交事务：本房间本批次有效记录统一回写 `submitted_at` 与 `room_name_snapshot`（当前 room_name）；force=true 时 status=uncertain 记录置 `need_recheck=1`（状态保持 uncertain，待当天 H5 或 PC 补录）。**提交不自动发群。**

**空房间行为**：本房间本批次没有任何有效记录（一台设备都没拍）时，提交返回 **4000**「该房间暂无可提交的设备记录」。依据现场决议"空房间不清点"——空房间不产生群消息、不落提交状态；该房间在看板保持 unclaimed（未清点），管理员据此判断哪些房间未覆盖，避免用一条"无异常"消息掩盖漏拍。

### 9.4 飞书发送（以用户确认后的最终文本为准）

`POST /api/v1/feishu/send`

```json
{
  "photographer_role": "tech",
  "items": [
    { "room_id": 88, "text": "7208 直播间设备 / 无异常（用户编辑后的最终文本）" },
    { "room_id": 89, "text": "7209 直播间设备 / 散热器无码" }
  ]
}
```

```json
{
  "data": {
    "results": [
      { "room_id": 88, "success": true, "feishu_code": 0, "error": null },
      { "room_id": 89, "success": false, "feishu_code": 19024, "error": "关键词不存在或签名错误" }
    ]
  }
}
```

- 按 role 路由：tech→技术群 Webhook；store_manager→店长群；默认不 @；
- 未配置对应 Webhook：该条 success=false、error="未配置技术群 Webhook"（前端本应隐藏按钮，此为兜底）；
- 加签（HMAC-SHA256 base64）与关键词兼容见 architecture 8.3；
- 始终 200，逐条结果；失败可重试，不影响提交与复制。

### 9.5 提交后再修改

提交后当天本人 H5 可继续修改（8.6），修改后重新 9.2 预览并再次 9.3 提交（刷新 submitted_at 与快照）；消息由用户重新复制/发送，系统不撤回、不自动重发（Q-12）。

---

## 10. 看板与待补录接口（F-11 / F-12 / F-13）

### 10.1 批次进度看板【admin】

`GET /api/v1/admin/dashboard?batch_id=1&room_type=&floor=&claimer_name=&keyword=`

- batch_id 缺省取当天 full_zone；传 daily 批次 id 时无认领维度，claimer_name 按记录拍照人聚合；
- **room_state 推导口径**（full_zone 综合 active 认领与记录；daily 无认领行，仅按该房间记录聚合）：
  - full_zone：无 active 认领 → `unclaimed`；有认领且存在 `submitted_at IS NULL` 的有效记录 → `claimed`；全部已提交且无 need_recheck → `submitted`；全部已提交但有 need_recheck=1 → `submitted_recheck`；
  - daily（店长自查）：无任何有效记录 → `unclaimed`；有有效记录但存在未提交 → `claimed`；全部提交 → `submitted`/`submitted_recheck`（口径同上）；
  - 空房间（无记录）在两类批次中都保持 `unclaimed`，与 9.3"空房间不清点"一致。
- 响应：

```json
{
  "data": {
    "batch_id": 1,
    "batch_type": "full_zone",
    "rows": [
      {
        "room_id": 88, "room_name": "7208", "room_no": "7208",
        "room_type": "live_room", "floor": 72,
        "claimer_name": "张三",
        "claim_status": "active",
        "room_state": "submitted_recheck",
        "device_count": 12,
        "uncertain_count": 0, "no_code_count": 1, "damaged_count": 2,
        "duplicate_count": 1, "recheck_count": 1,
        "submitted_at": "2026-10-18 10:41:02"
      }
    ],
    "owner_summary": [
      { "claimer_name": "张三", "claimed_rooms": 4, "submitted_rooms": 3 }
    ],
    "totals": {
      "rooms": 84, "claimed_rooms": 12, "submitted_rooms": 10,
      "devices": 160, "no_code": 5, "damaged": 7, "duplicate": 2, "recheck": 3
    }
  }
}
```

停用房间在历史看板中：只要该批次有认领或记录就显示（F-17 历史不受影响）；未提交/含待补录/含重复码高亮由前端渲染。

### 10.2 待补录筛选【admin】

`GET /api/v1/admin/records/recheck?batch_id=1&room_id=&page=1&page_size=20`

返回 need_recheck=1 或 status=uncertain 的记录分页（DeviceRecord DTO）；补录走 8.4/8.6，补录完整后 need_recheck 清 0。

### 10.3 后台记录总览（补录/删除入口）【admin】

`GET /api/v1/admin/records?batch_id=1&room_id=&status=&is_damaged=&photographer_name=&include_deleted=0&page=1&page_size=20`

默认不含软删除；删除走 8.8（admin cookie）。

---

## 11. 资产类型字典接口（F-16）

### 11.1 类型搜索列表

`GET /api/v1/asset-types?keyword=卡&enabled_only=1`

```json
{ "data": { "items": [ { "dict_id": 4, "type_name": "采集卡", "source": "preset", "enabled": 1 } ] } }
```

H5 下拉只取 enabled=1；后台管理传 enabled_only=0 查看全部（含停用/合并项）。

### 11.2 手填新增（也可由无码登记自动沉淀）

`POST /api/v1/asset-types`

```json
{ "type_name": "视频矩阵", "created_by_name": "赵六" }
```

- 同名且启用 → 200 返回既有项（幂等）；同名但停用 → 4000 提示该类型已停用、联系管理员；
- 无码登记遇到新类型时后端自动执行本逻辑（created_by_name 取拍照人）。

### 11.3 停用【admin】

`POST /api/v1/admin/asset-types/{dict_id}/disable` → enabled=0；下拉不再显示，历史记录不受影响。

### 11.4 合并【admin】

`POST /api/v1/admin/asset-types/merge`

```json
{ "source_ids": [12, 13], "target_id": 4, "operator_name": "刘队长" }
```

被合并项 enabled=0、merged_to_dict_id=target_id；不回写历史记录字符串（database.md 第 6 节）。

### 11.5 资产名称自动补全

`GET /api/v1/asset-names?asset_type=补光灯&keyword=金&limit=10`

```json
{ "data": { "items": [ "金贝 LED 补光灯" ] } }
```

取 device_record 中该类型历史 asset_name 去重（仅提示，不强制字典）。

---

## 12. 导出接口（F-14 / F-15，均 admin，GET 下载二进制）

通用 query：`batch_id`（必填）、`room_type`、`floor`、`room_ids`（逗号分隔，勾选导出）。

### 12.1 按房间盘点表（v0.4 重构）

`GET /api/v1/admin/exports/stocktake?batch_id=1&room_ids=88,89`

- 单房返回 xlsx；多房或不传 `room_ids` 返回 zip，每房一份 xlsx。
- 设备区一行一条有效记录（软删除不导出），固定五列：**房间名称、房间类型、楼层、资产编码、设备照片**。
- 不输出资产名称、品牌、SKU、识别置信度等识别字段；无码记录与有码记录合并，资产编码列写 `无码`。
- 每行嵌入对应标签照片：服务端生成最长边不超过 320px 的 JPEG 内存缩略图，保持宽高比并调整行高、照片列宽；文件缺失时写 `照片文件缺失`，不中断其他行。
- 每房工作表末尾增加 **主机（按房间归组）** 区域，包含房间名称、房间类型、楼层、拍摄时间、主机照片；不含资产编码。
- 房间名取 `room_name_snapshot`（未提交记录取当前名）。

### 12.2 独立无码清单【v0.4 已废弃】

历史 `GET /api/v1/admin/exports/no-code` 不再注册，调用返回 404。普通 `POST /records/no-code` 无码登记能力保留，无码记录统一进入 12.1 盘点表，损坏的无码记录仍可进入 12.4 损坏清单。

### 12.3 重复编码清单

`GET /api/v1/admin/exports/duplicate?batch_id=1`

列：资产编号、涉及房间名称、房间类型、各房间拍照人、各房间拍照时间、标签照片（缩略图）；按 `(batch_id, asset_no)` 分组、涉及 ≥2 个不同 room_id 的组内全部记录（含最早一条），同组连续排列。

### 12.4 损坏清单（缩略图内嵌）

`GET /api/v1/admin/exports/damage?batch_id=1`

列：房间名称、房间类型、楼层、资产编号（无码为空）、资产类型、资产名称、**损坏照片缩略图（openpyxl 内嵌图片）**、损坏描述、责任人（拍照人）、拍照时间；收录全部 `is_damaged=1` 记录；原图保留在服务器。

> 同一无码记录可同时进入合并盘点表与损坏清单（正交化）；重复编码清单、损坏清单的业务口径保持不变。

---

## 13. 后台口令接口（F-12）

### 13.1 口令校验

`POST /api/v1/admin/auth/login`

请求体：`{ "password": "明文口令" }`

成功 200：

```json
{ "code": 0, "data": { "role": "admin", "expires_at": "2026-10-18 21:00:00" } }
```

响应头：`Set-Cookie: admin_token=<itsdangerous签名>; HttpOnly; Path=/api; SameSite=Lax; Max-Age=43200`

口令错误 → 401 4011。

### 13.2 登出

`POST /api/v1/admin/auth/logout` → 清除 Cookie（`Set-Cookie: admin_token=; Max-Age=0`），200。

---

## 14. 关键时序（文字时序图）

### 14.1 上传识别 → 查重 → 硬拦截 409

```
前端                Nginx            FastAPI                      MySQL
 │  multipart 上传   │                  │                            │
 │──────────────────►│─────────────────►│ 写 .tmp 临时文件            │
 │                   │                  │ EXIF→解码(四方向)→OCR       │
 │                   │                  │ 绿：查同批次同房间同编号    │
 │                   │                  │───────────────────────────►│
 │                   │                  │              命中已拍记录  │
 │                   │                  │◄───────────────────────────│
 │                   │                  │ 删临时文件，不建记录        │
 │  409 4090 + 已拍记录缩略图/拍照人/拍照时间                        │
 │◄──────────────────│◄─────────────────│                            │
 │ 弹硬拦截弹窗（缩略图、张三、10:00），不产生任何新记录
```

### 14.2 同批次跨房间 / 跨批次

```
同批次跨房间：
上传(room 7222, 编号10995631)
 → 同 batch_id、同 asset_no、不同 room_id 命中
 → 保存 status=duplicate_code，duplicate_ref_room='7208'，duplicate_ref_record_id=最早记录
 → 200，record + duplicate.level=cross_room → 前端"知道了，记为异常"
 → 重复编码清单按 (batch_id, asset_no) 分组，7208 与 7222 双方都在清单

跨批次：
店长 daily 上传(编号2091071463，集中批次曾出现)
 → 同 asset_no、不同 batch_id 命中
 → 正常保存 status=normal，不写 duplicate_*
 → 200，cross_batch_warning=true，duplicate.level=cross_batch → 前端弱提示
```

### 14.3 提交与发群分离（含待补录）

```
清点页点"完成提交"
 → GET pending：uncertain=2 → 前端弹 F-11 弹窗分类计数
      ├─ "返回处理"：回到清单定位未处理项
      └─ "仍要提交"：POST submit force=true
            → uncertain 记录 need_recheck=1
            → 本房间记录回写 submitted_at、room_name_snapshot
            → 返回该房间消息预览（纯函数生成）
 → 前端文本框可编辑/删除该条
      ├─ "复制文本"：写剪贴板，无 Webhook 也可用
      └─ "发送到飞书群"：POST feishu/send（用户确认后的最终文本）
            → 按身份路由（tech→技术群 / store_manager→店长群）
            → 逐条 results 成功/失败；失败可重试；提交与复制不受影响
```

### 14.4 黄分支确认时序

```
上传 → 黄：建 uncertain 草稿（record_id 已返回，照片已落正式目录）
 → 前端放大照片 + 预填编号 + 疑似位高亮
 → 用户确认/修改 → POST /records/{id}/confirm
      → 重新查重：4090（草稿保留，继续改/删）/ duplicate_code / warning / 正常
      → 成功后 code_type=manual、confidence=manual、status=normal
```

---

## 15. 接口—功能覆盖矩阵（F-01~F-17；v0.3 新增能力见第 22 章）

| 功能 | 对应接口 |
|---|---|
| F-01 身份进入 | 无后端实体；身份/姓名存 localStorage，随写接口以 photographer_role/name、claimer_name 字段提交 |
| F-02 批次选择与创建 | 4.1 当前批次、4.2 幂等创建、4.3 结束、4.4 历史列表、4.5 自主创建、4.6 重开、4.7 删除；4.8/4.9/4.11 地图接口已废弃 |
| F-03 房间勾选认领 | 5.1 启用房间列表、6.1 提交/追加认领、6.2 我的房间；无颜色选择 |
| F-04 店长入口与房间记忆 | 5.1（owner_name 视图）、7.1 查询、7.2 保存、7.3 daily 归属 |
| F-05 连续拍照 | 8.1 上传识别（"识别中"与失败重试在前端；不做离线队列） |
| F-06 四级分流 | 8.1（绿/黄/橙）、8.2 手动输入、8.3 灰、8.4 黄确认 |
| F-07 重复硬拦截/异常/提示 | 8.1/8.2/8.4/8.6 内嵌三级查重；4090 响应体、cross_room、cross_batch_warning；**v0.3：18.1 手动新增复用同一查重、18.3 处理闭环** |
| F-08 无码/损坏正交标记 | 8.3 无码登记、8.7 标记/取消损坏；**v0.3：18.1 后台无码新增、18.2 后台损坏编辑** |
| F-09 本房间清单 | 8.5 列表+统计、8.6 编辑、8.8 软删除；**v0.3：17.1 房间详情（PC drill-down）** |
| F-10 提交并生成群消息 | 9.2 预览、9.3 提交、9.4 飞书发送、9.5 再修改 |
| F-11 未处理项与待补录 | 9.1 pending、9.3 force 提交、10.2 待补录筛选；**v0.3：19.1 待办工作台（recheck 并入）** |
| F-12 PC 看板 | 13.1 口令登录、10.1 看板、4.3 结束批次、4.5~4.7 批次管理入口、房间名跳 17.1、21.1 未提交催办；无颜色筛选/统计 |
| F-13 房间改派 | 6.3 改派、6.2 我的房间反映 |
| F-14 按房间盘点表导出 | 12.1 |
| F-15 异常清单导出 | 12.3 重复编码、12.4 损坏；无码记录并入 12.1，不再单独导出 |
| F-16 资产类型字典 | 11.1~11.5（搜索/新增/停用/合并/名称补全）；18.1/18.2 手填类型同口径沉淀 |
| F-17 房间主数据管理 | 5.2 列表、5.3 详情、5.4 新增、5.5 编辑、5.6 启用停用/批量停用、5.7 删除（空房物理删除 / 非空 force 级联软删，current_batch/all_history） |
| F-18 房间详情 | **v0.3：17.1** |
| F-19 后台手动新增 | **v0.3：18.1** |
| F-20 编辑补全 | **v0.3：18.2（8.6 超集）** |
| F-21 待办工作台 | **v0.3：19.1** |
| F-22 台账搜索/历史 | **v0.3：20.1、20.2** |
| F-23 重复编码处理 | **v0.3：18.3** |
| F-24 未提交催办 | **v0.3：21.1（仅文案）** |

---

## 16. 给三方的备注

- **后端**：DTO 字段名与枚举字符串必须与本文逐字一致；所有写接口都要过批次 closed（4230）与权限（4030/4094）校验；统一异常处理把 Pydantic 422 收敛为 4000，IntegrityError 分别映射 4090/4091/4092。
- **前端**：除导出（二进制 blob）与飞书发送（逐条结果）外，全部按 envelope 解包；code!==0 走错误码表；写操作后按场景刷新 8.5/6.2/10.1；橙分支计数与失败重试完全在前端；导出请求带 `responseType:'blob'` 并从 Content-Disposition 取文件名。
- **测试**：PRD 第 15 章 AT-01~AT-76 均可在本文找到对应接口；重点：4090 响应体四要素（缩略图/人/时间/编号）、cross_batch_warning、5 条消息模板、Q-30 计数口径、正交损坏组合、软删除后可重拍、改派后记录归属。
- **后端（v0.3/v0.4 补充）**：
  - 批次查询全部经 repository 层 `is_deleted=0` 收口；0005 新增 `host_photo`，并删除 `stocktake.batch_maps`、`room_claim.zone_color`、`device_record.zone_color`；
  - 4.5/4.2/daily 懒创建共用同一"同日期同类型有效唯一"校验与 4096 返回；删除 4.7 的级联软删必须在同一事务、失败整体回滚，主机照片文件在事务提交后清理；
  - 18.1 手动新增严禁调用识别引擎（无 OCR、无引擎队列），但查重必须复用 dedup_service；
  - 19.1 六类计数、17.1 summary、10.1 看板列必须复用同一套聚合查询，禁止出现口径分叉；
  - 21.1 为纯函数（无飞书网络调用）；主机上传保存高清照片并写独立表，不进入识别队列和资产编码查重。
- **前端（v0.3/v0.4 补充）**：
  - 使用 `adminBatches`（4.5~4.7）、`hostPhotos`（6.4）、`roomDetail`（17.1）、`adminRecords`（18.1~18.3）、`todos`（19.1）、`ledger`（20.1/20.2）、`reminders`（21.1）API 模块；已删除 `batchMaps` 及地图 DTO；
  - 4095 → 弹级联确认（勾选 force=1 重试）；4096 → toast 已存在并可跳转；主机图片无法读取时提示重新选择；
  - 房间清点页使用独立 HostPhotoPanel；认领、改派、看板不再显示颜色；Batches 仅保留新建/重开/删除，Exports 不再提供独立无码导出。

---

# 三、v0.3 新增接口（PC 后台增强，F-02 增量子集 + F-18~F-24）

> 本章组（第 17~22 章）全部为 admin 接口（除显式注明外均需后台口令）；v0.4 不影响一期 H5 主流程，字段口径与 PRD 第 8 章、第 9 章一致。

## 17. 房间详情（F-18，AT-95~AT-97，看板/房间列表 drill-down）

### 17.1 房间详情【admin】

`GET /api/v1/admin/rooms/{room_id}/detail?batch_id=`

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_id | int | 否 | 缺省取当天集中盘点批次；当天无 full_zone 时 `data.batch_id=null`，房间信息照常返回、明细为空（前端引导先建批次） |
| page / page_size | int | 否 | 设备明细分页，同 1.4；默认 page_size=20 |

响应：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "room": {
      "room_id": 88,
      "room_name": "7208",
      "room_no": "7208",
      "room_type": "live_room",
      "floor": 72,
      "owner_store_manager": null,
      "enabled": 1,
      "remark": null
    },
    "batch": {
      "batch_id": 12,
      "batch_type": "full_zone",
      "batch_name": "2026-10-22 集中盘点",
      "batch_date": "2026-10-22",
      "status": "open"
    },
    "batch_id": 12,
    "claim": {
      "claim_id": 230,
          "claim_type": "zone",
      "claimer_name": "张三",
      "status": "active",
      "claimed_at": "2026-10-22 09:10:00"
    },
    "room_state": "submitted",
    "submitted_at": "2026-10-22 10:41:02",
    "summary": {
      "total_count": 12,
      "uncertain_count": 1,
      "no_code_count": 1,
      "damaged_count": 2,
      "duplicate_count": 1,
      "recheck_count": 1
    },
    "page": 1,
    "page_size": 20,
    "total": 12,
    "items": [
      {
        "/* DeviceRecord DTO（3.3，含 dup_handle_*） */": ""
      }
    ]
  }
}
```

规则：

- `room` 来自 room 主数据（停用房间也可查，F-18 支持历史批次 drill-down；不存在的 room_id → 4040）；
- `claim` 为该房间在该批次的**当前 active 认领**（含改派后的最新一条）；无 active 认领（未认领、daily 批次、已释放）为 `null`；
- `room_state` 与 10.1 看板逐行口径完全一致：`unclaimed`/`claimed`/`submitted`/`submitted_recheck`；`submitted_at` 取该房间该批次有效记录的最大提交时间（看板/8.5 同口径）；
- `summary` 计数与 8.5 列表统计、10.1 看板列、第 19 章待办计数**同一套查询函数**（repository 层收口，PRD F-18"口径一致"）；
- 明细仅含 `is_deleted=0` 的有效记录（不含误拍删除、不含级联软删记录；PRD F-18）；
- 切换批次（AT-97）：前端传不同 batch_id 重查；daily 批次 claim 为 null、state 由记录推导；
- 显式传不存在或已软删的 batch_id → 4040；
- 明细排序沿用 8.5：uncertain/no_code/is_damaged=1 置顶，其余 shot_at 倒序；
- 该接口返回数据足以渲染 PRD F-18 的信息卡、异常汇总、明细列表（照片/编号/类型/名称/品牌/SKU/状态/损坏/拍照人/时间），不再额外拼接口。

## 18. 后台设备管理（F-19 / F-20 / F-23，AT-98~AT-113）

### 18.1 后台手动新增设备【admin】（F-19，场景 37/AT-98~AT-102、AT-106）

`POST /api/v1/admin/rooms/{room_id}/records`

**支持两种 Content-Type**：

- `multipart/form-data`（可带照片，推荐）；
- `application/json`（仅文本，**不能传任何照片**；若 `is_damaged=1` 必须带损坏照片，返回 4000"损坏标记需上传照片，请改用 multipart"）。

multipart / JSON 共用字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_id | int | 是 | 目标批次；**系统中不存在任何批次时返回 4000**"当前还没有任何批次，请先创建批次"（AT-106）；batch_id 指向不存在/已软删批次 → 4040；closed → 4230（AT-102） |
| asset_no | string | 否 | 有编号填写；自动 trim，不转大小写；为空 = 无码登记 |
| asset_type | string | **是** | 字典项名称；新类型按 8.3 同口径自动沉淀 user 项（F-16） |
| asset_name | string | **是** | 资产名称；缺失 4000 |
| brand | string | 否 |  |
| sku | string | 否 |  |
| is_damaged | int(0/1) | 否 | 默认 0；为 1 时 damage_desc 必填、损坏照片 ≥1（同 8.3） |
| damage_desc | string | 条件必填 |  |
| operator_name | string | 否 | 操作队长；不传取默认"管理员" |

multipart 专用文件字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| file | file | 否 | 标签/设备照片 1 张（有编号为标签照，无码为设备照）；**F-19 允许不传**（与 H5 8.3 无码必须拍照不同，后台补录可能暂无照片） |
| damage_files | file[] | 条件必填 | is_damaged=1 时 ≥1 张 |

落库口径（**不走识别引擎**，architecture 手动新增数据流）：

- `code_type=manual`、`confidence=manual`、`ocr_raw_text=null`、`retry_count=0`、`shot_at=now`、`created_by_name`/`photographer_name=操作者`、`photographer_role=tech`（队长代录统一按技术身份）；
- 快照字段：`room_type`/`room_no`/`floor` 由 room 主数据带出；该批次该房间存在 active 技术认领时 `claim_type=zone`，否则 `claim_type=self`；不再写入颜色快照；
- **有编号分支**：复用 dedup_service 三级查重——同房已存在有效同编号 → **4090**（响应体同 8.1④，AT-99）；同批次跨房间 → 落库 `status=duplicate_code` 并写 duplicate_ref；跨批次 → 正常落库、`cross_batch_warning=true`；
- **无码分支**：`status=no_code`、`code_type=none`、`asset_no=null`，与 H5 灰分支一致（类型/名称必填；F-19 下设备照片放宽为可选，未传时 `tag_photo_path=''`、`tag_photo_url=null`，后续可经 18.2 补传；AT-100）；
- 有编号但未传照片同样允许，`tag_photo_path=''`，后续可补传；
- **不写 submitted_at**：后台手动新增不改房间提交状态（未提交房间仍为未提交、已提交房间记录 submitted_at 取房间最大提交时间，与现有提交补录机制一致）；
- `dup_handle_status` 默认 pending。

响应（200）：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "record": {
      "/* DeviceRecord DTO */": ""
    },
    "duplicate": null,
    "cross_batch_warning": false
  }
}
```

结构同 8.1 上传响应子集（无 branch/recognition）；同批次跨房间时 `duplicate.level=cross_room`、`record.status=duplicate_code`。

### 18.2 后台编辑补全【admin】（F-20，场景 38/AT-103~AT-105；在 8.6 上扩展）

`PUT /api/v1/admin/records/{record_id}`

8.6 文本编辑能力的超集；文本字段可用 `application/json`（不含照片操作），涉及照片必须 `multipart/form-data`。

文本字段（multipart form 字段或 JSON，同 8.6 按"非 None 才更新"）：

| 字段 | 说明 |
|---|---|
| operator_name | 操作者（必填） |
| asset_no / asset_type / asset_name / brand / sku | 同 8.6；改编号后重新三级查重（4090/duplicate_code/warning，落 code_type=manual、confidence=manual） |
| is_damaged | 标记/取消损坏；取消（传 0）时服务端清空 damage_desc、damage_photo_paths、damage_thumb_paths 并删除磁盘损坏照片（与 8.7 cancel 一致） |
| damage_desc | is_damaged=1 必填（为空 4000） |

照片字段（仅 multipart）：

| 字段 | 类型 | 说明 |
|---|---|---|
| damage_files | file[] | 追加损坏照片（与保留集合并）；标记损坏后最终损坏照片必须 ≥1 张，否则 4000 |
| keep_damage_urls | string（多值/JSON 字符串） | **全量保留集**：现有损坏照片中要保留的 URL；最终损坏照片 = 保留集 + 本次新传；不在保留集中的旧文件从磁盘删除。字段缺省 = 现有全部保留；传空数组 = 清空全部损坏照片（此时若仍 is_damaged=1，必须随 damage_files 新传 ≥1 张） |
| tag_file | file | 更换/补传标签/设备照片：1 张。记录原 tag_photo 为空（F-19 无照片）时为**补传**；原已有照片时为**更换**（旧原图与缩略图从磁盘删除）；不提供"删除标签照片"操作——保存后记录至少保留 1 张标签/设备照片（F-20 业务规则） |

规则：

- 权限：需 admin cookie（4010）；closed 批次仍返回 **4230**（编辑补全属于盘点写操作；AT-102 同口径）；记录软删/不存在 → 4040；
- 保存后房间计数、看板、异常清单、待办**由查询实时派生**，无需额外同步接口（AT-105，无冗余计数）；
- 新增类型同样沉淀字典；
- 响应（200）：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "record": {
      "/* 更新后的 DeviceRecord DTO */": ""
    },
    "duplicate": null,
    "cross_batch_warning": false
  }
}
```

> 8.7（H5 标记/取消损坏）与 8.8（H5/后台软删除）契约不变；RoomDetail 页面的"损坏标记"后台场景统一走 18.2（含照片管理），无需调 8.7。

### 18.3 重复编码处理【admin】（F-23，场景 41/AT-113）

`PUT /api/v1/admin/records/{record_id}/dup-handle`

请求体（application/json）：

```json
{
  "operator_name": "演示作者",
  "dup_handle_status": "relabeled",
  "dup_handle_remark": "已贴新码 2091070760"
}
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| dup_handle_status | string | 是 | `pending`/`relabeled`/`resolved`；非法值 4000 |
| dup_handle_remark | string | 否 | relabeled/resolved 建议填写，长度 ≤255；可空 |
| operator_name | string | 是 | 处理人，写 `dup_handle_by_name` |

规则：

- 仅 `status=duplicate_code` 的记录可处理，其他状态记录 → **4094**（"该记录不是重复编码记录，无需处理"）；
- 写 `dup_handle_status`、`dup_handle_remark`、`dup_handle_by_name`、`dup_handle_at=now`；
- 置回 `pending` 时清空 `dup_handle_by_name`/`dup_handle_at`（备注保留）；
- 这是**管理闭环动作**，closed 批次也允许（不返回 4230）；记录软删/不存在 → 4040；
- 只改记录自身处理标记，**不修改记录 status、不做编号合并、不建工单**（PRD 不做清单第 9 项）；
- 待办口径：`duplicate_code + dup_handle_status=pending` 才进入待办，relabeled/resolved 处理后自动从待办消失（19 章）。

响应：`200 {code:0, data: <DeviceRecord DTO>}`。

## 19. 异常待办工作台（F-21，场景 39/AT-107~AT-109）

### 19.1 待办聚合查询【admin】

`GET /api/v1/admin/todos?batch_id=&type=&page=&page_size=`

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_id | int | 否 | 缺省取当天集中盘点；当天无 full_zone 时 counts 全 0、items 为空 |
| type | string | 否 | 待办类型（见 1.3 todo_type）；不传时只返回各分类计数、items 为空 |
| page / page_size | int | 否 | 同 1.4，仅对 items 分页 |

六类待办口径（全部按该批次**有效**记录/房间派生，与看板、8.5 一致）：

| type | 口径（device_record 条件，均 is_deleted=0） | 条目性质 |
|---|---|---|
| `uncertain` | `status=uncertain` | 记录 |
| `duplicate_code` | `status=duplicate_code AND dup_handle_status='pending'` | 记录（F-23 闭环后消失，AT-113） |
| `no_code` | `status=no_code` | 记录 |
| `damaged` | `is_damaged=1` | 记录 |
| `recheck` | `need_recheck=1 OR status=uncertain`（沿用 10.2 待补录口径） | 记录 |
| `unsubmitted` | 房间维度：room_state ∈（unclaimed, claimed）的应清点房间（见下） | 房间 |

- full_zone：应清点房间 = 启用房间 ∪ 该批次已产生认领/记录的停用房间，与 10.1 房间集合一致；无 active 认领为 unclaimed；有 active 认领但有效记录未全部提交为 claimed；
- daily：无认领维度，unsubmitted = 有有效记录但未全部提交（claimed）的房间；无记录的房间不进；
- 分类之间**允许重叠**（一条记录可同时属于 uncertain 与 damaged；计数各自独立，不互斥）。

响应：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "batch_id": 12,
    "counts": {
      "uncertain": 2,
      "duplicate_code": 1,
      "no_code": 3,
      "damaged": 2,
      "recheck": 2,
      "unsubmitted": 5
    },
    "type": "uncertain",
    "page": 1,
    "page_size": 20,
    "total": 2,
    "items": [
      {
        "todo_type": "uncertain",
        "room_id": 88,
        "room_name": "7208",
        "record_id": 102456,
        "asset_no": "20240?1463",
        "asset_type": "采集卡",
        "asset_name": "圆刚 GC553-g2 采集卡",
        "status": "uncertain",
        "is_damaged": 0,
        "photographer_name": "张三",
        "shot_at": "2026-10-22 10:23:45",
        "tag_thumb_url": "/uploads/20261022/88/102456_8f3c_thumb.jpg",
        "duplicate_ref_room": null,
        "dup_handle_status": null,
        "jump": {
          "batch_id": 12,
          "room_id": 88,
          "record_id": 102456
        }
      }
    ]
  }
}
```

- 记录类条目（uncertain/duplicate_code/no_code/damaged/recheck）字段一致，按类型用不到的字段（如 duplicate_ref_room、dup_handle_status）为 null；排序沿用 8.5 异常置顶、shot_at 倒序；
- `unsubmitted` 条目形态：

```json
{
  "todo_type": "unsubmitted",
  "room_id": 92,
  "room_name": "7212",
  "room_state": "claimed",
  "claimer_name": "李四",
  "device_count": 0,
  "submitted_at": null,
  "jump": { "batch_id": 12, "room_id": 92, "record_id": null }
}
```

- `jump` 为前端跳转定位：记录类跳 RoomDetail（17.1）并定位到该记录；unsubmitted 未认领跳看板/认领信息，已认领跳 RoomDetail；
- 处理动作复用现有/本期接口：uncertain→H5/后台 8.4 或 18.2；no_code/damaged/recheck→18.2；duplicate_code→18.3；unsubmitted→线下提交或第 21 章催办；处理完成后前端重查本接口，条目自动消失（AT-108）；
- **原 Recheck 页（10.2 待补录）并入本工作台**：10.2 接口保留（看板复用），但前端不再有独立 Recheck 导航与路由（AT-109）。

## 20. 全局台账（F-22，场景 40/AT-110~AT-112）

### 20.1 台账跨批次搜索【admin】

`GET /api/v1/admin/ledger/search?keyword=&batch_id=&page=&page_size=`

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| keyword | string | 是 | 编号或名称关键字，trim 后 ≥1 字符，否则 4000；精确/包含匹配（见下） |
| batch_id | int | 否 | 仅用于**无码结果**的范围限定（见下）；缺省 = 当天集中盘点（无则不返回无码结果） |
| page / page_size | int | 否 | 同 1.4 |

检索与聚合口径（**软删记录、软删批次不进台账**）：

- **有码设备**：keyword 在有效记录中匹配 `asset_no`（相等或包含）或 `asset_name`（包含），**跨全部批次**；按 `asset_no` 归一化分组，每个编号一行"当前设备"（取该编号最新一条有效记录，按 shot_at/批次时间倒序）；
- **无码设备**：`asset_no` 为空，按 `asset_type`/`asset_name` 包含匹配，**仅在 batch_id 所指批次内**返回（缺省当天集中盘点；PRD F-22"无码仅当前批次检索、不追踪"），每条无码记录独立成行，`trackable=false`；
- 结果含当前房间（优先 `room_name_snapshot`，未提交记录实时取 room.room_name）、最后盘点批次、状态、损坏、拍照人（AT-110）。

响应：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "page": 1,
    "page_size": 20,
    "total": 2,
    "items": [
      {
        "asset_no": "2091071463",
        "trackable": true,
        "record_id": 105901,
        "asset_type": "采集卡",
        "asset_name": "圆刚 GC553-g2 采集卡",
        "brand": "圆刚",
        "sku": "GC553-g2",
        "status": "normal",
        "is_damaged": 0,
        "room_id": 88,
        "room_name": "7208",
        "batch_id": 12,
        "batch_name": "2026-10-22 集中盘点",
        "batch_date": "2026-10-22",
        "photographer_name": "张三",
        "shot_at": "2026-10-22 10:23:45"
      },
      {
        "asset_no": null,
        "trackable": false,
        "record_id": 105912,
        "asset_type": "散热器",
        "asset_name": "黑色立式散热器",
        "brand": null,
        "sku": null,
        "status": "no_code",
        "is_damaged": 0,
        "room_id": 92,
        "room_name": "7212",
        "batch_id": 12,
        "batch_name": "2026-10-22 集中盘点",
        "batch_date": "2026-10-22",
        "photographer_name": "李四",
        "shot_at": "2026-10-22 11:02:10"
      }
    ]
  }
}
```

### 20.2 设备历史轨迹【admin】

`GET /api/v1/admin/ledger/history?asset_no=2091071463`

- `asset_no` 必填、trim 后非空；空值或无码查询 → **4000**"无码设备无唯一编号，不提供历史轨迹"（AT-112）；
- 按编号聚合该编号在**各批次**的全部有效记录（需 join stocktake 取批次名/日期，软删批次不返回），按时间倒序（shot_at 优先，batch_date 次之）。

响应：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "asset_no": "2091071463",
    "total": 2,
    "items": [
      {
        "record_id": 105901,
        "batch_id": 12,
        "batch_name": "2026-10-22 集中盘点",
        "batch_date": "2026-10-22",
        "batch_type": "full_zone",
        "room_id": 88,
        "room_name": "7208",
        "status": "normal",
        "is_damaged": 0,
        "photographer_name": "张三",
        "photographer_role": "tech",
        "shot_at": "2026-10-22 10:23:45",
        "submitted_at": "2026-10-22 10:41:02"
      },
      {
        "record_id": 99812,
        "batch_id": 5,
        "batch_name": "2026-09-30 集中盘点",
        "batch_date": "2026-09-30",
        "batch_type": "full_zone",
        "room_id": 92,
        "room_name": "7212",
        "status": "normal",
        "is_damaged": 1,
        "photographer_name": "王五",
        "photographer_role": "tech",
        "shot_at": "2026-09-30 15:10:00",
        "submitted_at": "2026-09-30 15:40:00"
      }
    ]
  }
}
```

- 注意同编号跨批次的时间序（场景 40"上次什么状态"）；记录本身不做跨批次比对/差异报告（二期不做项）。

## 21. 催办文案（F-24，场景 42/AT-114，仅生成不发送）

### 21.1 生成未提交催办文案【admin】

`POST /api/v1/admin/reminders`

请求体（application/json）：

```json
{
  "batch_id": 12,
  "room_ids": [92, 93],
  "claimer_names": ["李四"]
}
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_id | int | 是 | 目标批次；不存在/软删 → 4040；closed 批次也可催办 |
| room_ids | int[] | 否 | 勾选的未提交房间；与 claimer_names 至少传一个，否则 4000 |
| claimer_names | string[] | 否 | 勾选的负责人；服务端展开为该批次其名下 active 认领的全部未提交房间 |

规则：

- 两个来源的房间**去重合并**；只对 room_state ∈（unclaimed, claimed）的房间生成；已提交（submitted/submitted_recheck）房间放入 `skipped_rooms` 不生成文案（recheck 未提交项由待办工作台处理，不催）；
- **纯文本拼装，不调用飞书、不发送、不依赖 Webhook**（PRD F-24，不做清单第 15 项）；可复用 message_service 的模板函数但无任何网络副作用。

响应：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "batch_id": 12,
    "items": [
      {
        "room_id": 92,
        "room_name": "7212",
        "room_state": "claimed",
        "claimer_name": "李四",
              "text": "李四，你好，请尽快完成 7212 房间的设备清点并提交。"
      },
      {
        "room_id": 101,
        "room_name": "1601",
        "room_state": "unclaimed",
        "claimer_name": null,
              "text": "1601 房间尚未认领，请尽快安排认领并完成设备清点与提交。"
      }
    ],
    "merged_text": "请尽快完成以下房间的设备清点并提交：7212（李四）、1601（未认领）。",
    "skipped_rooms": [
      { "room_id": 88, "room_name": "7208", "reason": "already_submitted" }
    ]
  }
}
```

- 文案为一期默认模板，前端展示时允许队长在文本框里改写后复制（与 F-10 预览可编辑口径一致）；本接口不提供飞书发送（第 9.4 章发送接口只服务提交群消息）。

---

## 22. v0.3/v0.4 接口—功能覆盖矩阵（F-02 增强 / F-18~F-25）

| 功能 | 对应接口 | AT |
|---|---|---|
| F-02 PC 自主创建批次（任意日期/默认名/查重） | 4.5 | AT-77~AT-82 |
| F-02 重新打开（幂等、清空结束人/时间） | 4.6 | AT-83~AT-85 |
| F-02 空批次物理删除 | 4.7（force=0，空批） | AT-86 |
| F-02 非空拒绝（返回记录数/认领数） | 4.7（4095） | AT-87 |
| F-02 非空级联软删、删除后可重建 | 4.7（force=1）、0003 active_key | AT-88、AT-89 |
| F-02 地图上传/删除及 H5 查看 | 4.8、4.9、4.11 已废弃；AT-90~AT-92 不再适用 | — |
| F-02 管理权限仅 PC | 4.5~4.7 全部 admin | AT-93、AT-94 |
| F-18 房间详情 drill-down | 17.1 | AT-95~AT-97 |
| F-19 后台手动新增设备 | 18.1 | AT-98~AT-102、AT-106 |
| F-20 损坏/描述/照片编辑补全 | 18.2（H5 文本补录仍 8.6，标记损坏 8.7） | AT-103~AT-105 |
| F-21 待办分类聚合/处理/Recheck 并入 | 19.1（处理动作复用 8.4/18.2/18.3/21.1） | AT-107~AT-109 |
| F-22 台账搜索/历史轨迹 | 20.1、20.2 | AT-110~AT-112 |
| F-23 重复编码闭环 | 18.3 | AT-113 |
| F-24 未提交催办文案 | 21.1 | AT-114 |
| F-25 主机独立拍照与导出 | 6.4 上传、12.1 房间主机区域、0005 host_photo | v0.4 验收记录 |
