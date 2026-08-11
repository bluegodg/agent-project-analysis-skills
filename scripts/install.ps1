[CmdletBinding()]
param(
    [string]$Destination,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$repositoryRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$sourceRoot = Join-Path $repositoryRoot 'skills'
$checker = Join-Path $repositoryRoot 'scripts\check_repository.py'
$pythonCommand = Get-Command python -ErrorAction Stop

& $pythonCommand.Source $checker
if ($LASTEXITCODE -ne 0) {
    throw 'Repository package validation failed; no installed Skill was changed.'
}

if (-not $Destination) {
    if ($env:CODEX_HOME) {
        $Destination = Join-Path $env:CODEX_HOME 'skills'
    }
    else {
        $userProfilePath = [Environment]::GetFolderPath('UserProfile')
        $Destination = Join-Path $userProfilePath '.codex\skills'
    }
}

$destinationRoot = [IO.Path]::GetFullPath($Destination)
New-Item -ItemType Directory -Path $destinationRoot -Force | Out-Null

$skillNames = @('analyze-agent-project', 'compare-agent-projects')
$timestamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
$backups = @()

foreach ($skillName in $skillNames) {
    $source = [IO.Path]::GetFullPath((Join-Path $sourceRoot $skillName))
    $target = [IO.Path]::GetFullPath((Join-Path $destinationRoot $skillName))

    if (-not (Test-Path -LiteralPath (Join-Path $source 'SKILL.md') -PathType Leaf)) {
        throw "Skill package is incomplete: $source"
    }
    if ([IO.Path]::GetDirectoryName($target) -ne $destinationRoot) {
        throw "Resolved target escaped the destination root: $target"
    }

    if (Test-Path -LiteralPath $target) {
        if (-not $Force) {
            throw "Target already exists: $target. Re-run with -Force to move it to a timestamped backup."
        }
        $backup = "$target.backup-$timestamp"
        if (Test-Path -LiteralPath $backup) {
            throw "Backup target already exists: $backup"
        }
        Move-Item -LiteralPath $target -Destination $backup
        $backups += $backup
    }

    $declaredFiles = @(& $pythonCommand.Source $checker --list-skill-files $skillName)
    if ($LASTEXITCODE -ne 0 -or $declaredFiles.Count -eq 0) {
        throw "Could not load the declared package manifest for $skillName"
    }
    New-Item -ItemType Directory -Path $target | Out-Null
    $declaredFiles | ForEach-Object {
        $relative = $_
        $sourceFile = Join-Path $source $relative
        if (-not (Test-Path -LiteralPath $sourceFile -PathType Leaf)) {
            throw "Declared Skill file is missing: $sourceFile"
        }
        $destinationFile = Join-Path $target $relative
        $destinationDirectory = [IO.Path]::GetDirectoryName($destinationFile)
        New-Item -ItemType Directory -Path $destinationDirectory -Force | Out-Null
        Copy-Item -LiteralPath $sourceFile -Destination $destinationFile
    }
    Write-Host "Installed $skillName -> $target"
}

if ($backups.Count -gt 0) {
    Write-Host 'Previous installations were moved to:'
    $backups | ForEach-Object { Write-Host "  $_" }
}
