# 脱敏演示版文件索引

用浏览器查找文件名即可定位源码、截图或示例。


## 项目入口

- [`.env.example`](../.env.example)　配置模板，列出数据库、后台口令、模型和飞书等设置
- [`.gitignore`](../.gitignore)　告诉 Git 哪些本机文件应忽略
- [`README.md`](../README.md)　项目首页，按角色介绍盘点、安装、导出和系统架构

## backend

- [`backend/Dockerfile`](../backend/Dockerfile)　构建后端容器镜像
- [`backend/README.md`](../backend/README.md)　StreamGear 后端（FastAPI + 同步 SQLAlchemy 2.0）
- [`backend/alembic.ini`](../backend/alembic.ini)　数据库迁移工具 Alembic 的配置
- [`backend/alembic/env.py`](../backend/alembic/env.py)　连接数据库、加载模型并执行迁移
- [`backend/alembic/script.py.mako`](../backend/alembic/script.py.mako)　生成新迁移脚本的模板
- [`backend/alembic/versions/.gitkeep`](../backend/alembic/versions/.gitkeep)　让 Git 保留此目录的占位文件
- [`backend/alembic/versions/0001_create_tables.py`](../backend/alembic/versions/0001_create_tables.py)　建立初始业务表
- [`backend/alembic/versions/0002_seed_data.py`](../backend/alembic/versions/0002_seed_data.py)　填入初始房间和资产类型
- [`backend/alembic/versions/0003_v03_batch_device_admin.py`](../backend/alembic/versions/0003_v03_batch_device_admin.py)　升级批次和设备管理所需字段
- [`backend/alembic/versions/0004_v031_room_force_delete.py`](../backend/alembic/versions/0004_v031_room_force_delete.py)　支持房间级联删除和软删除后重建
- [`backend/alembic/versions/0005_host_photos_and_legacy_cleanup.py`](../backend/alembic/versions/0005_host_photos_and_legacy_cleanup.py)　新增主机照片表，清理旧颜色与地图字段
- [`backend/alembic/versions/0006_submission_key.py`](../backend/alembic/versions/0006_submission_key.py)　为无码登记的重试请求增加唯一标识
- [`backend/alembic/versions/0007_host_photo_submission_key.py`](../backend/alembic/versions/0007_host_photo_submission_key.py)　为主机照片添加重试标识，避免重复保存
- [`backend/app/__init__.py`](../backend/app/__init__.py)　将此目录声明为 Python 包
- [`backend/app/api/__init__.py`](../backend/app/api/__init__.py)　将此目录声明为 Python 包
- [`backend/app/api/v1/__init__.py`](../backend/app/api/v1/__init__.py)　将此目录声明为 Python 包
- [`backend/app/api/v1/admin.py`](../backend/app/api/v1/admin.py)　后台口令（13.1/13.2）、批次结束（4.3）、改派（6.3）
- [`backend/app/api/v1/admin_batches.py`](../backend/app/api/v1/admin_batches.py)　PC 后台批次管理：创建、重开、删除
- [`backend/app/api/v1/admin_ledger.py`](../backend/app/api/v1/admin_ledger.py)　20.1 台账跨批次搜索 / 20.2 设备历史轨迹
- [`backend/app/api/v1/admin_records.py`](../backend/app/api/v1/admin_records.py)　后台设备管理
- [`backend/app/api/v1/admin_reminders.py`](../backend/app/api/v1/admin_reminders.py)　21.1 生成未提交催办文案
- [`backend/app/api/v1/admin_rooms.py`](../backend/app/api/v1/admin_rooms.py)　后台房间管理
- [`backend/app/api/v1/admin_todos.py`](../backend/app/api/v1/admin_todos.py)　19.1 异常待办工作台
- [`backend/app/api/v1/asset_types.py`](../backend/app/api/v1/asset_types.py)　资产类型字典
- [`backend/app/api/v1/batches.py`](../backend/app/api/v1/batches.py)　批次接口
- [`backend/app/api/v1/claims.py`](../backend/app/api/v1/claims.py)　认领接口
- [`backend/app/api/v1/dashboard.py`](../backend/app/api/v1/dashboard.py)　看板与后台记录总览；不包含颜色筛选或颜色统计
- [`backend/app/api/v1/exports.py`](../backend/app/api/v1/exports.py)　导出：盘点表、重复编码、损坏清单；独立无码导出已下线
- [`backend/app/api/v1/feishu.py`](../backend/app/api/v1/feishu.py)　飞书发送
- [`backend/app/api/v1/health.py`](../backend/app/api/v1/health.py)　健康检查（部署验证用）
- [`backend/app/api/v1/host_photos.py`](../backend/app/api/v1/host_photos.py)　主机照片上传、删除入口
- [`backend/app/api/v1/managers.py`](../backend/app/api/v1/managers.py)　店长长期负责房间
- [`backend/app/api/v1/recognition.py`](../backend/app/api/v1/recognition.py)　接收标签照片、手动编号和无码登记请求
- [`backend/app/api/v1/records.py`](../backend/app/api/v1/records.py)　确认、编辑、损坏标记和删除设备记录的入口
- [`backend/app/api/v1/rooms.py`](../backend/app/api/v1/rooms.py)　启用房间、清单、提交检查、提交与手机 Excel 下载入口
- [`backend/app/api/v1/submit.py`](../backend/app/api/v1/submit.py)　提交预览
- [`backend/app/core/__init__.py`](../backend/app/core/__init__.py)　将此目录声明为 Python 包
- [`backend/app/core/config.py`](../backend/app/core/config.py)　全局配置（pydantic-settings，全部走环境变量，禁止硬编码密钥）
- [`backend/app/core/deps.py`](../backend/app/core/deps.py)　FastAPI 通用依赖：同步 Session、分页参数、后台鉴权
- [`backend/app/core/exception_handlers.py`](../backend/app/core/exception_handlers.py)　把请求校验、数据库约束和程序异常转换为统一错误响应
- [`backend/app/core/response.py`](../backend/app/core/response.py)　统一响应体、业务异常与错误码
- [`backend/app/core/security.py`](../backend/app/core/security.py)　后台固定口令校验与无状态签名 Cookie
- [`backend/app/db/__init__.py`](../backend/app/db/__init__.py)　将此目录声明为 Python 包
- [`backend/app/db/base.py`](../backend/app/db/base.py)　声明数据库模型使用的公共基类
- [`backend/app/db/models/__init__.py`](../backend/app/db/models/__init__.py)　集中导入并导出各业务表模型
- [`backend/app/db/models/asset_type_dict.py`](../backend/app/db/models/asset_type_dict.py)　asset_type_dict 资产类型字典表
- [`backend/app/db/models/common.py`](../backend/app/db/models/common.py)　模型共用列工厂
- [`backend/app/db/models/device_record.py`](../backend/app/db/models/device_record.py)　device_record 设备记录表
- [`backend/app/db/models/host_photo.py`](../backend/app/db/models/host_photo.py)　host_photo 主机照片表：只关联批次/房间，不保存资产编码
- [`backend/app/db/models/room.py`](../backend/app/db/models/room.py)　room 房间主数据表
- [`backend/app/db/models/room_claim.py`](../backend/app/db/models/room_claim.py)　room_claim 房间认领表
- [`backend/app/db/models/stocktake.py`](../backend/app/db/models/stocktake.py)　stocktake 批次表（软删与有效批次 active_key）
- [`backend/app/db/session.py`](../backend/app/db/session.py)　配置数据库连接和每次请求的会话
- [`backend/app/main.py`](../backend/app/main.py)　创建 FastAPI 应用，注册接口、异常处理、照片访问并预热识别引擎
- [`backend/app/recognition/__init__.py`](../backend/app/recognition/__init__.py)　将此目录声明为 Python 包
- [`backend/app/recognition/barcode.py`](../backend/app/recognition/barcode.py)　ZXing-C++ 条码定位、预处理变体重试与一致性投票
- [`backend/app/recognition/decode.py`](../backend/app/recognition/decode.py)　码解码
- [`backend/app/recognition/engine.py`](../backend/app/recognition/engine.py)　预热并管理 OCR 实例，协调并发识别
- [`backend/app/recognition/extract.py`](../backend/app/recognition/extract.py)　编号提取、置信度分级、A/B 型字段提取
- [`backend/app/recognition/host_validation.py`](../backend/app/recognition/host_validation.py)　旧版主机完整性校验，保留给历史用例。当前主机上传直接保存图片
- [`backend/app/recognition/images.py`](../backend/app/recognition/images.py)　图像工具
- [`backend/app/recognition/ocr.py`](../backend/app/recognition/ocr.py)　PaddleOCR 封装层（兼容 2.x / 3.x 构造参数差异）
- [`backend/app/recognition/pipeline.py`](../backend/app/recognition/pipeline.py)　编排条码读取和局部数字 OCR，输出识别结果
- [`backend/app/recognition/serial.py`](../backend/app/recognition/serial.py)　定位条码下方序列号，提供区域质量检测
- [`backend/app/repositories/__init__.py`](../backend/app/repositories/__init__.py)　将此目录声明为 Python 包
- [`backend/app/repositories/batch_repo.py`](../backend/app/repositories/batch_repo.py)　批次数据访问（is_deleted 收口、有效唯一查询、删除计数）
- [`backend/app/repositories/claim_repo.py`](../backend/app/repositories/claim_repo.py)　房间认领数据访问
- [`backend/app/repositories/dict_repo.py`](../backend/app/repositories/dict_repo.py)　资产类型字典数据访问
- [`backend/app/repositories/host_photo_repo.py`](../backend/app/repositories/host_photo_repo.py)　host_photo 数据访问与删除级联辅助
- [`backend/app/repositories/record_repo.py`](../backend/app/repositories/record_repo.py)　设备记录数据访问（查重、清单、统计、导出筛选的统一入口）
- [`backend/app/repositories/room_repo.py`](../backend/app/repositories/room_repo.py)　房间数据访问
- [`backend/app/schemas/__init__.py`](../backend/app/schemas/__init__.py)　将此目录声明为 Python 包
- [`backend/app/schemas/admin.py`](../backend/app/schemas/admin.py)　后台口令接口请求体
- [`backend/app/schemas/admin_record.py`](../backend/app/schemas/admin_record.py)　18.1 后台手动新增 / 18.2 编辑补全 / 18.3 重复处理 schema（application/json）
- [`backend/app/schemas/batch.py`](../backend/app/schemas/batch.py)　批次接口请求体
- [`backend/app/schemas/batch_admin.py`](../backend/app/schemas/batch_admin.py)　PC 后台批次管理接口 schema
- [`backend/app/schemas/claim.py`](../backend/app/schemas/claim.py)　认领接口请求体：直接勾选房间，不包含颜色分区参数
- [`backend/app/schemas/common.py`](../backend/app/schemas/common.py)　通用请求体：姓名类字段等跨模块复用的 Pydantic 模型
- [`backend/app/schemas/dict.py`](../backend/app/schemas/dict.py)　资产类型字典请求体
- [`backend/app/schemas/feishu.py`](../backend/app/schemas/feishu.py)　飞书发送请求体
- [`backend/app/schemas/ledger.py`](../backend/app/schemas/ledger.py)　20.1/20.2 全局台账 schema（GET 查询参数；台账行在 ledger_service 内构造）
- [`backend/app/schemas/manager.py`](../backend/app/schemas/manager.py)　店长房间接口请求体
- [`backend/app/schemas/record.py`](../backend/app/schemas/record.py)　记录接口请求体
- [`backend/app/schemas/reminder.py`](../backend/app/schemas/reminder.py)　21.1 生成未提交催办文案请求体
- [`backend/app/schemas/room.py`](../backend/app/schemas/room.py)　房间接口请求体
- [`backend/app/schemas/room_detail.py`](../backend/app/schemas/room_detail.py)　17.1 房间详情相关 schema（响应以 dict 组装，这里仅放查询默认值与分页约定）
- [`backend/app/schemas/submit.py`](../backend/app/schemas/submit.py)　提交相关请求体
- [`backend/app/schemas/todo.py`](../backend/app/schemas/todo.py)　19.1 异常待办工作台 schema（GET 查询参数，明细条目在 todo_service 内构造）
- [`backend/app/services/__init__.py`](../backend/app/services/__init__.py)　将此目录声明为 Python 包
- [`backend/app/services/batch_service.py`](../backend/app/services/batch_service.py)　批次业务
- [`backend/app/services/claim_service.py`](../backend/app/services/claim_service.py)　认领业务
- [`backend/app/services/dashboard_service.py`](../backend/app/services/dashboard_service.py)　看板与后台记录总览
- [`backend/app/services/dedup_service.py`](../backend/app/services/dedup_service.py)　编号规范化与三级查重
- [`backend/app/services/dict_service.py`](../backend/app/services/dict_service.py)　资产类型字典业务
- [`backend/app/services/export_service.py`](../backend/app/services/export_service.py)　读取设备与主机照片，生成带图 Excel 或多房间 ZIP
- [`backend/app/services/feishu_service.py`](../backend/app/services/feishu_service.py)　飞书自定义机器人发送
- [`backend/app/services/host_photo_service.py`](../backend/app/services/host_photo_service.py)　保存主机高清照片和缩略图，处理本人误拍删除
- [`backend/app/services/ledger_service.py`](../backend/app/services/ledger_service.py)　20.1 台账跨批次搜索 / 20.2 设备历史轨迹
- [`backend/app/services/manager_service.py`](../backend/app/services/manager_service.py)　店长长期负责房间
- [`backend/app/services/message_service.py`](../backend/app/services/message_service.py)　群消息文案纯函数
- [`backend/app/services/permission_service.py`](../backend/app/services/permission_service.py)　写操作统一权限校验（批次 closed、认领/归属、H5 当天本人、PC 后台）
- [`backend/app/services/recognition_service.py`](../backend/app/services/recognition_service.py)　根据识别结果建记录，处理手工与无码登记
- [`backend/app/services/record_service.py`](../backend/app/services/record_service.py)　设备清单、确认、编辑、损坏标记、删除和后台补录
- [`backend/app/services/room_detail_service.py`](../backend/app/services/room_detail_service.py)　17.1 后台房间详情
- [`backend/app/services/room_service.py`](../backend/app/services/room_service.py)　房间业务
- [`backend/app/services/serializers.py`](../backend/app/services/serializers.py)　DTO 序列化
- [`backend/app/services/storage_service.py`](../backend/app/services/storage_service.py)　保存上传图片、生成缩略图和清理文件
- [`backend/app/services/submit_service.py`](../backend/app/services/submit_service.py)　提交与消息预览
- [`backend/app/services/todo_service.py`](../backend/app/services/todo_service.py)　19.1 异常待办工作台
- [`backend/constraints.txt`](../backend/constraints.txt)　约束 Python 依赖版本以保持兼容
- [`backend/models/paddleocr/cls/inference.json`](../backend/models/paddleocr/cls/inference.json)　文字方向分类模型的推理网络结构
- [`backend/models/paddleocr/cls/inference.pdiparams`](../backend/models/paddleocr/cls/inference.pdiparams)　文字方向分类模型的训练权重
- [`backend/models/paddleocr/cls/inference.yml`](../backend/models/paddleocr/cls/inference.yml)　文字方向分类模型的推理配置
- [`backend/models/paddleocr/det/inference.json`](../backend/models/paddleocr/det/inference.json)　文字区域检测模型的推理网络结构
- [`backend/models/paddleocr/det/inference.pdiparams`](../backend/models/paddleocr/det/inference.pdiparams)　文字区域检测模型的训练权重
- [`backend/models/paddleocr/det/inference.yml`](../backend/models/paddleocr/det/inference.yml)　文字区域检测模型的推理配置
- [`backend/models/paddleocr/rec/inference.json`](../backend/models/paddleocr/rec/inference.json)　文字识别模型的推理网络结构
- [`backend/models/paddleocr/rec/inference.pdiparams`](../backend/models/paddleocr/rec/inference.pdiparams)　文字识别模型的训练权重
- [`backend/models/paddleocr/rec/inference.yml`](../backend/models/paddleocr/rec/inference.yml)　文字识别模型的推理配置
- [`backend/requirements.txt`](../backend/requirements.txt)　安装后端使用的 Python 包
- [`backend/scripts/eval_recognition.py`](../backend/scripts/eval_recognition.py)　用样本对照评估识别结果
- [`backend/scripts/make_host_validation_fixtures.py`](../backend/scripts/make_host_validation_fixtures.py)　制作旧版主机完整性校验测试图片
- [`backend/tests/.gitkeep`](../backend/tests/.gitkeep)　让 Git 保留此目录的占位文件
- [`backend/tests/__init__.py`](../backend/tests/__init__.py)　将此目录声明为 Python 包
- [`backend/tests/conftest.py`](../backend/tests/conftest.py)　为后端测试准备专用数据库会话、HTTP 客户端与测试数据
- [`backend/tests/test_admin_batches.py`](../backend/tests/test_admin_batches.py)　批次创建、关闭、重开、删除与主机照片计数测试
- [`backend/tests/test_admin_records.py`](../backend/tests/test_admin_records.py)　18.2 后台编辑补全、18.3 重复编码处理测试
- [`backend/tests/test_admin_reminders.py`](../backend/tests/test_admin_reminders.py)　21.1 未提交催办文案测试（纯文本，不发送）
- [`backend/tests/test_admin_room_detail.py`](../backend/tests/test_admin_room_detail.py)　17.1 房间详情、18.1 后台手动新增测试
- [`backend/tests/test_admin_rooms.py`](../backend/tests/test_admin_rooms.py)　验证房间强制删除及相关记录处理
- [`backend/tests/test_admin_todos_ledger.py`](../backend/tests/test_admin_todos_ledger.py)　19.1 待办工作台、20.1/20.2 台账搜索与历史轨迹测试
- [`backend/tests/test_claims.py`](../backend/tests/test_claims.py)　认领提交/追加/冲突/改派
- [`backend/tests/test_classify.py`](../backend/tests/test_classify.py)　绿/黄/橙分级与疑似位
- [`backend/tests/test_dedup.py`](../backend/tests/test_dedup.py)　三级查重顺序、软删除后可重拍、无码不冲突
- [`backend/tests/test_extract_number.py`](../backend/tests/test_extract_number.py)　编号正则三形态、数字内部空格/噪点、编号规范化
- [`backend/tests/test_feishu_sign.py`](../backend/tests/test_feishu_sign.py)　飞书加签 HMAC-SHA256
- [`backend/tests/test_integrity_map.py`](../backend/tests/test_integrity_map.py)
- [`backend/tests/test_message_templates.py`](../backend/tests/test_message_templates.py)　5 种消息模板、中文数量聚合、Q-30 统计口径
- [`backend/tests/test_mobile_workflow.py`](../backend/tests/test_mobile_workflow.py)　验证并发识别实例的线程使用、无码重试、主机误拍删除和房间 Excel 内容
- [`backend/tests/test_recognition_upload.py`](../backend/tests/test_recognition_upload.py)　8.1 上传分支处理与事务边界（识别引擎全部 mock）
- [`backend/tests/test_recognition_v04.py`](../backend/tests/test_recognition_v04.py)　条码投票、局部 OCR 与主机完整性纯计算回归
- [`backend/tests/test_security.py`](../backend/tests/test_security.py)　后台口令校验与 itsdangerous 签名 token
- [`backend/tests/test_submit.py`](../backend/tests/test_submit.py)　提交状态推导、force 逻辑、快照回写、空房间拦截

