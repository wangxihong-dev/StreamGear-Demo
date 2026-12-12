# AT-01 ~ AT-76 后端自查表（阶段 5）

对照文档：`docs/PRD.md` 第 15.1 / 15.2 节（v0.2）。
自查日期：2026-10-18；分支：`feature/backend`；后端提交：阶段 0~4（含 ead27aa）+ 阶段 5 单测。

## 状态说明

| 标记 | 含义 |
|---|---|
| ✅ 通过 | 后端可独立验证：接口/服务/数据已实现，由 88 个 pytest 单测、61 项接口冒烟或真实 OCR 端到端冒烟验证通过 |
| 🔀 待联调 | 后端能力已就位，验收点的交互/视觉在 H5/PC 前端，需前后端联调确认 |
| ➖ 前端项 | 纯前端行为，无后端逻辑（如本地缓存、弹窗样式、键盘类型） |

验证手段缩写：
- **单测**：`backend/tests/` 下 10 个测试文件、88 个用例（`pytest tests/ -q` 全绿）；
- **冒烟**：tmp_smoke.py 61 项接口冒烟（临时脚本，不入库）、tmp_smoke_rec.py 真实 OCR 端到端冒烟；
- **评测**：`scripts/eval_recognition.py` 对 26 张真实样本（绿 18/黄 7/橙 1，绿+黄 96.2%，P95 2054ms）。

## 15.1 v0.1 既有验收项

