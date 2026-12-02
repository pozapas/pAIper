# Builds dist\pAIper-Setup-<version>.exe
#
# Requirements on the build machine: uv (https://docs.astral.sh/uv/) and Inno Setup 6
#   winget install astral-sh.uv
#   winget install JRSoftware.InnoSetup --scope user
#
# Usage (from the repo root):  powershell -ExecutionPolicy Bypass -File desktop\build_installer.ps1
param(
    [string]$Version = "1.3.0",
    [string]$WorkDir = "$env:TEMP\paiper-build"
)
$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
$Stage = Join-Path $WorkDir "stage"
$Dist = Join-Path $Repo "dist"

Write-Host "==> Preparing $Stage"
if (Test-Path $Stage) { Remove-Item -Recurse -Force $Stage }
New-Item -ItemType Directory -Force $Stage, $Dist | Out-Null

# 1. Relocatable Python runtime (python-build-standalone via uv)
Write-Host "==> Python runtime"
uv python install 3.12 | Out-Null
$PyExe = (uv python find 3.12).Trim()
$PyHome = (Get-Item (Split-Path -Parent $PyExe)).FullName
$Target = (Get-Item $PyHome).Target
if ($Target) { $PyHome = $Target | Select-Object -First 1 }
Copy-Item -Recurse $PyHome (Join-Path $Stage "runtime")
$Runtime = Join-Path $Stage "runtime\python.exe"

# 2. Dependencies into that runtime
Write-Host "==> Installing dependencies"
uv pip install --python $Runtime --break-system-packages -r (Join-Path $Repo "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "dependency install failed" }

# 3. App files
Write-Host "==> Copying app"
$App = Join-Path $Stage "app"
New-Item -ItemType Directory -Force $App | Out-Null
foreach ($item in @("app.py", "desktop_settings.py", "engine", "ui", "data", "docs", ".streamlit", "LICENSE")) {
    Copy-Item -Recurse (Join-Path $Repo $item) $App
}
Get-ChildItem -Recurse -Directory -Filter "__pycache__" $Stage | Remove-Item -Recurse -Force
Copy-Item (Join-Path $PSScriptRoot "launcher.pyw") $Stage
& $Runtime (Join-Path $PSScriptRoot "make_icon.py") (Join-Path $Stage "paiper.ico")

# 4. Precompile for a faster first start
& $Runtime -m compileall -q -j 0 $Stage | Out-Null

# 5. Installer
Write-Host "==> Compiling installer"
$Iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
          "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
          "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) { throw "Inno Setup 6 not found. Install it with: winget install JRSoftware.InnoSetup --scope user" }
& $Iscc "/DStageDir=$Stage" "/DOutputDir=$Dist" "/DAppVersion=$Version" (Join-Path $PSScriptRoot "paiper.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
Write-Host "==> Done: $Dist\pAIper-Setup-$Version.exe"
