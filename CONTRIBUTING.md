# 参与开发

从本地分支开始。提交说明写清操作场景、实际结果和验证方法。界面问题请写明手机系统、浏览器、触发操作及页面提示，配图可使用仓库的演示标签。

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
