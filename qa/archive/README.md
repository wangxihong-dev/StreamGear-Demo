> 本目录保留原阶段验收的方法、脚本及汇总。脚本中的接口假设和样本属于旧版，实现细节用于对照。历史开发资料。当前版本的演示步骤和复测结果见仓库首页。

# QA 联调工作区（StreamGear 直播间设备清点系统）

现场使用步骤见[手机盘点图解](../../README.md#用手机盘点)。并发环境、标签识别结果、主机照片读回和手机导出验证见[50 人测试记录](../mobile-50-report.md)。当天误拍删除与导出内容的回归用例见[手机工作流测试](../../backend/tests/test_mobile_workflow.py)。

## 早期联调环境记录

以下路径、账号设置和重置步骤对应当时的专用测试环境。正式部署请使用[内网安装指南](../../docs/install.md)。

> 分支：`feature/qa`（自 tag `v0.3-integration` 切出）
> 职责：在真实环境（关 mock）跑通前后端联调与端到端验证，产出可复现的测试资产与报告。
> 业务代码只读：`backend/app/`、`frontend/src/` 一律不改；缺陷记入 `qa/DEFECTS-缺陷清单.md`。

## 目录结构

| 路径 | 内容 |
|---|---|
| `qa/README.md` | 本文件：启动步骤、重置数据、跑全部测试 |
| `qa/api/` | 接口契约联调 pytest/httpx 脚本与夹具 |
| `qa/e2e/` | Playwright 端到端脚本（浏览器自动化独立环境） |
| `qa/fixtures/` | 测试数据/夹具 |
| `qa/shots/` | 前端问题截图（不进 git 的大文件自行 ignore） |
| `qa/REPORT-联调测试报告.md` | 联调总报告 |
| `qa/DEFECTS-缺陷清单.md` | 缺陷单（严重级/归属/复现/期望/实际/是否提补丁） |
| `qa/真机验收手册.md` | 现场手机验证步骤（含微信） |
| `qa/部署自审.md` | deploy/ 静态审查结论与待部署项 |

## 本机环境（已验证事实）

- 仓库主目录 `D:\StreamGear-Demo`（Windows，PowerShell）；前端在主目录 `D:\StreamGear-Demo\frontend`。
- Python 虚拟环境 `D:\StreamGear-Demo\.venv`；运行后端一律 `..\.venv\Scripts\python.exe`（在 backend 目录下）。
- MySQL 8.0.29 免安装 `C:\Demo\bin\mysql\`，本机 3306 运行，root 无密码。
  - 联调库：`streamgear`（可随时重建）；单测库：`streamgear_test`（**绝不动**）。
- 无 Docker、无管理员权限；真实部署镜像构建留待内网部署机。
- PC 后台口令：`ADMIN_PASSWORD`，默认 `change_me_admin`（`backend/app/core/config.py` 第 51 行；生产必须改）。

## 启动步骤

### 1. 重置联调库（干净用例）

PowerShell（可随时重建）：

```powershell
$env:MYSQL_PWD=""  # root 无密码
& "C:\Demo\bin\mysql\bin\mysql.exe" --host=127.0.0.1 --user=root -e "DROP DATABASE IF EXISTS streamgear; CREATE DATABASE streamgear CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
```

确认：84 间直播间（7101–7122/7201–7231/7332–7362）+ 11 个预置资产类型。

### 2. 迁移（幂等，含种子）

```powershell
Set-Location D:\StreamGear-Demo\backend
$env:DATABASE_URL = "mysql+pymysql://demo:example_password@localhost/streamgear"
$env:APP_ENV = "dev"
..\.venv\Scripts\python.exe -m alembic upgrade head
```

### 3. 启动后端（真实 OCR 引擎）

```powershell
Set-Location D:\StreamGear-Demo\backend
$env:DATABASE_URL = "mysql+pymysql://demo:example_password@localhost/streamgear"
$env:APP_ENV = "dev"
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

- 健康检查：`GET http://127.0.0.1:8000/api/v1/health` → `{"code":0,...,"data":{"status":"ok","engine_ready":true,...}}`
- 识别引擎后台预热，未就绪时上传接口返回 5030；预热完成 `engine_ready=true`。

### 4. 启动前端（关 mock）

```powershell
Set-Location D:\StreamGear-Demo\frontend
$env:VITE_USE_MOCK = "false"
npm run dev   # 5173；vite 已把 /api、/uploads 代理到 127.0.0.1:8000
```

- H5：http://localhost:5173/h5/
- PC 后台：http://localhost:5173/admin/

## 跑全部测试

```powershell
# 后端既有单测（不得破坏，目标 91 全绿）
Set-Location D:\StreamGear-Demo\backend
$env:DATABASE_URL = "mysql+pymysql://root:@127.0.0.1:3306/streamgear_test?charset=utf8mb4"
..\.venv\Scripts\python.exe -m pytest tests/ -q

# 前端构建
Set-Location D:\StreamGear-Demo\frontend
npm run build

# 接口契约联调（需后端已启动）
Set-Location D:\StreamGear-Demo\qa\api
..\..\.venv\Scripts\python.exe -m pytest -q

# 识别评测（离线，不依赖后端）
Set-Location D:\StreamGear-Demo\backend
..\.venv\Scripts\python.exe -m scripts.eval_recognition --samples ../samples --out ../qa/eval.csv

# 端到端（需后端+前端已启动）
Set-Location D:\StreamGear-Demo\qa\e2e
npm test   # Playwright，见 qa/e2e/README.md
```

## 硬性纪律

- 不改业务代码；阻塞级且一行修复才允许提最小补丁并单独标注。
- 不真实发飞书群消息；未配置 Webhook 时验证"未配置→success=false 仅复制"。
- 真机项不伪造结果，转《真机验收手册》现场执行。
- 一切缺陷可复现：接口附请求/pytest，前端附路径+步骤，识别附样本文件名。
