# StreamGear 数据库设计（database.md）

| 文档版本 | v1.3（v1.0 对应 PRD v0.2；v0.3/v0.3.1 增量见 9.3/9.4；**v0.4**：新增 `host_photo`，删除两处 `zone_color` 与 `stocktake.batch_maps`，Alembic 迁移 0005，见 9.5） |
|---|---|
| 数据库 | MySQL 8.0，数据库名 `streamgear`，字符集 **utf8mb4 / utf8mb4_unicode_ci** |
| ORM | 同步 SQLAlchemy 2.0（`DeclarativeBase`，全部模型在 `backend/app/db/models/`） |
| 常规约定 | ① 主键统一 BIGINT UNSIGNED AUTO_INCREMENT，JSON 中以**数字**返回（一期数据量万级以内，远低于 JS 安全整数上限，详见 api-contract.md 2.3）；② 字符串列统一 utf8mb4 COLLATE utf8mb4_unicode_ci；③ 时间列除 device_record 的 `deleted_at`/`dedup_key` 用 DATETIME(6) 外均为 DATETIME（无小数秒）；④ 布尔用 TINYINT(1)，0/1；⑤ 表名/列名小写蛇形；⑥ 枚举在 DB 层用 VARCHAR + 应用层（Pydantic）约束，不用 MySQL ENUM 类型；⑦ 所有表有 `created_at`/常规时间戳，按各表定义；⑧ 默认不物理删除业务记录（空房间/空批次按既有规则物理删除；非空批次及其设备记录/认领级联软删；主机照片随批次删除在应用层清理记录与文件）。 |

> 字段名、类型、枚举值与 PRD 8.1~8.5、第 9 章一一对应；**status 没有 damaged**，损坏看 `is_damaged`。
>
> **v0.4 现行共 6 张表**：新增独立 `host_photo`；v0.3 的批次地图 JSON 与房间颜色字段已在 0005 删除，旧迁移说明仅用于历史回放。

---

## 1. 六张表总览

| 表 | 中文 | 对应 PRD | 核心作用 |
|---|---|---|---|
| `stocktake` | 批次 | 8.2 | 集中盘点（full_zone）一天一个；daily 每天一个懒创建；is_deleted 软删、active_key 保证删除后可重建 |
| `room` | 房间（清点区域） | 8.3 | 直播间/库房/其他主数据，全局唯一名，可停用 |
| `room_claim` | 房间认领 | 8.4 | 仅 full_zone 产生；同批次同房间仅一条 active；无颜色字段 |
| `device_record` | 设备记录 | 8.1 | 核心产出，盘点表设备区一行；四级分流、损坏正交、软删除 |
| `asset_type_dict` | 资产类型字典 | 8.5 | 11 预置类 + 用户手填沉淀，可停用/合并 |
| `host_photo` | 主机照片 | v0.4 新增 | 独立关联批次/房间与拍摄人，不保存资产编码，不进入普通设备查重 |

### 1.1 `host_photo` 主机照片表（v0.4 新增）

| 字段 | 类型 | 可空 | 默认 | 注释 |
|---|---|---|---|---|
| host_photo_id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| batch_id | BIGINT UNSIGNED | 否 | — | FK→stocktake；照片所属批次 |
| room_id | BIGINT UNSIGNED | 否 | — | FK→room；照片所属房间 |
| photographer_role | VARCHAR(16) | 否 | — | tech / store_manager |
| photographer_name | VARCHAR(64) | 否 | — | 实际拍摄人 |
| photo_path | VARCHAR(500) | 否 | — | 主机原图相对路径，存于 `uploads/hosts/` |
| thumb_path | VARCHAR(500) | 是 | NULL | 主机缩略图相对路径，用于盘点表内嵌 |
| shot_at | DATETIME | 否 | — | 服务端接收拍摄时刻 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | 创建时间 |

索引/约束：PRIMARY KEY (`host_photo_id`)；KEY `idx_host_photo_batch_room` (`batch_id`, `room_id`, `shot_at`)；批次与房间外键均 RESTRICT。该表没有 `asset_no`，上传不进入识别队列，不参与设备编码查重。批次/房间删除由应用层统计并清理主机记录，事务提交后删除对应文件。

---

## 2. `stocktake` 批次表（v0.3 增 is_deleted/deleted_at/active_key；v0.4 删除 batch_maps）

| 字段 | 类型 | 可空 | 默认 | 注释 |
|---|---|---|---|---|
| batch_id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| batch_type | VARCHAR(16) | 否 | — | 枚举 full_zone / daily（PRD 9.5） |
| batch_name | VARCHAR(64) | 否 | — | full_zone：`YYYY-MM-DD 集中盘点`；daily：`YYYY-MM-DD 店长自查` |
| batch_date | DATE | 否 | — | 批次日期；full_zone 一天一个、不跨天；**唯一性仅对有效批次成立（见 active_key）** |
| created_by_name | VARCHAR(64) | 是 | NULL | 集中盘点创建人；daily 懒创建可为 NULL |
| closed_by_name | VARCHAR(64) | 是 | NULL | 结束人（队长）；重新打开时清空 |
| status | VARCHAR(16) | 否 | `'open'` | open / closed（PRD 9.8）；**删除用 is_deleted 标记，不新增批次状态** |
| is_deleted | TINYINT(1) | 否 | 0 | **v0.3 新增**：软删除标记；非空批次级联删除置 1（F-02），默认 0 |
| deleted_at | DATETIME | 是 | NULL | **v0.3 新增**：软删除时间；仅记时间、不记删除人（PRD 8.2，一期不做操作日志） |
| active_key | TINYINT UNSIGNED | 是 | NULL | **v0.3 新增 STORED 生成列**：`is_deleted=0` 时恒为 1，软删时为 NULL；有效批次唯一约束的锚点，定义见下 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | 创建时间 |
| closed_at | DATETIME | 是 | NULL | 手动结束时间 |

