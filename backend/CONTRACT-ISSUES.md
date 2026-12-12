# 契约/文档矛盾与处理记录

本文件记录实现过程中发现的事实源（docs/ 下 5 份冻结文档）自相矛盾、与运行时行为不符之处，
以及对应的处理方式。**docs/ 只读，未擅自修改任何冻结内容；发现矛盾不擅自发挥，先按字面实现，
问题与建议在此沉淀，阶段性汇报 MainAgent 裁定。**

---

## ✅ MainAgent 评审裁定（2026-10-18，已全部落地）

| # | 问题 | 裁定 | 落地位置 |
|---|---|---|---|
| #1 | `uk_record_dedup` 末列 `deleted_at` 为 NULL，MySQL 唯一索引对有效记录不生效 | **采纳建议方案**：新增 STORED 生成列 `dedup_key=IFNULL(deleted_at,'1970-01-01 00:00:00.000000')`，唯一索引改 `(batch_id,room_id,asset_no,dedup_key)`；无码记录 asset_no 为 NULL 仍可多行 | 迁移 `0001`、模型 `device_record.py`、`docs/database.md`；新增 3 个回归测试（test_dedup.py，91 passed），alembic check 零漂移 |
| #2 | 零记录房间提交错误码未定义 | **维持 4000 拦截**（现场决议"空房间不清点"）；看板空房间保持 unclaimed | `docs/api-contract.md` 9.3 已补空房间行为 |
| #3 | 8.4 黄确认响应缺 duplicate / cross_batch_warning | **采纳超集实现**：返回 8.1 上传响应超集（含 duplicate、cross_batch_warning），前端复用同一套卡片逻辑 | `docs/api-contract.md` 8.4 已补 |
| #4 | daily 看板 room_state 四态口径未定义 | **采纳按房间聚合实现**：无记录 unclaimed / 有未提交 claimed / 全提交 submitted(_recheck)；daily 按记录拍照人聚合 claimer_name | `docs/api-contract.md` 10.1 已补推导口径 |
| #5 | 8.2 手动建记录 branch=green、code_type=manual | **备案认可**（契约原文"返回结构同绿分支"，branch 枚举无 manual） | `docs/api-contract.md` 8.2 已注明 |

另：识别参数（解码 0/90、检测长边 1280、4.5s 兜底预算、裁剪复核 CROP_PAD=4、竖排系数 1.4、
阈值 0.85/0.60）与依赖版本（numpy 2.1、opencv-contrib-python 4.10.0.84、paddlepaddle 3.0.0 /
paddleocr 3.0.3 / paddlex 3.0.3、模型名 PP-OCRv5_mobile / PP-LCNet_x1_0_textline_ori）已据
SETUP-NOTES.md 实测结果回写 `docs/architecture.md` 3.2/3.4、`docs/deployment.md` 4.2/6.3。

---

## #1 `uk_record_dedup` 无法对“有效记录”提供数据库硬兜底（database.md 5 / 索引）

- **冻结定义**：`UNIQUE KEY uk_record_dedup (batch_id, room_id, asset_no, deleted_at)`，
  database.md 第 162–166 行声称：
  - 有效记录（`deleted_at IS NULL`）在同批次同房间同编号上唯一，“硬拦截有数据库兜底”；
  - 软删除后 `deleted_at` 非空（微秒唯一），同编号可重新入账；
  - 无码记录 `asset_no IS NULL` 不判重（NULL 互不冲突）。
- **实际行为（MySQL 8.0.29 实测）**：MySQL 唯一索引对任一列含 NULL 的行均视为不重复
  （NULL 互不相等）。有效记录 `deleted_at` 恰为 NULL，因此两行
  `(batch_id, room_id, 相同 asset_no, NULL)` **不会触发唯一约束**，第 163 行的“硬拦截”不成立。
  同批次同房间同编号的重复拍摄只能靠应用层查重拦截（tmp_probe 已复现并记录）。
