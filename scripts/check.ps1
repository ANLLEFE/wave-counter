[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
if (Test-Path Variable:PSNativeCommandUseErrorActionPreference) {
    $PSNativeCommandUseErrorActionPreference = $false
}

$npmCommand = if ($env:OS -eq 'Windows_NT') { 'npm.cmd' } else { 'npm' }
$failures = [System.Collections.Generic.List[string]]::new()

function Invoke-QualityCheck {
    param(
        [string] $Name,
        [string] $Executable,
        [string[]] $Arguments
    )

    Write-Host "Checking $Name"
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        $failures.Add("$Name (exit $LASTEXITCODE)")
    }
}

Push-Location -LiteralPath (Join-Path $PSScriptRoot '..')
try {
    Invoke-QualityCheck 'Python lockfile' 'uv' @('lock', '--check')
    Invoke-QualityCheck 'Python lint' 'uv' @('run', '--locked', '--no-sync', 'ruff', 'check', '.')
    Invoke-QualityCheck 'Python formatting' 'uv' @('run', '--locked', '--no-sync', 'ruff', 'format', '--check', '.')
    Invoke-QualityCheck 'Python types' 'uv' @('run', '--locked', '--no-sync', 'mypy', '.')
    Invoke-QualityCheck 'Python tests' 'uv' @('run', '--locked', '--no-sync', 'pytest')
    Invoke-QualityCheck 'JavaScript lint' $npmCommand @('run', 'lint')
    Invoke-QualityCheck 'frontend formatting' $npmCommand @('run', 'format:check')
    Invoke-QualityCheck 'JavaScript tests' $npmCommand @('test')
    Invoke-QualityCheck 'browser smoke test' $npmCommand @('run', 'test:browser')
    Invoke-QualityCheck 'Python security lint' 'uv' @('run', '--locked', '--no-sync', 'bandit', '-c', 'pyproject.toml', '-r', '.')
    Invoke-QualityCheck 'Python dependency audit' 'uv' @('run', '--locked', '--no-sync', 'pip-audit', '--strict')
    Invoke-QualityCheck 'JavaScript dependency audit' $npmCommand @('run', 'audit')
} finally {
    Pop-Location
}

if ($failures.Count -gt 0) {
    $failureSummary = $failures -join ', '
    throw "Quality checks failed for $failureSummary"
}