`active_key` 生成列定义（**复用 room_claim.active_key 模式**，常量锚点版）：

```sql
active_key TINYINT UNSIGNED
  GENERATED ALWAYS AS (CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END)
  STORED
```

> 为什么取常量 1：这里唯一约束目标是"同一 (batch_date, batch_type) 至多一个**有效**批次"，锚点只需对有效行恒定、对软删行为 NULL；有效行键为 `(batch_date, batch_type, 1)`，同日同类型两行必然碰撞；软删行末列为 NULL，MySQL 唯一索引允许多个 NULL，任意多条软删批次互不冲突。与 room_claim 取 room_id 为锚点的原理一致（锚点取"组内恒定量"）。

索引/约束：

- PRIMARY KEY (`batch_id`)
- **UNIQUE KEY `uk_stocktake_date_type` (`batch_date`, `batch_type`, `active_key`)**（v0.3 由旧 `(batch_date, batch_type)` 改造）
  —— 保证一天一个有效 full_zone、一天一个有效 daily：一键创建（4.2）、PC 自主创建（4.5）、daily 懒创建并发都靠它，捕获重复键即返回已存在批次（4096）；
  —— **删除后可重建（AT-89）**：批次软删后 active_key 自动变 NULL，该行不再占用 `(batch_date, batch_type)` 键，同日同类型可立即重新创建；任意多条已软删的同日期同类型批次也能共存（不影响历史数据留存）。
- KEY `idx_stocktake_type_date` (`batch_type`, `batch_date`) —— 历史批次列表按类型+日期倒序（查询均叠加 `is_deleted=0`，repository 层收口）。

---

## 3. `room` 房间主数据表（PRD 8.3；**v0.3.1 增 is_deleted/deleted_at/active_key**，支持强制级联软删与删除后同名重建）

| 字段 | 类型 | 可空 | 默认 | 注释 |
|---|---|---|---|---|
| room_id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| room_name | VARCHAR(64) | 否 | — | 显示名称，**全局唯一、自由文本**（7208、演示库房）；唯一性仅对有效房间成立（见 active_key） |
| room_no | VARCHAR(32) | 是 | NULL | 业务编号：直播间数字号；库房/其他可空 |
| room_type | VARCHAR(16) | 否 | — | live_room / storage / other（PRD 9.7） |
| floor | INT | 是 | NULL | 71 / 72 / 73；其他楼层或库房可空 |
| owner_store_manager | VARCHAR(64) | 是 | NULL | 长期负责店长姓名（单值；多对多风险见 architecture 14.1 第 9 条） |
| enabled | TINYINT(1) | 否 | 1 | 1 启用 / 0 停用；停用不进 H5 列表，历史不受影响 |
| remark | VARCHAR(255) | 是 | NULL | 备注 |
| is_deleted | TINYINT(1) | 否 | 0 | **v0.3.1 新增**：1 房间已级联软删（all_history）；0 有效。所有房间查询默认过滤 `is_deleted=0` |
| deleted_at | DATETIME | 是 | NULL | **v0.3.1 新增**：软删时间（仅记时间，不记删除人；同批次/记录软删口径） |
| active_key | TINYINT UNSIGNED | 是 | NULL | **v0.3.1 新增 STORED 生成列**：`is_deleted=0` 时恒为 1，软删时为 NULL；有效房间全局唯一的锚点，定义见下 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | 创建时间 |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | 最后修改时间；一期不做审计表（Q-32） |

`active_key` 生成列定义（**与 stocktake 常量锚点版完全同构**）：

```sql
active_key TINYINT UNSIGNED
    GENERATED ALWAYS AS (CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END) STORED
```

> 与 stocktake.active_key（database.md 2）取常量 1 同理：有效房间键为 `(room_name, 1)`，同名两行必然碰撞；软删行末列为 NULL，MySQL 唯一索引允许多个 NULL，任意多条软删的同名房间互不冲突。

索引/约束：

- PRIMARY KEY (`room_id`)
- **UNIQUE KEY `uk_room_name` (`room_name`, `active_key`)**（v0.3.1 由旧 `(room_name)` 改造）—— 重名保存返回 `409 / code=4092`；**房间 all_history 软删后 active_key 自动变 NULL，该行不再占用 `room_name`，可立即重建同名房间**（对应场景：建错房间删除后重建）。
- KEY `idx_room_filter` (`enabled`, `room_type`, `floor`) —— 后台房间列表筛选；H5 启用列表也走该索引。
- KEY `idx_room_owner` (`owner_store_manager`) —— 按姓名查"我的房间"。

> 停用（enabled=0）与软删（is_deleted=1）是两个概念：停用=房间不再参与清点但保留、仍可在后台看到；软删=管理员强制删除，从一切列表/看板/H5 消失。仅 `all_history` 范围会置 is_deleted=1；`current_batch` 范围只清该批次记录/认领、房间保持 enabled。

---

## 4. `room_claim` 房间认领表（PRD 8.4）

| 字段 | 类型 | 可空 | 默认 | 注释 |
|---|---|---|---|---|
| claim_id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| batch_id | BIGINT UNSIGNED | 否 | — | 仅 full_zone 批次产生认领；FK→stocktake |
| room_id | BIGINT UNSIGNED | 否 | — | FK→room |
| claim_type | VARCHAR(16) | 否 | `'zone'` | zone / self（PRD 9.4）；一期落库行均为 zone |
| claimer_name | VARCHAR(64) | 否 | — | 认领人姓名（自填，不做同名处理 Q-22） |
| status | VARCHAR(16) | 否 | `'active'` | active / reassigned / released（PRD 9.8） |
| claimed_at | DATETIME | 否 | CURRENT_TIMESTAMP | 认领时间 |
| reassigned_to_name | VARCHAR(64) | 是 | NULL | 改派后负责人 |
| reassigned_by_name | VARCHAR(64) | 是 | NULL | 改派人（队长） |
| reassigned_at | DATETIME | 是 | NULL | 改派时间 |
| active_key | BIGINT UNSIGNED | 是 | NULL | **架构新增的生成列（STORED）**：active 时值=room_id（房间内确定性常量），非 active 为 NULL；唯一索引的锚点 |

