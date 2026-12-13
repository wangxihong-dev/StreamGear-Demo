# 公开演示版验收记录

2026 年 12 月 13 日在 Windows 本机从独立 Git 仓库重新克隆源码，使用 Python 3.13、本机开发依赖和单独初始化的 MySQL 8 数据目录。识别服务只读取检出目录里的三组模型。测试均使用演示标签和临时上传目录。

| 项目 | 本次实际结果 |
| --- | --- |
| 数据库、接口与后端回归 | 从空库完成 7 次迁移，191 项测试通过。依赖库发出 1 条弃用提示。 |
| 前端 | Vue 类型检查、手机端和后台生产构建均通过。 |
| 相机返回与重试 | Chromium 手机视口模拟系统相机返回、编码器超时和断网，用同一份照片重试成功。此测试使用模拟接口。 |
| 50 人同时上传标签 | 50 个认领人各上传一张，50 个结果均为自动确认，全部与演示条码预期相符。中位数 0.57 秒，P95 为 0.90 秒。 |
| 50 人登记、提交和导表 | 同一请求重发后，每人保留一条无码记录。核对 50 张主机照片和 50 份 Excel 的照片内容，并确认访问他人导出被拒绝。该阶段共 18.46 秒。 |

时间来自本机和高对比度合成条码。现场反光、模糊、字号及手机网络会改变结果。[现场样本历史测试摘要](mobile-50-report.md)

## 如何重复验收

1. 依照[贡献指南](../CONTRIBUTING.md)建立专用测试库并运行 `pytest`。前端在 `frontend` 下执行 `npm ci` 和 `npm run build`。
2. 相机回归使用 `qa/e2e/check_camera_return.py`。安装 Python Playwright 和 Chromium，启动连接真实 API 模式的 Vite。脚本默认访问本机 5173 端口，也支持环境变量 `STREAMGEAR_UI_BASE`。脚本在浏览器中接管测试请求。
3. 并发复测需另建本机空库 `streamgear_load`。在 `backend` 中设置指向该库的 `DATABASE_URL` 和临时 `UPLOAD_DIR`，运行 `python -m alembic upgrade head`。用相同配置启动 `python -m uvicorn app.main:app --host 127.0.0.1 --port 18083`，设置 `APP_ENV=dev` 以便读取测试上传。在另一个使用相同环境变量的终端执行 `python ../qa/load_50.py`。
4. 真机验收可按[手机教程](../README.md#用手机盘点)，用手机相机拍一张、保存一张主机照，再下载 Excel 检查细节。此轮运行环境为 Windows 和 Chromium，Docker 构建、iOS 和 Android 原生相机仍待实机复验。