## deploy

- [`deploy/Dockerfile.nginx`](../deploy/Dockerfile.nginx)　构建两套网页并打包进 Nginx 镜像
- [`deploy/backup/.gitkeep`](../deploy/backup/.gitkeep)　让 Git 保留此目录的占位文件
- [`deploy/backup/db_backup.sh`](../deploy/backup/db_backup.sh)　备份数据库的 Shell 脚本
- [`deploy/docker-compose.yml`](../deploy/docker-compose.yml)　定义数据库、后端和网页服务及其数据卷
- [`deploy/mysql/.gitkeep`](../deploy/mysql/.gitkeep)　让 Git 保留此目录的占位文件
- [`deploy/nginx.conf`](../deploy/nginx.conf)　分发手机与后台网页，转发接口并提供照片访问

## docs

- [`docs/PRD.md`](../docs/PRD.md)　StreamGear 直播间设备清点系统 产品需求文档（PRD）
- [`docs/README.md`](../docs/README.md)　StreamGear 文档目录
- [`docs/api-contract.md`](../docs/api-contract.md)　StreamGear API 契约（api-contract.md）
- [`docs/architecture.md`](../docs/architecture.md)　StreamGear 直播间设备清点系统 技术架构设计（architecture.md）
- [`docs/database.md`](../docs/database.md)　StreamGear 数据库设计（database.md）
- [`docs/deployment.md`](../docs/deployment.md)　StreamGear 部署方案（deployment.md）
- [`docs/examples/adapter.png`](../docs/examples/adapter.png)
- [`docs/examples/host.png`](../docs/examples/host.png)
- [`docs/examples/演示库房_盘点表.xlsx`](../docs/examples/演示库房_盘点表.xlsx)
- [`docs/file-guide.md`](../docs/file-guide.md)　本页，按路径查阅仓库中每个文件的用途
- [`docs/images/quickstart/01-welcome.png`](../docs/images/quickstart/01-welcome.png)　手机选择身份并填写姓名的截图
- [`docs/images/quickstart/02-claim.png`](../docs/images/quickstart/02-claim.png)　搜索并认领库房的截图
- [`docs/images/quickstart/03-inventory.png`](../docs/images/quickstart/03-inventory.png)　含主机照片和无码设备的房间清单截图
- [`docs/images/quickstart/04-export.png`](../docs/images/quickstart/04-export.png)　电脑后台勾选房间导出表格的截图
- [`docs/images/quickstart/05-mobile-export.png`](../docs/images/quickstart/05-mobile-export.png)　提交后在手机保存 Excel 的截图
- [`docs/images/quickstart/06-delete-host.png`](../docs/images/quickstart/06-delete-host.png)　主机照片删除确认框截图
- [`docs/install.md`](../docs/install.md)　在公司内网安装 StreamGear
- [`docs/upgrade-v0.4.md`](../docs/upgrade-v0.4.md)　StreamGear v0.4.0 改造与恢复说明