`active_key` 生成列定义（可直接落地）：

```sql
active_key BIGINT UNSIGNED
  GENERATED ALWAYS AS (CASE WHEN `status` = 'active' THEN room_id ELSE NULL END)
  STORED
```

> 为什么 active 时取 **room_id 而不是 claim_id**：唯一约束目标是"同一 (batch_id, room_id) 至多一条 active"，因此 active 行的锚点值必须在该房间内**恒定**；取 room_id 时同房间两条 active 行的索引键都是 `(batch_id, room_id, room_id)` 必然碰撞，而 claim_id 每行不同、起不到约束作用。非 active 行锚点为 NULL，MySQL 唯一索引允许多个 NULL。

索引/约束：

- PRIMARY KEY (`claim_id`)
- UNIQUE KEY `uk_claim_active` (`batch_id`, `room_id`, `active_key`)
  —— 同一批次同一房间**仅允许一条 active**：第二个人并发认领时，其 active 行生成列产生同样的 `(batch_id, room_id, room_id)` 键而插入失败；改派时旧行 status 置 reassigned → active_key 自动变 NULL，新 active 行即可插入，**保证改派后房间可被再次认领**。
- KEY `idx_claim_batch_claimer` (`batch_id`, `claimer_name`) —— "我的房间"、看板负责人汇总。
- KEY `idx_claim_room` (`batch_id`, `room_id`) —— 看板房间行查认领状态。
- KEY `idx_claim_status` (`status`) —— 活跃认领过滤。

改派事务（F-13）：同一事务内 ① 旧行 `status='reassigned'` + 三个 reassigned 字段；② 插入新行（status='active'、claimer_name=新负责人）。v0.4 起不再保存或传递颜色。

> 说明：唯一约束本质是"每个 (batch_id, room_id) 至多一个 active 数值；非 active 行因 active_key=NULL 不参与唯一性"。生成列方案由数据库强制，不依赖应用加锁。

---

## 5. `device_record` 设备记录表（PRD 8.1，核心表）

| 字段 | 类型 | 可空 | 默认 | 注释 |
|---|---|---|---|---|
| record_id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| batch_id | BIGINT UNSIGNED | 否 | — | FK→stocktake；必须挂一个批次 |
| batch_type | VARCHAR(16) | 否 | — | full_zone / daily，冗余自批次，导出按类型筛选免连表 |
| room_id | BIGINT UNSIGNED | 否 | — | FK→room；记录不随改派变化 |
| room_name_snapshot | VARCHAR(64) | 是 | NULL | **房间提交时写入**（未提交为空，页面实时显示当前名称）；提交后历史保持快照 |
| room_no | VARCHAR(32) | 是 | NULL | 冗余：建记录时从 room 带出 |
| room_type | VARCHAR(16) | 否 | — | 冗余：建记录时从 room 带出（live_room/storage/other） |
| floor | INT | 是 | NULL | 冗余：建记录时从 room 带出 |
| claim_type | VARCHAR(16) | 否 | — | zone / self |
| photographer_role | VARCHAR(16) | 否 | — | tech / store_manager |
| photographer_name | VARCHAR(64) | 否 | — | 非空，自填文本（Q-22） |
| asset_no | VARCHAR(64) | 是 | NULL | 有码必填；trim 不转大小写；无码为空且不参与查重 |
| asset_type | VARCHAR(64) | 否 | — | 必填；取值与字典联动但不设外键（手填字符串直接存，字典合并不影响历史） |
| asset_name | VARCHAR(255) | 否 | — | 必填；B 型直取、A 型品牌+SKU+类型拼接 |
| brand | VARCHAR(128) | 是 | NULL | A 型自动带出可改 |
| sku | VARCHAR(128) | 是 | NULL | A 型自动带出可改 |
| code_type | VARCHAR(16) | 否 | — | barcode / qrcode / ocr / manual / none（PRD 9.1） |
| confidence | VARCHAR(16) | 否 | — | high / medium / manual（PRD 9.2）；无码=manual |
| status | VARCHAR(20) | 否 | `'normal'` | normal / no_code / duplicate_code / uncertain（PRD 9.3，**无 damaged**） |
| is_damaged | TINYINT(1) | 否 | 0 | 与状态正交，任何状态均可置 1 |
| need_recheck | TINYINT(1) | 否 | 0 | 提交时仍有未处理项置 1 |
| tag_photo_path | VARCHAR(500) | 否 | — | 标签/设备照片相对路径（无码为设备本身照，必填，Q-11） |
| tag_thumb_path | VARCHAR(500) | 是 | NULL | 标签/设备缩略图相对路径（架构补充字段，用于清单与 409 展示） |
| damage_photo_paths | JSON | 是 | NULL | 损坏照片原图相对路径数组；is_damaged=1 时至少 1 张 |
| damage_thumb_paths | JSON | 是 | NULL | 损坏缩略图相对路径数组（xlsx 内嵌用） |
| damage_desc | VARCHAR(500) | 是 | NULL | 损坏描述；is_damaged=1 时必填 |
| duplicate_ref_room | VARCHAR(64) | 是 | NULL | 同批次跨房间重复时：对方房间名 |
| duplicate_ref_record_id | BIGINT UNSIGNED | 是 | NULL | 同批次跨房间重复时：最早一条同编号记录 |
| dup_handle_status | VARCHAR(16) | 否 | `'pending'` | **v0.3 新增（F-23，PRD 9.9）**：pending / relabeled / resolved；默认 pending；仅 `duplicate_code + pending` 进待办 |
| dup_handle_remark | VARCHAR(255) | 是 | NULL | **v0.3 新增**：重复处理备注（≤255，PRD 8.1） |
| dup_handle_by_name | VARCHAR(64) | 是 | NULL | **v0.3 新增**：处理人（队长/行政，操作带入） |
| dup_handle_at | DATETIME | 是 | NULL | **v0.3 新增**：处理时间；置回 pending 时置 NULL |
| ocr_raw_text | TEXT | 是 | NULL | v0.4 起识别路径只保留连续十位数字候选；手动补录可为空 |
| retry_count | INT | 否 | 0 | 橙分支重拍次数；手动建记录时由前端带入（到 3 开放手动入口） |
| is_deleted | TINYINT(1) | 否 | 0 | 软删除标记 |
| deleted_by_name | VARCHAR(64) | 是 | NULL | 删除人（提交前本人、提交后队长） |
| deleted_at | DATETIME(6) | 是 | NULL | 删除时间；微秒精度，配合 dedup_key 保证每次软删除值唯一 |
| dedup_key | DATETIME(6) | 是 | 自动生成 | **STORED 生成列**，`IFNULL(deleted_at,'1970-01-01 00:00:00.000000')`，由数据库维护、ORM 不写入；参与去重唯一索引（见下） |
| shot_at | DATETIME | 否 | — | 拍照时刻（服务端以接收时刻为准，或前端 EXIF/提交时刻，一期用服务端接收时刻） |
| submitted_at | DATETIME | 是 | NULL | 房间提交时回写；未提交为空 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | 创建时间 |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | 更新时间 |

