<#
.SYNOPSIS
    Installs the roblox-lowpoly-3d skill globally for Google Antigravity
    (and optionally Claude Code) and checks local prerequisites.
#>
param(
    [switch]$AlsoClaude
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillSrc = Join-Path $RepoRoot "skills\roblox-lowpoly-3d"

# Install for Antigravity global discovery (~/.gemini/config/skills/)
$AgyDest = Join-Path $HOME ".gemini\config\skills\roblox-lowpoly-3d"
New-Item -ItemType Directory -Force $AgyDest | Out-Null
Copy-Item -Recurse -Force "$SkillSrc\*" $AgyDest
Write-Host "[OK] Installed Antigravity skill at: $AgyDest" -ForegroundColor Green

if ($AlsoClaude) {
    $ClaudeDest = Join-Path $HOME ".claude\skills\roblox-lowpoly-3d"
    New-Item -ItemType Directory -Force $ClaudeDest | Out-Null
    Copy-Item -Recurse -Force "$SkillSrc\*" $ClaudeDest
    Write-Host "[OK] Installed Claude Code skill at: $ClaudeDest" -ForegroundColor Green
}

Write-Host ""
Write-Host "Running environment check..." -ForegroundColor Cyan
& (Join-Path $AgyDest "scripts\check_setup.ps1")
