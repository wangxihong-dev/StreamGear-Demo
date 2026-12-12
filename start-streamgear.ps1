# StreamGear 一键启动主控脚本
# 顺序：MySQL(3306) -> 后端(8000) -> 前端(5173)，全部就绪后打开浏览器。
# 幂等：已在运行的服务会自动跳过，重复双击不会重复启动。
# 本脚本由桌面的「启动StreamGear.bat」双击调用，一般不需要手动运行。

$ErrorActionPreference = 'Continue'

# 各服务的启动批处理（相对本脚本所在目录，整个 StreamGear 文件夹可整体移动）
$mysqlLauncher    = Join-Path $PSScriptRoot 'scripts\start-mysql.bat'
$backendLauncher  = Join-Path $PSScriptRoot 'scripts\start-backend.bat'
$frontendLauncher = Join-Path $PSScriptRoot 'scripts\start-frontend.bat'

# H5 入口
$h5Url = 'http://localhost:5173/h5/'

# 检测端口是否在监听
function Test-PortListening {
    param([int]$Port)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        $ok = $iar.AsyncWaitHandle.WaitOne(800, $false)
        if ($ok) {
            $client.EndConnect($iar)
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

# 等待端口就绪，超时返回 false
function Wait-PortReady {
    param([int]$Port, [int]$TimeoutSeconds = 90)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-PortListening -Port $Port) { return $true }
        Start-Sleep -Milliseconds 800
    }
    return $false
}

# 启动一个服务（新窗口），并等待其端口就绪
function Start-ServiceAndWait {
    param(
        [string]$Name,
        [string]$Launcher,
        [int]$Port,
        [int]$TimeoutSeconds = 90
    )
    if (Test-PortListening -Port $Port) {
        Write-Host ("[跳过] {0} 已在运行（端口 {1}）" -f $Name, $Port) -ForegroundColor DarkGray
        return $true
    }
    Write-Host ("[启动] {0} ..." -f $Name) -ForegroundColor Cyan
    Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', $Launcher
    if (Wait-PortReady -Port $Port -TimeoutSeconds $TimeoutSeconds) {
        Write-Host ("[就绪] {0}（端口 {1}）" -f $Name, $Port) -ForegroundColor Green
        return $true
    }
    Write-Host ("[失败] {0} 在 {1} 秒内未就绪，请查看对应窗口的报错。" -f $Name, $TimeoutSeconds) -ForegroundColor Red
    return $false
}

Write-Host '================ StreamGear 启动 ================' -ForegroundColor Yellow

# 1. MySQL（首次启动较慢，给 60 秒）
if (-not (Start-ServiceAndWait -Name 'MySQL 数据库' -Launcher $mysqlLauncher -Port 3306 -TimeoutSeconds 60)) {
    Read-Host 'MySQL 启动失败，按回车键退出'
    exit 1
}

# 2. 后端（OCR 预热，给 90 秒）
if (-not (Start-ServiceAndWait -Name 'FastAPI 后端' -Launcher $backendLauncher -Port 8000 -TimeoutSeconds 90)) {
    Read-Host '后端启动失败，按回车键退出'
    exit 1
}

# 3. 前端（给 90 秒）
if (-not (Start-ServiceAndWait -Name 'Vite 前端' -Launcher $frontendLauncher -Port 5173 -TimeoutSeconds 90)) {
    Read-Host '前端启动失败，按回车键退出'
    exit 1
}

# 多等 2 秒，让前端把依赖编译完
Start-Sleep -Seconds 2

Write-Host '================ 全部就绪 ================' -ForegroundColor Green
Write-Host 'H5 手机端：http://localhost:5173/h5/'
Write-Host 'PC 后台：  http://localhost:5173/admin/ （口令 change_me_admin）'
Write-Host '三个服务窗口请勿关闭；停止服务在对应窗口按 Ctrl+C。'

# 打开默认浏览器到 H5
Start-Process $h5Url

# 主控窗口停留 5 秒后自动关闭
Start-Sleep -Seconds 5