> 相对 PRD 8.1 的补充列：`tag_thumb_path`、`damage_thumb_paths`（缩略图路径，PRD 要求缩略图用于 H5 清单与 xlsx 内嵌，必须有地方持久化）；其余字段与 PRD 完全一致。

索引/约束：

- PRIMARY KEY (`record_id`)
- **编号去重唯一索引**：UNIQUE KEY `uk_record_dedup` (`batch_id`, `room_id`, `asset_no`, `dedup_key`)
  - **为何不直接用 `deleted_at`**：MySQL 唯一索引中多个 NULL 视为互不相等，若索引末列为 `deleted_at`，则有效记录（`deleted_at IS NULL`）之间不冲突，"有效记录唯一"约束形同虚设（已实测复现）。改用 STORED 生成列 `dedup_key = IFNULL(deleted_at,'1970-01-01 00:00:00.000000')`：
  - 有效记录 `deleted_at IS NULL` → `dedup_key` 恒为固定常量 `1970-01-01`，同批次同房间同编号只有一条能落库 → 硬拦截有数据库兜底；
  - 软删除后 `deleted_at` 非空（微秒精度几乎不可能相同）→ `dedup_key` 变为删除时刻，同编号可重新入账；多条历史软删除记录因 dedup_key 不同而共存；
  - 无码记录 `asset_no IS NULL`：MySQL 唯一索引中 NULL 彼此不冲突，无码记录仍可多行、不会被误拦；
  - 应用层先查返回带缩略图的友好 409，IntegrityError 再兜底（architecture 6.2/6.3）。该方案与 room_claim 的 `active_key` 生成列同构。
- KEY `idx_record_room_list` (`batch_id`, `room_id`, `is_deleted`) —— 本房间清单/统计。
- KEY `idx_record_batch_asset` (`batch_id`, `asset_no`) —— 同批次跨房间查重、重复编码分组导出。
- KEY `idx_record_asset` (`asset_no`) —— 跨批次同编号提示。
- KEY `idx_record_photographer` (`photographer_name`, `batch_id`) —— 拍照人筛选、"我的"记录。
- KEY `idx_record_status` (`batch_id`, `status`) —— 无码/重复码/uncertain 筛选、待补录。
- KEY `idx_record_dashboard` (`batch_id`, `room_id`, `is_deleted`, `submitted_at`) —— 看板计数与提交状态推导。
- KEY `idx_record_damaged` (`is_damaged`) —— 损坏清单（实际按批次+房间过滤时可与 idx_record_dashboard 配合，单列索引服务全批次损坏导出）。
- KEY `idx_record_dup_handle` (`batch_id`, `dup_handle_status`) —— **v0.3 新增**：待办工作台重复编码类（`status=duplicate_code AND dup_handle_status='pending'`，与 idx_record_status 配合）。
- KEY `idx_record_shot_at` (`shot_at`) —— 清单按拍摄时间排序。

> **v0.3 批次级联软删（F-02 4.7）对本表的影响**：非空批次 force=1 删除时，该批全部有效记录在同一事务内 `is_deleted=1, deleted_at=now, deleted_by_name=操作者`；`dedup_key` 生成列随 deleted_at 自动变化，释放同房同编号唯一约束。软删记录不进任何列表/看板/台账/导出（与既有误拍软删同口径）。

---

## 6. `asset_type_dict` 资产类型字典表（PRD 8.5）

| 字段 | 类型 | 可空 | 默认 | 注释 |
|---|---|---|---|---|
| dict_id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| type_name | VARCHAR(64) | 否 | — | 类型名称，同名唯一 |
| source | VARCHAR(16) | 否 | `'user'` | preset / user（PRD 8.5） |
| created_by_name | VARCHAR(64) | 是 | NULL | 用户新增人；预置项为空 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | 新增时间 |
| enabled | TINYINT(1) | 否 | 1 | 停用后下拉不显示，历史记录不受影响 |
| merged_to_dict_id | BIGINT UNSIGNED | 是 | NULL | **架构补充列**：合并目标字典项 id；未合并为 NULL。用于 F-16「合并后保留映射」 |

索引/约束：

- PRIMARY KEY (`dict_id`)
- UNIQUE KEY `uk_dict_type_name` (`type_name`)
- KEY `idx_dict_enabled` (`enabled`, `source`)

合并口径（F-16）：

- 例：把"视频采集器"合并到"采集卡"：被合并项 `enabled=0`、`merged_to_dict_id=采集卡的 dict_id`；
- 设备记录的 `asset_type` 是**字符串快照**（不设外键），合并不回写历史记录，历史导出保持原值；合并仅影响今后下拉与统计口径；若行政要求历史统一口径，属需求变更，二期用台账功能解决。
- 该列是对 PRD 8.5「合并后保留映射」一句话约束的落地补充，未新增表。

