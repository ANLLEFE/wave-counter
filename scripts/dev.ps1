[CmdletBinding()]
param(
    [ValidateSet('Start', 'Stop', 'Restart', 'Status', 'Health')]
    [string] $Action = 'Status'
)

$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') {
    throw 'This development workflow requires Windows.'
}

$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$runner = Join-Path $PSScriptRoot 'dev_server.py'
$runtime = Join-Path $root '.tooling/dev-server'
$stopFile = Join-Path $runtime 'stop'
$logFile = Join-Path $runtime 'stderr.log'
$url = 'http://127.0.0.1:8000'

function Get-ListenerIds {
    # The CIM TCP state 2 means Listen, regardless of the Windows display language.
    Get-CimInstance -Namespace root/StandardCimv2 -ClassName MSFT_NetTCPConnection `
        -Filter 'LocalPort = 8000 AND State = 2' |
        Select-Object -ExpandProperty OwningProcess -Unique
}

function Get-ManagedProcesses {
    $runnerPattern = '\s+"?' + [regex]::Escape($runner) + '"?$'
    Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
        Where-Object { $_.CommandLine -match $runnerPattern }
}

function Get-ManagedListener {
    $listenerIds = @(Get-ListenerIds)
    $managedIds = @(Get-ManagedProcesses | ForEach-Object ProcessId)
    foreach ($listenerId in $listenerIds) {
        if ($listenerId -notin $managedIds) {
            $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $listenerId"
            throw "Port 8000 is occupied by PID $listenerId ($($owner.Name)) outside this workflow. Inspect its command line and stop it only if authorized."
        }
    }
    $listenerIds
}

function Test-Health {
    param([int] $ListenerId)

    $shell = Invoke-WebRequest -UseBasicParsing -Uri "$url/" -TimeoutSec 3 -MaximumRedirection 0
    $health = Invoke-WebRequest -UseBasicParsing -Uri "$url/api/v1/health/live" -TimeoutSec 3 -MaximumRedirection 0
    if ($shell.StatusCode -ne 200 -or $health.StatusCode -ne 200 -or
        ($health.Content | ConvertFrom-Json).status -cne 'live') {
        throw 'WaveCounter did not return the expected shell and liveness responses.'
    }
    Write-Host "WaveCounter PID $ListenerId at $url/ returned HTTP 200 for the shell and liveness."
}

function Start-DevServer {
    $listenerId = Get-ManagedListener
    if ($listenerId) {
        Test-Health $listenerId
        return
    }
    if (Get-ManagedProcesses) {
        throw 'WaveCounter has a managed process without a listener. Check Status or use Restart.'
    }

    $python = Join-Path $root '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw 'Run uv sync --locked from the repository root first.'
    }
    New-Item -ItemType Directory -Path $runtime -Force | Out-Null
    if (Test-Path -LiteralPath $stopFile) { Remove-Item -LiteralPath $stopFile }
    $process = Start-Process -FilePath $python -ArgumentList "-u `"$runner`"" -WorkingDirectory $root `
        -RedirectStandardOutput (Join-Path $runtime 'stdout.log') -RedirectStandardError $logFile `
        -WindowStyle Hidden -PassThru

    $deadline = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.HasExited -and $deadline.Elapsed.TotalSeconds -lt 15) {
        $listenerId = Get-ManagedListener
        if ($listenerId) {
            Test-Health $listenerId
            return
        }
        Start-Sleep -Milliseconds 250
    }
    if (-not $process.HasExited) { New-Item -ItemType File -Path $stopFile -Force | Out-Null }
    throw "WaveCounter did not start successfully. See $logFile."
}

function Stop-DevServer {
    # Also checks for foreign listeners before writing the shutdown signal.
    $null = Get-ManagedListener
    if (-not (Get-ManagedProcesses)) {
        Write-Host 'WaveCounter is stopped.'
        return
    }
    New-Item -ItemType File -Path $stopFile -Force | Out-Null
    $deadline = [Diagnostics.Stopwatch]::StartNew()
    while (Get-ManagedProcesses) {
        if ($deadline.Elapsed.TotalSeconds -ge 15) {
            throw "WaveCounter did not stop in time. See $logFile."
        }
        Start-Sleep -Milliseconds 250
    }
    Write-Host 'WaveCounter stopped.'
}

$mutex = [Threading.Mutex]::new($false, 'Global\WaveCounter-Development-Port-8000')
try {
    try {
        if (-not $mutex.WaitOne([TimeSpan]::FromSeconds(30))) {
            throw 'Another WaveCounter development command is still running.'
        }
    } catch [Threading.AbandonedMutexException] {
        # Windows transferred ownership after the previous command exited.
    }
    try {
        switch ($Action) {
            'Start' { Start-DevServer }
            'Stop' { Stop-DevServer }
            'Restart' { Stop-DevServer; Start-DevServer }
            'Status' {
                $listenerId = Get-ManagedListener
                if ($listenerId) {
                    Write-Host "WaveCounter is listening at $url/ (PID $listenerId)."
                } elseif (Get-ManagedProcesses) {
                    Write-Host "WaveCounter has a managed process without a listener. See $logFile."
                } else {
                    Write-Host 'WaveCounter is stopped. Port 8000 is free.'
                }
            }
            'Health' {
                $listenerId = Get-ManagedListener
                if (-not $listenerId) { throw 'WaveCounter is not listening on port 8000.' }
                Test-Health $listenerId
            }
        }
    } finally {
        $mutex.ReleaseMutex()
    }
} finally {
    $mutex.Dispose()
}
