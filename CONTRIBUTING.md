# 参与开发

## 项目是怎么做出来的

StreamGear 由作者一人完成，代码全部由 AI 编写。

- **需求分析与方案设计**由作者提出并定稿。`prompts/` 下的五份角色提示词是作者发给 AI 的指令，据此产出 [产品需求](docs/PRD.md)、[架构设计](docs/architecture.md)、[接口契约](docs/api-contract.md) 和 [数据库设计](docs/database.md)。
- **代码**由 AI 按上述文档实现，作者逐阶段验收并拍板。[架构设计 13.14](docs/architecture.md) 记录的"有记录的房间也能删"和 [接口契约](docs/api-contract.md) 记录的"手动输入门槛从 3 次降到 1 次"，都是作者根据现场反馈改的口径。
- **后续优化**由作者根据实际使用情况发起。
- **推动同事使用**由作者完成，包括部署、讲解和收集反馈。
- **同事的建议**在同事使用项目的过程中提出，是现场问题的主要来源。

## 如何参与

仓库由作者单人维护。发现安装或盘点问题，请按[问题反馈模板](.github/ISSUE_TEMPLATE/bug.md)开 issue，写明系统版本、浏览器、复现步骤和页面提示。改进想法可以直接开 issue 说明现场场景。

改动代码前先开 issue 对齐口径。提交说明写清操作场景、实际结果和验证方法。界面问题请写明手机系统、浏览器、触发操作及页面提示，配图可使用仓库的演示标签。

## 前端

在 `frontend` 下运行 `npm ci`、`npm run dev`。开发配置默认使用模拟数据。要连接真实后端，在 PowerShell 设置 `$env:VITE_USE_MOCK="false"`，再启动 Vite。提交前运行 `npm run build`，它依次检查类型并构建手机与后台入口。

## 后端

使用 Python 3.13，在 `backend` 下运行 `python -m pip install -r requirements.txt -c constraints.txt`。使用独立的 MySQL 8 测试实例，创建名为 `streamgear_test` 的空数据库。PowerShell 示例中的账号、端口和口令替换为自己的测试设置。

```powershell
$env:DATABASE_URL = 'mysql+pymysql://demo:YOUR_TEST_PASSWORD@127.0.0.1:3306/streamgear_test?charset=utf8mb4'
python -m alembic upgrade head
python -m pytest -q tests
```

测试会清理该测试库里的盘点数据。50 人工作流另用独立空库，见[验收方法](qa/verification.md)。增加新截图、工作簿或复现样本时，请先用演示设备生成。