---

## 7. 外键关系与级联策略

```sql
ALTER TABLE room_claim
  ADD CONSTRAINT fk_claim_batch FOREIGN KEY (batch_id) REFERENCES stocktake(batch_id),
  ADD CONSTRAINT fk_claim_room  FOREIGN KEY (room_id)  REFERENCES room(room_id);

ALTER TABLE device_record
  ADD CONSTRAINT fk_record_batch  FOREIGN KEY (batch_id) REFERENCES stocktake(batch_id),
  ADD CONSTRAINT fk_record_room   FOREIGN KEY (room_id)  REFERENCES room(room_id),
  ADD CONSTRAINT fk_record_dupref FOREIGN KEY (duplicate_ref_record_id)
      REFERENCES device_record(record_id);

ALTER TABLE asset_type_dict
  ADD CONSTRAINT fk_dict_merged FOREIGN KEY (merged_to_dict_id)
      REFERENCES asset_type_dict(dict_id);

ALTER TABLE host_photo
  ADD CONSTRAINT fk_host_photo_batch FOREIGN KEY (batch_id) REFERENCES stocktake(batch_id),
  ADD CONSTRAINT fk_host_photo_room  FOREIGN KEY (room_id)  REFERENCES room(room_id);
```

- 一律 **RESTRICT（默认），不做 ON DELETE CASCADE**：
  - 批次/房间不允许因误操作连带删除历史记录；
  - 房间有记录时物理删除在应用层就被拒绝（`409 / code=4093`），FK RESTRICT 是第二道防线；
  - 房间停用（enabled=0）不触发任何级联，历史记录、历史群消息、历史导出完全不受影响（PRD F-17）；
  - 改派只改 room_claim，device_record 拍照人字段保持实际拍摄人（PRD F-13）；
  - **v0.3 批次删除（F-02）不走数据库级联**：空批次物理删除前应用层确认无有效记录/认领（因此不触发 FK RESTRICT）；非空批次只做**应用层事务内的级联软删**（批次 is_deleted=1、记录 is_deleted=1、认领 status='released'），所有行仍在库中，FK RESTRICT 不介入、数据可由管理员恢复。
- 冗余字段理由（`room_name_snapshot / room_no / room_type / floor / batch_type`）：
  - 房间改名/改类型后**历史记录与历史导出、历史群消息保持提交/拍摄时口径**，不随主数据变化；
  - 导出与看板高频查询免连房间表；
  - `room_name_snapshot` 在**提交时**写入（未提交页面实时取 room.room_name）；`room_no/room_type/floor` 在**建记录时**快照（这三项的历史变更不在 PRD 快照要求内，若提交前被修改，再提交时随快照刷新逻辑一并刷新，由后端工程师在提交事务中实现）。

---

## 8. 种子数据（迁移 0002 写入）

### 8.1 预置房间（84 间，全部 live_room、enabled=1）

| 楼层 | 号段 | 数量 | floor | room_type | room_no |
|---|---|---|---|---|---|
| 71 楼 | 7101–7122 | 22 | 10 | live_room | 与 room_name 相同 |
| 72 楼 | 7201–7231 | 31 | 15 | live_room | 同上 |
| 73 楼 | 7332–7362 | 31 | 16 | live_room | 同上 |

- 每个房间 `room_name=room_no=号段数字字符串`（如 `'7208'`），`enabled=1`，`owner_store_manager/remark=NULL`；
- 号段含跳号（PRD Q-01：业务标称 28/19 间但号段 31 个），**全量预置并启用**，管理员通过 F-17 批量勾选停用跳号；
- 库房、其他区域一期**不预置**（Q-31：管理员后台新增）。

### 8.2 预置资产类型（11 项，source=preset、enabled=1、created_by_name=NULL）

```
补光灯、相机、镜头、采集卡、监视器、支架、麦克风、路由器、灯罩、散热器、观摩台
```

插入顺序固定（dict_id 1~11 仅随插入顺序，业务逻辑不得依赖具体 id）。

### 8.3 不预置的数据

- 批次、认领、设备记录：无；
- 店长负责关系：无（Q-04 店长自填 / 管理员维护）；
- 库房：无（Q-31）。

---

## 9. Alembic 迁移规划

### 9.1 迁移文件划分（取舍说明）

- **0001_create_tables**：创建全部 5 张表、全部索引、外键、生成列；不写任何数据。
  - 理由：结构与数据分离，结构迁移失败时不会留下半成品种子；DBA review 结构清晰。
- **0002_seed_data**：幂等写入 84 个预置房间 + 11 个预置类型。
  - 幂等做法：先按 `room_name` / `type_name` 查询存在性再插入（或 `INSERT ... WHERE NOT EXISTS`），保证迁移重复执行/部分执行后重跑不产生重复；
  - 预置数据用**显式 INSERT 语句**而不是 ORM，避免后续模型变动影响历史迁移回放。
- **0003_v03_batch_device_admin（v0.3）**：stocktake 加 `batch_maps`/`is_deleted`/`deleted_at`/`active_key` 并改造唯一约束；device_record 加 `dup_handle_status`/`dup_handle_remark`/`dup_handle_by_name`/`dup_handle_at` 与索引；含可回退 downgrade，完整设计见 9.3。
- **0004_v031_room_force_delete（v0.3.1）**：room 加 `is_deleted`/`deleted_at`/`active_key` 并把 `uk_room_name` 由单行改为 `(room_name, active_key)`，支持房间 all_history 级联软删与删除后同名重建；含可回退 downgrade，完整设计见 9.4。
- **0005_host_photos_and_legacy_cleanup（v0.4）**：新建 `host_photo`；删除 `room_claim.zone_color`、`device_record.zone_color`、`stocktake.batch_maps`；含恢复旧列结构的 downgrade，完整设计见 9.5。
- 取舍：也可以一个迁移内完成建表+种子，但分成两个更利于内网上线时让 DBA 先审核 DDL、再执行数据初始化，且失败定位清楚。