| 编号 | 验收点 | 状态 | 后端证据 / 联调说明 |
|---|---|---|---|
| AT-01 | 未填姓名进入被拦截 | 🔀 | 后端所有写接口对 photographer_name/operator_name 做 min_length=1 校验，Pydantic 422 统一收敛为 4000（单测已覆盖 422→4000 链路）；"进入首页拦截"为前端 |
| AT-02 | 身份+姓名进入并贯穿记录 | ✅ | 每条记录落 photographer_role/photographer_name/zone_color（见上传/手动/无码接口）；接口冒烟全链路携带 |
| AT-03 | 再次打开自动带出身份姓名 | ➖ | 本地缓存，纯前端 |
| AT-04 | 全流程无账号密码验证码（H5） | ✅ | H5 接口无鉴权；仅后台固定口令（13.1）；无任何鉴权框架 |
| AT-05 | 一键创建当天批次、重复点击幂等 | ✅ | 4.2 幂等创建依赖 uk_stocktake_date_type；冒烟重复创建返回同一批次 |
| AT-06 | 当天无批次时进入无报错 | 🔀 | 4.1 当日批次查询返回 null（不报错），H5 入口提示为前端 |
| AT-07 | 技术首页默认选中当天集中批次 | 🔀 | 4.1 数据已提供；"默认选中"为前端 |
| AT-08 | 结束批次后不可认领/提交，历史只读 | ✅ | 4.4 + 所有写操作 `require_open`→4230；单测 test_claims/test_submit 均断言 4230；冒烟通过 |
| AT-09 | 选颜色勾选房间生成认领 | ✅ | 6.1；单测 test_claims::test_claim_ok |
| AT-10 | 已认领房间置灰显示认领人 | 🔀 | 5.1/6.2 返回 active 认领人与颜色；置灰为前端 |
| AT-11 | 并发认领同一房间后到者失败 | ✅ | 6.1 保存点 + uk_claim_active 兜底→4091；单测 test_claim_partial_conflict / test_claim_all_conflict_4091 / test_uk_claim_active_violation_maps_4091 |
| AT-12 | 无地图图片/画圈/涂色功能 | ➖ | 前端功能边界；后端无任何地图字段 |
| AT-13 | 同批次可多次追加认领 | ✅ | 6.1 追加走同一接口；单测 test_claim_ok 两房间+追加逻辑 |
| AT-14 | 未认领房间进入拍照被拦截 | ✅ | `permission_service.assert_room_photograph`：非本人认领→4030；店长非 owner→4030；冒烟通过 |
| AT-15 | 店长首次选房保存（含库房）、下次带出 | ✅ | 7.1/7.2 全量覆盖保存返回 overwritten；冒烟通过 |
| AT-16 | 店长无批次无颜色，记录归 daily | ✅ | 写入时 daily 批次懒创建（batch_type=daily，claim_type=self）；冒烟验证 daily 懒创建 |
| AT-17 | 集中盘点期间店长自查照常开放 | ✅ | 两条线按 batch_id 隔离，认领/颜色校验仅对 full_zone 生效；冒烟同库并存 |
| AT-18 | 单房间连续拍摄不少于 50 张 | 🔀 | 接口无状态、支持连续调用；50 张连续压测未做，建议联调时在部署机验证；线程模型/单 worker 已按 architecture 第 5 节实现 |
| AT-19 | 3 秒内出现识别中/结果，无白屏 | 🔀 | 评测 P95 2054ms（成功路径）；"识别中"动效为前端 |
| AT-20 | 相册选照识别入账 | 🔀 | 上传接口只收图片字节流，拍照/相册同一入口；相册选择器为前端 |
| AT-21 | 记录自动携带房间/拍照人/时间/批次/颜色 | ✅ | 建记录时写入批次、房间、role/name、shot_at、zone_color；单测与冒烟断言 |
| AT-22 | 弱网失败不丢片、无半截记录 | ✅ | 事务边界：临时文件→识别→同事务插记录→提交后 os.replace；橙/409/异常均删临时文件；单测 test_recognition_upload 8 例每步断言 .tmp 零残留 |
| AT-23 | 清晰条码/二维码自动解码入账 | ✅ | 绿分支建 normal 记录；评测 2091070414(barcode)、2091082154(qrcode) 直出；单测 test_green_creates_record_and_moves_file |
| AT-24 | A 型标签类型/品牌/SKU 自动带出 | ✅ | extract A 型字段提取；SETUP-NOTES 第 15 节抽查记录；前端"可直接改"为联调 |
| AT-25 | 绿分支编号可改并重新查重 | ✅ | 8.6 改编号走 dedup_service；冒烟 4030/admin 编辑、同号重查 |
| AT-26 | 黄分支确认/修改后入账且 code_type=manual | ✅ | 8.4 仅 uncertain 可调，确认后 code_type=manual、confidence=manual 并重查重；单测 test_yellow_draft_then_confirm；真实 OCR 冒烟金贝样本 |
| AT-27 | 橙分支显示重拍引导 | 🔀 | 后端返回 branch=orange、不建记录、503 语义正确（单测 test_orange_no_record_no_file）；引导文案/UI 为前端 |
| AT-28 | 满 3 次重拍才开放手动输入 | 🔀 | 后端按 PRD"不硬拦"原则：8.2 接收 retry_count 并落库但不强制阈值，门槛由前端控制 |
| AT-29 | 手动输入 trim、不硬拦、触发查重 | ✅ | 8.2 复用 dedup；冒烟同房间 4090、跨房间 duplicate_code；trim 见单测 normalize |
| AT-30 | 无码保存三必填（照片/类型/名称） | ✅ | 8.3 缺任一返回 4000；冒烟覆盖 |
| AT-31 | 无码保存 status=no_code、红色置顶、进清单 | ✅ | 8.5 排序 uncertain/no_code/损坏置顶；12.2 无码清单；冒烟导出通过 |
| AT-32 | 倒置照片经校正后可进绿/黄 | ✅ | EXIF 校正 + 四方向解码/旋转 OCR；评测 3e7e（180°倒置）绿、多张侧躺绿/黄 |
| AT-33 | 同房间重复拍硬拦截、展示已拍记录 | ✅ | 4090 响应含 existing（缩略图/拍照人/时间/编号）；单测 test_green_same_room_4090_and_no_tmp |
| AT-34 | 同批次跨房间同编号→duplicate_code 且双方进清单 | ✅ | dedup cross_room + duplicate_ref_record_id 指向最早一条；冒烟跨房间；12.3 清单组内全收（含最早一条） |
| AT-35 | 跨批次同编号仅提示正常入账 | ✅ | dedup cross_batch 返回 warning，不建 duplicate_code；单测 test_cross_batch_warning（昨日批次） |
| AT-36 | 编号含空格 trim 后查重仍命中 | ✅ | normalize 全角空格 trim（不转大小写）；单测 test_normalize_fullwidth_space / test_extract_internal_spaces |
| AT-37 | 无码设备不触发重复校验 | ✅ | 空编号不查；单测 test_no_code_never_conflicts |
| AT-38 | 损坏标记需照片+描述 | ✅ | 8.3/8.7 条件必填，缺失 4000；冒烟覆盖 |
| AT-39 | 有码损坏 status=normal、is_damaged=1 进损坏清单 | ✅ | 8.7 正交损坏标记；12.4 损坏清单；冒烟重标/取消 |
| AT-40 | 无码且损坏 status=no_code、is_damaged=1 双清单 | ✅ | 冒烟无码+损坏登记，计数与双清单导出验证 |
| AT-41 | 手填新类型沉淀字典、可搜索 | ✅ | 11.2 新增幂等（新类型自动沉淀）、11.1 搜索；冒烟时间戳唯一名验证 |
| AT-42 | 本房间清单排序（异常置顶） | ✅ | 8.5 repository 排序 uncertain/no_code/is_damaged 置顶，其余 shot_at；冒烟验证 |
| AT-43 | 共 N 台=有效记录条数、计数一致 | ✅ | Q-30 口径；单测 test_message_templates 多例计数；8.5 统计与看板一致 |
| AT-44 | 误拍软删除：不计统计、留 deleted 标记与时间 | ✅ | 8.8 deleted_at DATETIME(6)+deleted_by_name；单测 test_soft_deleted_can_reshoot、test_dedup 计数 |
| AT-45 | 已提交 H5 无删除入口，仅 PC 可删 | 🔀 | 后端 `check_record_delete_permission`：已提交 H5→4094、admin 可删；H5 按钮隐藏为前端 |
| AT-46 | 技术×直播间文案 | ✅ | 单测 test_tech_live_template：`7101 直播间设备 / 无异常`（PRD 冻结例句） |
| AT-47 | 技术×库房文案不含"直播间" | ✅ | 单测 test_tech_storage_template：`库房 设备 / …` |
| AT-48 | 店长文案"自查：共 N 台 / 损坏 X / 无码 X" | ✅ | 单测 test_store_manager_live/storage_template 及 Q-30 计数 |
| AT-49 | 无异常房间文案含"无异常"；预览可编辑/删除 | ✅ | 无异常单测通过；9.2 预览纯生成不写态（test_preview_does_not_write_state）；"编辑/删除"前端 |
| AT-50 | 重复文案"编号X与房间重复" | ✅ | 单测 test_duplicate_message：`编号10995631与7208重复`；ref 缺失时"其他房间" |
| AT-51 | 一键复制；多房间每间一条不合并 | ✅ | 9.2 支持 room_ids 多间，逐间一条；冒烟多房预览；复制按钮为前端 |
| AT-52 | 技术/店长 Webhook 分路由、默认不 @ | ✅ | 9.4 按 role 路由两 URL；消息体不含 @；冒烟未配置分支验证 |
| AT-53 | 未配置仅复制；发送失败不影响提交、可重试 | ✅ | 9.4 始终 code=0、逐条 results、失败 success=false；提交与发送解耦（提交不自动发群）；冒烟验证 |
| AT-54 | 提交后当天本人可改、隔天 PC 补录 | ✅ | 8.6 权限分支：当天本人或 admin；隔天 H5→4094；冒烟 4030/admin 编辑 |
| AT-55 | 未处理项弹窗计数；仍提交 need_recheck=1 | ✅ | 9.1 pending、9.3 force=false→4001、force=true→need_recheck=1；单测 test_pending_counts / test_force_submit_sets_recheck / 4001 |
| AT-56 | 后台按批次/房间筛选待补录 | ✅ | 10.3 后台总览 need_recheck 筛选；冒烟通过 |
| AT-57 | 后台口令错误无法进入 | ✅ | 13.1 错误口令 4011、无/过期 token 4010；单测 test_security 4 例 + 冒烟 |
| AT-58 | 看板按房间类型筛选计数 | ✅ | 10.1 看板支持 room_type 筛选，计数由记录推导；冒烟通过 |
| AT-59 | 改派双方"我的房间"即时变化、记录保留 | ✅ | 6.3 旧行 reassigned + 新行 active；单测 test_reassign_transaction |
| AT-60 | full_zone/daily 同房间数据独立互不覆盖 | ✅ | 记录以 batch_id 隔离、查重唯一键含批次；单测 test_cross_batch_warning；冒烟两线并存 |

