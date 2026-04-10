param(
    [Parameter(Position = 0)]
    [string]$Message = "Update scripts"
)

$ErrorActionPreference = "Stop"

function Require-Git {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Error "Git is not installed or not on PATH."
    }
}

Require-Git

Set-Location -LiteralPath $PSScriptRoot

Write-Host ""
Write-Host "Repository:" (Get-Location)
Write-Host ""

git status

$statusOutput = git status --porcelain
if (-not $statusOutput) {
    Write-Host ""
    Write-Host "No changes to commit."
    exit 0
}

Write-Host ""
Write-Host "Staging changes..."
git add .

Write-Host ""
Write-Host "Creating commit..."
git commit -m $Message

Write-Host ""
Write-Host "Syncing with remote..."
git pull origin main --rebase

Write-Host ""
Write-Host "Pushing to GitHub..."
git push

Write-Host ""
Write-Host "Backup complete."