### 9.2 启动时自动迁移与幂等

- backend 容器启动命令：`alembic upgrade head && uvicorn ...`（compose 已配置）；
- Alembic 版本表保证已执行迁移不重复执行；0002 自身再做幂等，双保险；
- 单 worker 部署无并发迁移问题；若将来多副本启动，需改为一次性 init job（一期不涉及）。

### 9.3 迁移 0003：v0.3 批次地图/批次软删/重复处理（新增，可落地）

- 文件：`alembic/versions/0003_v03_batch_device_admin.py`，`revision = "0003"`、`down_revision = "0002"`（已核实 0002 为 `0002_seed_data.py`，revision id "0002"）；
- **不新建表**；只改 stocktake、device_record 两张表；模型（`app/db/models/stocktake.py`、`device_record.py`）必须与本迁移逐字一致，保证 `alembic check` 零漂移。

#### 9.3.1 upgrade（SQL 表达，Alembic 用 op.* 等价实现；分步执行避免同条 ALTER 内引用与索引耦合）

```sql
-- ① stocktake：数据列（JSON 与软删标记）
ALTER TABLE stocktake
  ADD COLUMN batch_maps JSON NULL AFTER closed_at,
  ADD COLUMN is_deleted TINYINT(1) NOT NULL DEFAULT 0 AFTER batch_maps,
  ADD COLUMN deleted_at DATETIME NULL AFTER is_deleted;

-- ② stocktake：生成列（依赖 is_deleted，必须在其之后）
ALTER TABLE stocktake
  ADD COLUMN active_key TINYINT UNSIGNED
    GENERATED ALWAYS AS (CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END) STORED
    AFTER deleted_at;

-- ③ stocktake：唯一约束改造（旧两行唯一 → 含锚点的三行唯一）
ALTER TABLE stocktake DROP INDEX uk_stocktake_date_type;
ALTER TABLE stocktake
  ADD UNIQUE KEY uk_stocktake_date_type (batch_date, batch_type, active_key);

-- ④ device_record：重复编码处理四字段（排在 duplicate_ref_* 之后、ocr_raw_text 之前）
ALTER TABLE device_record
  ADD COLUMN dup_handle_status VARCHAR(16) NOT NULL DEFAULT 'pending'
    AFTER duplicate_ref_record_id,
  ADD COLUMN dup_handle_remark VARCHAR(255) NULL AFTER dup_handle_status,
  ADD COLUMN dup_handle_by_name VARCHAR(64) NULL AFTER dup_handle_remark,
  ADD COLUMN dup_handle_at DATETIME NULL AFTER dup_handle_by_name;

-- ⑤ device_record：待办重复处理筛选索引
ALTER TABLE device_record
  ADD KEY idx_record_dup_handle (batch_id, dup_handle_status);
```

要点：

- 现有数据 `is_deleted` 全部默认 0 → active_key 全部计算为 1；旧库已有数据满足"同日期同类型唯一"，③ 重建唯一索引不会冲突；
- 0001 建表的 stocktake 模型/DDL 历史文件**不改写**（迁移只前进），stocktake 的目标结构以本文件第 2 节 + 模型为准；
- 生成列在 Alembic 中用 `op.execute("ALTER TABLE ... ADD COLUMN active_key ... STORED")` 显式 SQL 表达（autogenerate 对生成列不可靠，9.4 流程要求人工 review）；模型侧用 SQLAlchemy `Computed("CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END", persisted=True)` 声明，与 room_claim.active_key 写法保持一致；
- ③ 是 DROP 再 ADD 同名索引，迁移过程中有短暂无唯一约束窗口；内网低并发、部署期无写入，可接受；如需更稳，可先 ADD 新名唯一索引再 DROP 旧索引（但模型索引名需同步改名，一期不采用，避免双索引维护）。

#### 9.3.2 downgrade（可回退，严格按"先约束、后列、先生成列后普通列"的逆序）

```sql
-- ① device_record 索引与字段
ALTER TABLE device_record DROP INDEX idx_record_dup_handle;
ALTER TABLE device_record
  DROP COLUMN dup_handle_at,
  DROP COLUMN dup_handle_by_name,
  DROP COLUMN dup_handle_remark,
  DROP COLUMN dup_handle_status;

-- ② stocktake 唯一约束恢复为旧形态
ALTER TABLE stocktake DROP INDEX uk_stocktake_date_type;
ALTER TABLE stocktake ADD UNIQUE KEY uk_stocktake_date_type (batch_date, batch_type);

-- ③ stocktake 生成列与数据列（生成列先于其依赖列删除）
ALTER TABLE stocktake DROP COLUMN active_key;
ALTER TABLE stocktake
  DROP COLUMN deleted_at,
  DROP COLUMN is_deleted,
  DROP COLUMN batch_maps;
```

回退注意：

- ② 恢复旧两行唯一索引时，若库中存在同日期同类型的多条软删批次（is_deleted=1），将因键冲突而失败；回退前 DBA 需确认无此数据（一期场景：刚迁移未上线删除功能时可安全回退；已使用删除功能后，回退属于数据处置，须先清理软删批次并留存记录）；
- 降级会丢失 batch_maps 与 dup_handle_* 数据，演练在测试库进行；
- 生产遵循 deployment.md 4.5：默认只向前修复，downgrade 由后端工程师按预案执行。

#### 9.3.3 零漂移与测试要求

- 迁移落地后本地与 CI 跑 `alembic check`（模型与库结构一致，无 diff）；
- 现有一期 **91 个测试全部不受影响**（新增列均有默认值、旧唯一索引对未删除数据等价）；新增能力以追加测试覆盖：4095/4096、删除后重建（AT-89）、级联软删事务回滚、地图增删、dup_handle 流转、待办口径；
- 模型新增字段示例（沿用现有 Mapped/mapped_column 风格；同步改 model 与 Pydantic 签名，详见 architecture.md）：