## 15.2 v0.2 新增验收项

| 编号 | 验收点 | 状态 | 后端证据 / 联调说明 |
|---|---|---|---|
| AT-61 | 新增库房同时出现在两个 H5 列表、带类型标签 | ✅ | 5.2 启用列表（技术视图）与 7.1 店长选房均按 room_type/启用过滤；新增即 enabled；冒烟新增房间 |
| AT-62 | 改名后新记录用新名、历史记录保留旧名快照 | ✅ | 提交时回写 room_name_snapshot；单测 test_submit_writes_snapshot_and_submitted_at；历史消息由提交时快照生成 |
| AT-63 | 停用房间不入两个 H5 列表、不可认领；历史/看板/导出不受影响 | ✅ | 5.5 启用/停用（批量）；列表只返 enabled=1；认领 5.3 校验房间存在与启用；历史按 room_id 关联；冒烟批量停用 |
| AT-64 | 有记录房间禁物理删除 | ✅ | 5.6 有记录或认领历史→4093；冒烟验证 |
| AT-65 | 无记录房间物理删除+二次确认 | 🔀 | 5.6 后端允许删除（无关联时）；二次确认弹窗为前端 |
| AT-66 | 库房可认领/拍照/提交，看板计数与导出类型正确 | ✅ | 全流程 room_type 透传；冒烟以直播间为主，库房经消息模板/导出单测覆盖；建议联调走一遍库房 UI |
| AT-67 | 库房技术/店长文案 | ✅ | 单测 test_tech_storage_template / test_store_manager_storage_template |
| AT-68 | 有码损坏口径正交（normal+is_damaged） | ✅ | 同 AT-39；8.7 冒烟重标/取消验证 |
| AT-69 | 无码且损坏同时进双清单 | ✅ | 12.2/12.4 各自独立过滤，不互斥；冒烟双清单计数 |
| AT-70 | 黄确认后 code_type=manual、confidence=manual | ✅ | 单测 test_yellow_draft_then_confirm 断言两字段 |
| AT-71 | 跨批次同编号仅提示不拦截不产生 duplicate_code | ✅ | 同 AT-35；单测断言 warning 且 record 无 duplicate 标记 |
| AT-72 | 共 N 台口径（含无码/损坏/重复/待补录，不含软删除） | ✅ | 单测 Q-30 计数 + test_soft_deleted_can_reshoot |
| AT-73 | 首尾空格自动 trim、不做大小写转换 | ✅ | 单测 test_normalize_trims_keeps_case / test_normalize_fullwidth_space |
| AT-74 | 预置号段 7101–7122/7201–7231/7332–7362 全直播间启用；可批量停用 | ✅ | 迁移 0002 幂等写入 84 房间（live_room、enabled=1）；本机 upgrade 两次验证计数 84；5.5 批量停用 |
| AT-75 | 重名拒绝；楼层/类型筛选、名称搜索可用 | ✅ | 重名 uk_room_name→4092（单测 test_uk_room_name_violation_maps_4092 + 5.4 服务预检）；5.3 筛选冒烟 |
| AT-76 | 盘点表/三类清单含房间类型列；损坏清单内嵌缩略图、原图可查 | ✅ | 12.1~12.4 列顺序按契约；openpyxl 内嵌缩略图；多房 zip；冒烟四导出均成功；原图由 /uploads 静态目录提供（dev 挂载，prod 走 nginx） |