## frontend

- [`frontend/.env.development`](../frontend/.env.development)　本地开发环境的前端设置
- [`frontend/.env.production`](../frontend/.env.production)　生产构建使用的前端设置
- [`frontend/.gitignore`](../frontend/.gitignore)　列出当前目录下 Git 应忽略的本机文件
- [`frontend/README.md`](../frontend/README.md)　StreamGear 直播间设备清点系统 · 前端
- [`frontend/admin.html`](../frontend/admin.html)　管理后台 HTML 入口
- [`frontend/index.html`](../frontend/index.html)　手机端 HTML 入口
- [`frontend/package-lock.json`](../frontend/package-lock.json)　记录 npm 安装的依赖版本
- [`frontend/package.json`](../frontend/package.json)　列出前端依赖和开发、检查、构建命令
- [`frontend/public/.gitkeep`](../frontend/public/.gitkeep)　让 Git 保留此目录的占位文件
- [`frontend/src/AppAdmin.vue`](../frontend/src/AppAdmin.vue)　后台根组件和组件库语言配置
- [`frontend/src/AppH5.vue`](../frontend/src/AppH5.vue)　手机根组件，保留首页状态
- [`frontend/src/api/.gitkeep`](../frontend/src/api/.gitkeep)　让 Git 保留此目录的占位文件
- [`frontend/src/api/admin.ts`](../frontend/src/api/admin.ts)　后台登录与退出
- [`frontend/src/api/adminBatches.ts`](../frontend/src/api/adminBatches.ts)　后台批次维护请求
- [`frontend/src/api/adminRecords.ts`](../frontend/src/api/adminRecords.ts)　后台设备补录、编辑与重复处理请求
- [`frontend/src/api/assetTypes.ts`](../frontend/src/api/assetTypes.ts)　资产类型字典请求
- [`frontend/src/api/batches.ts`](../frontend/src/api/batches.ts)　获取批次和创建当天集中盘点
- [`frontend/src/api/claims.ts`](../frontend/src/api/claims.ts)　房间认领、我的房间与改派相关请求
- [`frontend/src/api/dashboard.ts`](../frontend/src/api/dashboard.ts)　进度看板与记录查询
- [`frontend/src/api/exports.ts`](../frontend/src/api/exports.ts)　后台 Excel 和 ZIP 下载
- [`frontend/src/api/feishu.ts`](../frontend/src/api/feishu.ts)　发送飞书消息
- [`frontend/src/api/hostPhotos.ts`](../frontend/src/api/hostPhotos.ts)　上传和删除主机照片
- [`frontend/src/api/http.ts`](../frontend/src/api/http.ts)　统一发送 HTTP 请求并处理业务错误
- [`frontend/src/api/ledger.ts`](../frontend/src/api/ledger.ts)　台账搜索与设备历史查询
- [`frontend/src/api/managers.ts`](../frontend/src/api/managers.ts)　店长负责房间设置
- [`frontend/src/api/recognition.ts`](../frontend/src/api/recognition.ts)　上传标签、确认编号、手工及无码登记
- [`frontend/src/api/records.ts`](../frontend/src/api/records.ts)　房间设备清单、编辑、损坏和删除请求
- [`frontend/src/api/reminders.ts`](../frontend/src/api/reminders.ts)　生成催办文案
- [`frontend/src/api/roomDetail.ts`](../frontend/src/api/roomDetail.ts)　读取后台单间详情
- [`frontend/src/api/rooms.ts`](../frontend/src/api/rooms.ts)　启用房间列表及后台房间维护
- [`frontend/src/api/submit.ts`](../frontend/src/api/submit.ts)　提交检查、房间提交与消息预览请求
- [`frontend/src/api/todos.ts`](../frontend/src/api/todos.ts)　异常待办查询
- [`frontend/src/api/types.ts`](../frontend/src/api/types.ts)　前后端交换的字段、类型和错误码
- [`frontend/src/components/.gitkeep`](../frontend/src/components/.gitkeep)　让 Git 保留此目录的占位文件
- [`frontend/src/components/admin/AdminRecordCreateDialog.vue`](../frontend/src/components/admin/AdminRecordCreateDialog.vue)　从房间详情手动新增设备
- [`frontend/src/components/admin/AdminRecordEditDialog.vue`](../frontend/src/components/admin/AdminRecordEditDialog.vue)　从房间详情编辑设备
- [`frontend/src/components/admin/CreateBatchDialog.vue`](../frontend/src/components/admin/CreateBatchDialog.vue)　填写新批次信息
- [`frontend/src/components/admin/DupHandleDialog.vue`](../frontend/src/components/admin/DupHandleDialog.vue)　处理重复编码记录
- [`frontend/src/components/admin/RecordEditDialog.vue`](../frontend/src/components/admin/RecordEditDialog.vue)　在记录总览编辑设备
- [`frontend/src/components/admin/ReminderDialog.vue`](../frontend/src/components/admin/ReminderDialog.vue)　查看或复制催办文案
- [`frontend/src/components/h5/AssetTypePicker.vue`](../frontend/src/components/h5/AssetTypePicker.vue)　选择设备的资产类型
- [`frontend/src/components/h5/DamageDialog.vue`](../frontend/src/components/h5/DamageDialog.vue)　填写损坏说明并附照片
- [`frontend/src/components/h5/EditRecord.vue`](../frontend/src/components/h5/EditRecord.vue)　修改已登记的设备信息
- [`frontend/src/components/h5/HardBlockDialog.vue`](../frontend/src/components/h5/HardBlockDialog.vue)　展示重复拍摄拦截提示
- [`frontend/src/components/h5/HostPhotoPanel.vue`](../frontend/src/components/h5/HostPhotoPanel.vue)　上传、预览和删除主机照片
- [`frontend/src/components/h5/ManualInput.vue`](../frontend/src/components/h5/ManualInput.vue)　识别未成功时手动输入编号
- [`frontend/src/components/h5/MultiPhotoInput.vue`](../frontend/src/components/h5/MultiPhotoInput.vue)　选择多张照片、预览并移除
- [`frontend/src/components/h5/NoCodeForm.vue`](../frontend/src/components/h5/NoCodeForm.vue)　填写无码设备照片、类型、名称和损坏情况
- [`frontend/src/components/h5/OrangePanel.vue`](../frontend/src/components/h5/OrangePanel.vue)　识别证据不足时提示重拍或补录
- [`frontend/src/components/h5/PhotoInput.vue`](../frontend/src/components/h5/PhotoInput.vue)　调用相机或相册并准备上传图片
- [`frontend/src/components/h5/RecordCard.vue`](../frontend/src/components/h5/RecordCard.vue)　显示一条设备记录及其编辑、删除按钮
- [`frontend/src/components/h5/RoomCard.vue`](../frontend/src/components/h5/RoomCard.vue)　展示房间信息和进度
- [`frontend/src/components/h5/YellowConfirm.vue`](../frontend/src/components/h5/YellowConfirm.vue)　人工核对待确认的识别结果
- [`frontend/src/main-admin.ts`](../frontend/src/main-admin.ts)　挂载后台应用、路由和全局设置
- [`frontend/src/main-h5.ts`](../frontend/src/main-h5.ts)　挂载手机应用、路由和全局设置
- [`frontend/src/mock/db.ts`](../frontend/src/mock/db.ts)　模拟数据和本地状态
- [`frontend/src/mock/index.ts`](../frontend/src/mock/index.ts)　模拟请求适配入口
- [`frontend/src/mock/server.ts`](../frontend/src/mock/server.ts)　开发演示模式下处理模拟接口
- [`frontend/src/router/.gitkeep`](../frontend/src/router/.gitkeep)　让 Git 保留此目录的占位文件
- [`frontend/src/router/admin.ts`](../frontend/src/router/admin.ts)　后台网址与页面的对应关系和登录检查
- [`frontend/src/router/h5.ts`](../frontend/src/router/h5.ts)　手机网址与页面的对应关系和角色检查
- [`frontend/src/stores/.gitkeep`](../frontend/src/stores/.gitkeep)　让 Git 保留此目录的占位文件
- [`frontend/src/stores/adminAuth.ts`](../frontend/src/stores/adminAuth.ts)　记录后台登录状态
- [`frontend/src/stores/currentBatch.ts`](../frontend/src/stores/currentBatch.ts)　共享当前盘点批次
- [`frontend/src/stores/identity.ts`](../frontend/src/stores/identity.ts)　保存手机角色和姓名
- [`frontend/src/stores/roomContext.ts`](../frontend/src/stores/roomContext.ts)　在页面间传递当前房间信息
- [`frontend/src/styles/.gitkeep`](../frontend/src/styles/.gitkeep)　让 Git 保留此目录的占位文件
- [`frontend/src/styles/admin.scss`](../frontend/src/styles/admin.scss)　电脑后台通用样式
- [`frontend/src/styles/h5.scss`](../frontend/src/styles/h5.scss)　手机端颜色、卡片、触控尺寸等通用样式
- [`frontend/src/types/auto-imports.d.ts`](../frontend/src/types/auto-imports.d.ts)　自动导入函数的类型声明
- [`frontend/src/types/components.d.ts`](../frontend/src/types/components.d.ts)　自动注册组件的类型声明
- [`frontend/src/utils/.gitkeep`](../frontend/src/utils/.gitkeep)　让 Git 保留此目录的占位文件
- [`frontend/src/utils/adminErrorHandler.ts`](../frontend/src/utils/adminErrorHandler.ts)　后台错误提示和处理
- [`frontend/src/utils/clipboard.ts`](../frontend/src/utils/clipboard.ts)　复制文本到剪贴板
- [`frontend/src/utils/compress.ts`](../frontend/src/utils/compress.ts)　准备、压缩照片并创建本地预览地址
- [`frontend/src/utils/download.ts`](../frontend/src/utils/download.ts)　浏览器保存导出文件的工具
- [`frontend/src/utils/format.ts`](../frontend/src/utils/format.ts)　格式化日期、照片地址和页面标签
- [`frontend/src/utils/photoPicker.ts`](../frontend/src/utils/photoPicker.ts)　接收相机或相册返回的照片，处理页面恢复和重复事件
- [`frontend/src/views/admin/.gitkeep`](../frontend/src/views/admin/.gitkeep)　让 Git 保留此目录的占位文件
- [`frontend/src/views/admin/Batches.vue`](../frontend/src/views/admin/Batches.vue)　管理盘点批次
- [`frontend/src/views/admin/Dashboard.vue`](../frontend/src/views/admin/Dashboard.vue)　查看各房间的盘点进度
- [`frontend/src/views/admin/Dict.vue`](../frontend/src/views/admin/Dict.vue)　维护资产类型字典
- [`frontend/src/views/admin/Exports.vue`](../frontend/src/views/admin/Exports.vue)　选择批次、房间和导出表格类型
- [`frontend/src/views/admin/Layout.vue`](../frontend/src/views/admin/Layout.vue)　后台侧栏、导航与页面布局
- [`frontend/src/views/admin/Login.vue`](../frontend/src/views/admin/Login.vue)　输入后台口令
- [`frontend/src/views/admin/Records.vue`](../frontend/src/views/admin/Records.vue)　筛选和查看设备记录
- [`frontend/src/views/admin/RoomDetail.vue`](../frontend/src/views/admin/RoomDetail.vue)　查看单间详情并补录或编辑设备
- [`frontend/src/views/admin/Rooms.vue`](../frontend/src/views/admin/Rooms.vue)　新增、启用和管理房间
- [`frontend/src/views/admin/Todos.vue`](../frontend/src/views/admin/Todos.vue)　处理待确认、重复编码等异常记录
- [`frontend/src/views/h5/.gitkeep`](../frontend/src/views/h5/.gitkeep)　让 Git 保留此目录的占位文件
- [`frontend/src/views/h5/ClaimRooms.vue`](../frontend/src/views/h5/ClaimRooms.vue)　搜索并勾选待认领房间
- [`frontend/src/views/h5/ManagerHome.vue`](../frontend/src/views/h5/ManagerHome.vue)　店长日常自查首页
- [`frontend/src/views/h5/ManagerRooms.vue`](../frontend/src/views/h5/ManagerRooms.vue)　选择店长长期负责的房间
- [`frontend/src/views/h5/MessagePreview.vue`](../frontend/src/views/h5/MessagePreview.vue)　提交后的消息预览、复制、发送和手机 Excel 下载入口
- [`frontend/src/views/h5/RoomInventory.vue`](../frontend/src/views/h5/RoomInventory.vue)　在单个房间拍照、登记、修改和提交
- [`frontend/src/views/h5/TechHome.vue`](../frontend/src/views/h5/TechHome.vue)　技术人员查看当天批次和已认领房间
- [`frontend/src/views/h5/Welcome.vue`](../frontend/src/views/h5/Welcome.vue)　身份选择和姓名输入
- [`frontend/src/vite-env.d.ts`](../frontend/src/vite-env.d.ts)　声明前端构建环境的类型
- [`frontend/tsconfig.json`](../frontend/tsconfig.json)　TypeScript 编译和类型检查设置
- [`frontend/vite.config.ts`](../frontend/vite.config.ts)　设置双入口构建、开发代理和静态资源路径