```python
# stocktake.py（from sqlalchemy import Computed, JSON, SmallInteger, ...; from sqlalchemy.dialects.mysql import TINYINT as MyTINYINT）
batch_maps: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
is_deleted: Mapped[int] = mapped_column(
    SmallInteger, nullable=False, server_default="0", default=0
)
deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
active_key: Mapped[Optional[int]] = mapped_column(
    MyTINYINT(unsigned=True),
    Computed("CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END", persisted=True),
    nullable=True,
)
# __table_args__：
#   UniqueConstraint("batch_date", "batch_type", "active_key", name="uk_stocktake_date_type")
# Computed 表达式与 room_claim.active_key 同风格（无外层括号、persisted=True），
# 零漂移以实际 MySQL 反射 DDL 为准（TINYINT UNSIGNED）。

# device_record.py
dup_handle_status: Mapped[str] = mapped_column(
    String(16), nullable=False, server_default="pending", default="pending"
)
dup_handle_remark: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
dup_handle_by_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
dup_handle_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
# Index("idx_record_dup_handle", "batch_id", "dup_handle_status")
```

### 9.4 迁移 0004：v0.3.1 房间强制级联软删（新增，可落地）

- 文件：`alembic/versions/0004_v031_room_force_delete.py`（文件名以实际为准），`revision = "0004"`、`down_revision = "0003"`；
- **不新建表、不改其他表**；只改 `room` 一张表；模型 `app/db/models/room.py` 必须与本迁移逐字一致，保证 `alembic check` 零漂移。
- 业务来源：F-17 增补——管理员可对有记录/认领的房间强制删除，并由管理员在删除时选择范围（仅当前批次 / 全部历史，见 api-contract 5.7）。其中 `all_history` 需要房间软删并允许删除后重建同名房间，故复用 stocktake/room_claim 的 `active_key` 模式。

#### 9.4.1 upgrade（SQL 表达，Alembic 用 op.* 等价实现；分步执行）

```sql
-- ① room：软删数据列
ALTER TABLE room
  ADD COLUMN is_deleted TINYINT(1) NOT NULL DEFAULT 0 AFTER enabled,
  ADD COLUMN deleted_at DATETIME NULL AFTER is_deleted;

-- ② room：生成列（依赖 is_deleted，必须在其之后）
ALTER TABLE room
  ADD COLUMN active_key TINYINT UNSIGNED
    GENERATED ALWAYS AS (CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END) STORED
    AFTER deleted_at;

-- ③ room：唯一约束改造（旧 room_name 单行唯一 → 含锚点的两行唯一）
ALTER TABLE room DROP INDEX uk_room_name;
ALTER TABLE room ADD UNIQUE KEY uk_room_name (room_name, active_key);
```

要点：

- 现有房间 `is_deleted` 全部默认 0 → active_key 全部计算为 1；旧库 room_name 本就唯一，③ 重建唯一索引不会冲突；
- 生成列在 Alembic 中用 `op.execute("ALTER TABLE room ADD COLUMN active_key ... STORED")` 显式 SQL 表达；模型侧用 `Computed("CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END", persisted=True)`（unsigned TINYINT），与 stocktake/room_claim 写法一致；
- ③ 是 DROP 再 ADD 同名索引，部署期低并发、可接受（同 9.3 取舍）。

#### 9.4.2 downgrade（可回退，严格按"先约束、后列、先生成列后普通列"的逆序）

```sql
ALTER TABLE room DROP INDEX uk_room_name;
ALTER TABLE room ADD UNIQUE KEY uk_room_name (room_name);
ALTER TABLE room DROP COLUMN active_key;
ALTER TABLE room
  DROP COLUMN deleted_at,
  DROP COLUMN is_deleted;
```

回退注意：

- 恢复旧单行唯一索引时，若已存在多条软删同名房间（is_deleted=1），将因键冲突失败；回退前须确认无此数据（与 0003 同口径）；
- 降级会丢失房间软删标记，演练在测试库进行；生产默认只向前修复。

#### 9.4.3 零漂移与测试要求

- 迁移落地后本地与 CI 跑 `alembic check`（模型与库一致）；
- 现有 v0.3 全部测试（172 个）不受影响（新增列均有默认值、旧唯一索引对未删除数据等价）；
- 追加测试覆盖：空房间 hard、非空无 force 4093 且 data 计数正确、current_batch 软删（房间仍 enabled、其他批次记录保留）、all_history 软删（房间与各批次记录/认领处置、台账/看板/详情过滤、命中 id 4040）、**删除后同名重建（active_key 等价 AT-89）**、事务回滚、scope/batch_id 非法 4000；
- 模型新增字段示例（沿用现有 Mapped 风格）：

```python
# room.py（from sqlalchemy import Computed, SmallInteger, DateTime; from sqlalchemy.dialects.mysql import TINYINT as MyTINYINT）
is_deleted: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0", default=0)
deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
active_key: Mapped[Optional[int]] = mapped_column(
    MyTINYINT(unsigned=True),
    Computed("CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END", persisted=True),
    nullable=True,
)
# __table_args__：
#   UniqueConstraint("room_name", "active_key", name="uk_room_name")
# 零漂移以实际 MySQL 反射 DDL 为准（TINYINT UNSIGNED）。
```

> 房间级联软删所需的 device_record / room_claim 字段（is_deleted/deleted_at、claim status）在 0001 已存在，本迁移不新增这两张表的列；只需在 repository 层补"按房间/按房间+批次"的级联软删与释放方法（见 architecture.md 13.13）。

### 9.5 迁移 0005：主机照片与历史颜色/地图清理（v0.4）