## 汇总（共 76 项）

- ✅ 通过：**63 项**（后端可独立验证，已由单测/冒烟/评测覆盖）
- 🔀 待联调：**11 项**：AT-01、AT-06、AT-07、AT-10、AT-18、AT-19、AT-20、AT-27、AT-28、AT-45、AT-65
  （其中 AT-19 后端 P95 已达标、AT-28 按 PRD"不硬拦"由前端控门槛，详见各行说明）
- ➖ 纯前端项：**2 项**：AT-03、AT-12
- 无"后端未实现/失败"项。

## 阶段 5 其余自测

- `pytest tests/ -q`：**88 passed**（测试库 streamgear_test，普通 TestClient 不启动引擎，识别全部 mock）。
- 识别引擎正确性由 26 样本评测与真实 OCR 端到端冒烟独立保证，不在 mock 单测中重复。
- 编排校验：本机未安装 Docker，已对 `deploy/docker-compose.yml` 做 YAML 静态解析（三服务、env 插值键齐全），
  并逐行核对 backend `Dockerfile` 的 4 条 COPY 源路径（requirements.txt/constraints.txt/app/alembic.ini/alembic）
  在 `backend/` 构建上下文下全部存在；`scripts/` 不进镜像（仅评测/工具用途）。未改动 `deploy/` 任何文件。
- 待确认：compose 中模型挂载默认 `${HOST_MODEL_DIR:-./models/paddleocr}` 相对 `deploy/` 解析，
  与部署文档"模型预置路径"需部署时通过 HOST_MODEL_DIR 显式指定（记录，不擅改 deploy/）。