## manual

- [`manual/outline.md`](../manual/outline.md)　新手手册章节提纲
- [`manual/shots/admin_login.png`](../manual/shots/admin_login.png)　制作新手手册使用的后台登录截图
- [`manual/shots/h5_welcome.png`](../manual/shots/h5_welcome.png)　制作新手手册使用的手机欢迎页截图

## portfolio

- [`portfolio/architecture.svg`](../portfolio/architecture.svg)　方案架构图的矢量版本
- [`portfolio/outline.md`](../portfolio/outline.md)　方案材料的内容提纲

## qa

- [`qa/load_50.py`](../qa/load_50.py)　模拟 50 个房间同时上传标签并核对结果
- [`qa/mobile-50-report.md`](../qa/mobile-50-report.md)　50 人手机盘点实测记录
- [`qa/mobile_load_workflow.py`](../qa/mobile_load_workflow.py)　验证并发的无码重试、主机照片和单房 Excel 下载
- [`qa/recognition_ground_truth.csv`](../qa/recognition_ground_truth.csv)　样本文件名与人工标注编号对照表

## samples

- [`samples/README.md`](../samples/README.md)　标签照片测试集（仅本地，不提交 Git）
- [`samples/demo-label-01.jpg`](../samples/demo-label-01.jpg)
- [`samples/demo-label-02.jpg`](../samples/demo-label-02.jpg)
- [`samples/demo-label-03.jpg`](../samples/demo-label-03.jpg)
- [`samples/demo-label-04.jpg`](../samples/demo-label-04.jpg)

## scripts

- [`scripts/start-backend.bat`](../scripts/start-backend.bat)　升级数据库结构并启动 FastAPI
- [`scripts/start-frontend.bat`](../scripts/start-frontend.bat)　启动 Vite 网页服务
- [`scripts/start-mysql.bat`](../scripts/start-mysql.bat)　启动桌面版 MySQL

## 项目入口

- [`start-streamgear.ps1`](../start-streamgear.ps1)　Windows 桌面启动入口，依次启动数据库、后端和网页