- 文件：`alembic/versions/0005_host_photos_and_legacy_cleanup.py`，`revision = "0005"`、`down_revision = "0004"`。
- 执行前必须用 `mysqldump --single-transaction` 备份正式全库，并复制 `backend/uploads/maps` 到项目外；恢复步骤见 `docs/upgrade-v0.4.md`。
- 地图在 v0.3 实际存储于 `stocktake.batch_maps` JSON 列，不存在独立地图表；本迁移删除真实列，不虚构 DROP TABLE。
- 先建 `host_photo` 再删旧列；downgrade 先删主机表，再恢复旧颜色列与地图 JSON 列。列结构可回滚，已删除的业务数据只能由备份恢复。

#### 9.5.1 upgrade

```sql
CREATE TABLE host_photo (
  host_photo_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  batch_id BIGINT UNSIGNED NOT NULL,
  room_id BIGINT UNSIGNED NOT NULL,
  photographer_role VARCHAR(16) NOT NULL,
  photographer_name VARCHAR(64) NOT NULL,
  photo_path VARCHAR(500) NOT NULL,
  thumb_path VARCHAR(500) NULL,
  shot_at DATETIME NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (host_photo_id),
  KEY idx_host_photo_batch_room (batch_id, room_id, shot_at),
  CONSTRAINT fk_host_photo_batch FOREIGN KEY (batch_id)
    REFERENCES stocktake(batch_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_host_photo_room FOREIGN KEY (room_id)
    REFERENCES room(room_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE room_claim DROP COLUMN zone_color;
ALTER TABLE device_record DROP COLUMN zone_color;
ALTER TABLE stocktake DROP COLUMN batch_maps;
```

#### 9.5.2 downgrade

```sql
DROP TABLE IF EXISTS host_photo;
ALTER TABLE room_claim ADD COLUMN zone_color VARCHAR(16) NULL AFTER room_id;
ALTER TABLE device_record ADD COLUMN zone_color VARCHAR(16) NULL AFTER floor;
ALTER TABLE stocktake ADD COLUMN batch_maps JSON NULL AFTER batch_name;
```

回退后旧列为空，历史颜色、地图 JSON 与主机照片不自动恢复；需要数据时必须按备份恢复预案处理。正式 downgrade 前仍须再次备份当前库。

### 9.6 后续模型变更流程

1. 改 `app/db/models/` 模型；
2. 本地 `alembic revision --autogenerate -m "描述"` 生成迁移；
3. **人工 review 生成内容**（autogenerate 对 JSON 列、生成列、索引名可能误判，必须核对；0003/0004 的生成列与唯一索引改造及 0005 的清理须手写 SQL 后再与模型核对）；
4. 同步修改 `database.md` 与 `api-contract.md`，通知后端/前端/测试三方；
5. 禁止手工改已发布迁移；需要修正时新增迁移。

---

## 10. 文字 ER 关系与典型查询

- 一个 `stocktake` 下有多个 `room_claim`（1:N）、多个 `device_record`（1:N）与多个 `host_photo`（1:N）；
- 一个 `room` 在不同批次下有多条 `room_claim`（1:N，含 reassigned 历史）、跨批次多条 `device_record`（1:N）与多条 `host_photo`（1:N）；
- `device_record.duplicate_ref_record_id` 自引用本表（N:1 同编号最早记录）；
- `asset_type_dict.merged_to_dict_id` 自引用（合并目标）；
- device_record 与 asset_type_dict **不建外键**：asset_type 存手填字符串，手填项可能在字典沉淀之前就已落库；
- 看板"房间清点状态"由 room 左连 active claim 与该批次记录聚合得到（口径见 architecture 7.1）：
  - 无 active claim → unclaimed；有 claim 且有效记录存在 submitted_at NULL → claimed；全部已提交且无 need_recheck → submitted；全部已提交且有 need_recheck=1 → submitted_recheck。

### 典型查询的索引命中（举例）

| 场景 | 过滤条件 | 命中索引 |
|---|---|---|
| 本房间清单 | batch_id=? AND room_id=? AND is_deleted=0 ORDER BY shot_at | idx_record_room_list + idx_record_shot_at |
| 同房间硬拦截查重 | batch_id=? AND room_id=? AND asset_no=? AND is_deleted=0 | uk_record_dedup（前 3 列前缀）+ 数据库唯一约束兜底 |
| 同批次跨房间查重 | batch_id=? AND asset_no=? AND room_id<>? | idx_record_batch_asset |
| 跨批次提示 | asset_no=? AND batch_id<>? | idx_record_asset |
| 看板计数 | batch_id=? GROUP BY room_id | idx_record_dashboard（批次列表先经 stocktake.is_deleted=0 过滤） |
| 损坏清单 | batch_id=? AND is_damaged=1 | idx_record_damaged（配合批次） |
| 待办-重复编码（v0.3） | batch_id=? AND status='duplicate_code' AND dup_handle_status='pending' | idx_record_status + idx_record_dup_handle |
| 台账跨批次搜索（v0.3） | asset_no LIKE ? 或 asset_name LIKE ?，is_deleted=0，批次 is_deleted=0 | idx_record_asset / idx_record_batch_asset + join stocktake |
| 后台房间筛选 | enabled=? AND room_type=? AND floor=? | idx_room_filter |
| 并发认领 | batch_id=? AND room_id=? 仅一条 active | uk_claim_active |
| 房间主机照片/导出 | batch_id=? AND room_id=? ORDER BY shot_at | idx_host_photo_batch_room |
| 批次有效唯一/删除后重建（v0.3） | (batch_date, batch_type) 唯一、软删行不占位 | uk_stocktake_date_type（active_key 锚点） |

> **v0.3 查询过滤收口**：批次维度的所有查询（4.1/4.2/4.3/4.4、看板、H5 批次列表、4.10 详情、待办、台账、导出）必须在 repository 层统一附加 `stocktake.is_deleted=0`；记录维度统一附加 `device_record.is_deleted=0`（一期已收口）；认领维度只取 `room_claim.status='active'`。级联软删后，数据行仍在但三处过滤同时生效，各处默认不显示。
