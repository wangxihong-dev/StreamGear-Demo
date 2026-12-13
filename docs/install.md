# 在公司内网安装 StreamGear

下面由负责部署的同事在一台公司内网电脑上操作一次。准备好已启动的 Docker（含 Compose），确保电脑的 80 端口可用。以下命令在 Windows PowerShell 中执行。

1. 在 GitHub 项目页面点 **Code**，复制 HTTPS 地址，然后在个人电脑运行 `git clone 你复制的地址 StreamGear-Demo`。本仓库地址为 `https://github.com/wangxihong-dev/StreamGear-Demo.git`。也可以打开已经复制到本机的项目文件夹。在含有 `README.md` 和 `deploy` 的目录打开 PowerShell。

2. 从模板创建本机配置文件，再用记事本打开。已有 `.env` 的电脑保留现有文件。

   ```powershell
   if (!(Test-Path .env)) { Copy-Item .env.example .env }
   notepad .env
   ```

3. 全新安装时修改并保存下面三项。已有部署沿用原来的配置。前两项各用一个不同的长随机字母数字组合，后台口令交给队长保管。模型目录照表中填写，指向仓库已有的识别模型。

   | `.env` 中的设置 | 填什么 |
   | --- | --- |
   | `MYSQL_ROOT_PASSWORD` | 新设置的数据库密码 |
   | `ADMIN_PASSWORD` | 新设置的电脑后台登录口令 |
   | `HOST_MODEL_DIR` | `../backend/models/paddleocr` |

4. 在项目目录执行以下命令，等待构建完成。首次构建需要能访问镜像和依赖下载源。

   ```powershell
   docker compose --env-file .env -f deploy/docker-compose.yml up -d --build
   docker compose --env-file .env -f deploy/docker-compose.yml ps
   ```

5. 在这台电脑打开 `http://localhost/admin/`，用刚设置的后台口令登录。再打开 `http://localhost/h5/`，确认看到身份选择页。把 `localhost` 换成这台电脑的内网 IPv4 地址，把以 `/h5/` 结尾的网址发给盘点员。这个部署方式使用 80 端口，网址里省略端口号。接下来回到[队长建房间](../README.md#队长建房间)。

更多说明见[部署文档](deployment.md)、[接口说明](api-contract.md)和[版本更新说明](upgrade-v0.4.md)。
