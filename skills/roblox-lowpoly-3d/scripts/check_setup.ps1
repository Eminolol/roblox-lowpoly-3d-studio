<#
.SYNOPSIS
    Checks that Blender, Python+Pillow, NVIDIA GPU, and Hunyuan3D-2 WinPortable are ready.
#>
param(
    [string]$Hy3dRoot = $env:HY3D_ROOT
)

$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== Roblox Low-Poly 3D Pipeline: Setup Check ===" -ForegroundColor Cyan

# 1. Blender
$blenderCandidates = @(
    $env:BLENDER_EXE,
    (Get-Command blender).Source,
    "C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
    "D:\SteamLibrary\steamapps\common\Blender\blender.exe"
) + (Get-ChildItem "C:\Program Files\Blender Foundation\*\blender.exe" | Select-Object -ExpandProperty FullName)

$blenderExe = $blenderCandidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if ($blenderExe) {
    $bver = (& $blenderExe --version | Select-Object -First 1)
    Write-Host "[OK] Blender: $bver ($blenderExe)" -ForegroundColor Green
} else {
    Write-Host "[MISSING] Blender 4.2+ not found. Set BLENDER_EXE env var or install Blender." -ForegroundColor Red
}

# 2. Python + Pillow
$pyVer = (& python --version 2>&1)
$pilVer = (& python -c "import PIL; print(PIL.__version__)" 2>&1)
if ($LASTEXITCODE -eq 0 -and $pilVer) {
    Write-Host "[OK] Python: $pyVer | Pillow: $pilVer" -ForegroundColor Green
} else {
    Write-Host "[WARN] Python or Pillow missing. Run: pip install pillow" -ForegroundColor Yellow
}

# 3. GPU check
$gpu = Get-CimInstance Win32_VideoController | Where-Object { $_.Name -like '*NVIDIA*' } | Select-Object -First 1
if ($gpu) {
    Write-Host "[OK] GPU: $($gpu.Name)" -ForegroundColor Green
} else {
    Write-Host "[WARN] NVIDIA GPU not detected via WMI." -ForegroundColor Yellow
}

# 4. Hunyuan3D-2 WinPortable
$hyCandidates = @(
    $Hy3dRoot,
    "D:\AI\Hunyuan3D2_WinPortable",
    "D:\Hunyuan3D2_WinPortable",
    "C:\AI\Hunyuan3D2_WinPortable",
    "C:\Hunyuan3D2_WinPortable",
    "C:\Hunyuan3D",
    "D:\Hunyuan3D"
) | Where-Object { $_ -and (Test-Path $_) }

$foundHy = $null
foreach ($cand in $hyCandidates) {
    if (Test-Path (Join-Path $cand "python_standalone\python.exe")) {
        $foundHy = $cand
        break
    }
}

if ($foundHy) {
    Write-Host "[OK] Hunyuan3D-2 WinPortable: $foundHy" -ForegroundColor Green
} else {
    Write-Host "[MISSING] Hunyuan3D-2 WinPortable not found." -ForegroundColor Yellow
    Write-Host "  Download v4-cu129 (both .001 and .002) from:" -ForegroundColor Gray
    Write-Host "  https://github.com/YanWenKun/Hunyuan3D-2-WinPortable/releases/tag/v4-cu129" -ForegroundColor Gray
    Write-Host "  Extract .001 with 7-Zip to D:\AI\Hunyuan3D2_WinPortable (or C:\AI\Hunyuan3D2_WinPortable)" -ForegroundColor Gray
    Write-Host "  Then set: [Environment]::SetEnvironmentVariable('HY3D_ROOT', 'D:\AI\Hunyuan3D2_WinPortable', 'User')" -ForegroundColor Gray
}
