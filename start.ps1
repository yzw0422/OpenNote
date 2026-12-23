$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

Push-Location $projectRoot
try {
    if (-not (Test-Path -LiteralPath "backend/.env")) {
        throw "缺少 backend/.env，请先完成模型与数据库配置。"
    }
    if (-not (Test-Path -LiteralPath ".env")) {
        throw "缺少项目根目录 .env，请先复制 .env.example 并设置数据库密码。"
    }

    docker compose up -d --build
    if ($LASTEXITCODE -ne 0) {
        throw "OpenNote 启动失败，请查看上方 Docker 输出。"
    }

    docker compose ps
    Write-Host ""
    Write-Host "OpenNote 已启动：http://localhost:3000"
    Write-Host "API 文档：       http://localhost:8000/docs"
} finally {
    Pop-Location
}