- **当前处理（严格遵守冻结 DDL）**：
  - 表结构、索引名、索引列与 database.md 逐字一致，未增加/替换任何列；
  - 阶段 4 的 `dedup_service` 作为查重主路径，在绿/黄确认/手动/改编号四处统一调用，
    必须在事务内对同批次同房间同编号且 `deleted_at IS NULL` 做存在性检查，返回 4090；
  - 异常处理器仍保留 `uk_record_dedup → 4090` 映射（软删除时刻、以及其他不经过
    常规路径的并发写入仍可能命中，且不增加成本）。
- **建议方案（需文档 owner 裁定后才能改）**：新增一个 STORED 生成列，例如
  `dedup_key DATETIME(6) GENERATED ALWAYS AS (IFNULL(deleted_at, '1970-01-01 00:00:00.000000')) STORED`
  （有效记录锚点为固定常量、软删除记录锚点为唯一微秒值），唯一索引改为
  `(batch_id, room_id, asset_no, dedup_key)`；注意 `asset_no` 为 NULL 的无码记录仍可多行
  （NULL 互不冲突），与现状一致。此方案会改动冻结表结构，需 MainAgent 与文档 owner 确认。

## #2 零记录房间提交（9.3）的错误码契约未定义

- **冻结定义**：api-contract 9.3 只规定了 force=false 且有未处理项 → 4001、权限不符 → 4030、
  批次 closed → 4230，未规定房间一条记录都没有时提交的行为。
- **依据**：architecture 7.1 规定 N≥1 才生成消息文案（空房间不用清点）。
- **当前处理**：`POST /rooms/{id}/submit` 对零记录房间返回 **4000**（message："房间还没有清点记录，无法提交"）；
  9.2 预览为纯生成，不拦截空房间，输出"无异常"文案（N=0），不影响实际提交。
- **待裁定**：若产品希望空房间也允许提交（看板进入 submitted 态），需要文档 owner 明确
  空房间是否生成文案、看板 room_state 如何推导；暂按 4000 拦截。

## #3 8.4 黄确认成功后的跨房间/跨批次查重结果在响应中未定义

- **冻结定义**：api-contract 8.4 规定确认成功后"返回 DeviceRecord DTO"，未列出
  8.1 绿分支响应中的 `duplicate` 与 `cross_batch_warning` 字段；但同节明确要求确认时
  重新执行三级查重（cross_room/cross_batch 同 8.1）。
- **当前处理**：确认成功响应以 DeviceRecord DTO 为主体，**超集附加** `duplicate`（跨房间时）
  与 `cross_batch_warning`（跨批次时为 true）两个键，与 8.1 绿分支字段同名同义，
  不改变 DTO 既有字段，前端可按 8.1 同样逻辑提示。
- **待裁定**：若前端不需要该提示，可忽略超集键；若契约要求严格 DTO，则需文档确认移除。

## #4 daily 批次看板的 room_state 推导口径未定义

- **冻结定义**：api-contract 10.1 规定传 daily 批次 id 时无认领维度、claimer_name 按记录
  拍照人聚合，但 room_state 四态（unclaimed/claimed/submitted/submitted_recheck）是围绕
  认领 + submitted_at 定义的，daily 无认领时四态如何取值未说明。
- **当前处理**：daily 行以"该房间当天是否有记录"替代认领维度——无记录为 unclaimed，
  有记录但存在未提交记录为 claimed，全部提交为 submitted（need_recheck=1 时
  submitted_recheck）；zone_color 恒为 null，claimer_name 取该房间记录中
  photographer_name 的聚合值（多人时取最早一条的拍照人）。
- **待裁定**：需产品确认 daily 看板是否需要"按拍照人分行"或保持按房间聚合；
  当前按房间聚合实现。

## #5 8.2 手动建记录响应的 branch 取值（已按契约原文处理，仅备案）

- api-contract 8.2 明确"返回结构同绿分支"，而 branch 枚举只有 green/yellow/orange
  （无 manual）。当前实现 8.2 响应 `branch="green"`，record 的 `code_type/confidence`
  为 manual；8.3 无码登记返回纯 DeviceRecord DTO（无 branch 字段）。与契约字面一致，
  仅记录该取值决定，便于前端对接。
