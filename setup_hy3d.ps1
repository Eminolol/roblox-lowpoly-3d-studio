<#
.SYNOPSIS
    Automatically downloads and extracts YanWenKun/Hunyuan3D-2-WinPortable (v4-cu129)
    for NVIDIA Ampere/Ada/Blackwell GPUs (RTX 30/40/50 series) and sets HY3D_ROOT.
.PARAMETER TargetParent
    Parent folder where Hunyuan3D2_WinPortable will be extracted (default: D:\AI if D:\ exists, else C:\AI).
.PARAMETER CudaPack
    'cu129' for RTX 30/40/50 (Ampere+), or 'cu126' for RTX 20 / GTX 16/10 series.
#>
param(
    [string]$TargetParent = $(if (Test-Path "D:\") { "D:\AI" } else { "C:\AI" }),
    [ValidateSet("cu129", "cu126")]
    [string]$CudaPack = "cu129"
)

$ErrorActionPreference = 'Stop'
$DlDir = Join-Path $TargetParent "_downloads"
$FinalDir = Join-Path $TargetParent "Hunyuan3D2_WinPortable"

New-Item -ItemType Directory -Force $DlDir | Out-Null

Write-Host "=== Hunyuan3D-2 WinPortable Auto-Installer ($CudaPack) ===" -ForegroundColor Cyan
Write-Host "Target directory: $FinalDir" -ForegroundColor Gray

# 1. Get portable 7zr.exe (no UAC needed)
$SevenZ = Join-Path $DlDir "7zr.exe"
if (-not (Test-Path $SevenZ)) {
    Write-Host "[1/4] Downloading portable 7zr.exe..." -ForegroundColor Yellow
    curl.exe -fSL --retry 3 -o $SevenZ "https://www.7-zip.org/a/7zr.exe"
}

# 2. Download split .7z archives (~3.3 GB total)
$Tag = "v4-$CudaPack"
$BaseUrl = "https://github.com/YanWenKun/Hunyuan3D-2-WinPortable/releases/download/$Tag"
$Part1 = Join-Path $DlDir "Hunyuan3D2_WinPortable_${CudaPack}.7z.001"
$Part2 = Join-Path $DlDir "Hunyuan3D2_WinPortable_${CudaPack}.7z.002"

Write-Host "[2/4] Downloading part 1/2 (~2.0 GB)..." -ForegroundColor Yellow
curl.exe -fSL --retry 5 -C - -o $Part1 "$BaseUrl/Hunyuan3D2_WinPortable_${CudaPack}.7z.001"

Write-Host "[2/4] Downloading part 2/2 (~1.3 GB)..." -ForegroundColor Yellow
curl.exe -fSL --retry 5 -C - -o $Part2 "$BaseUrl/Hunyuan3D2_WinPortable_${CudaPack}.7z.002"

# 3. Extract
Write-Host "[3/4] Extracting to $TargetParent (this may take a few minutes)..." -ForegroundColor Yellow
& $SevenZ x $Part1 "-o$TargetParent" -y
if ($LASTEXITCODE -ne 0) { throw "7zr extraction failed with code $LASTEXITCODE" }

# 4. Set HY3D_ROOT & clean temporary archives
Write-Host "[4/4] Setting HY3D_ROOT user environment variable and cleaning temporary archives..." -ForegroundColor Yellow
[Environment]::SetEnvironmentVariable("HY3D_ROOT", $FinalDir, "User")
$env:HY3D_ROOT = $FinalDir
Remove-Item -Recurse -Force $DlDir

Write-Host "[OK] Hunyuan3D-2 WinPortable installed at: $FinalDir" -ForegroundColor Green
Write-Host "Restart your terminal so HY3D_ROOT is active everywhere." -ForegroundColor Gray
