param([ValidateSet('start','stop')][string]$Action)
$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$logs = Join-Path $project 'logs'
$statePath = Join-Path $logs 'services.json'
$env:PYTHONUTF8 = '1'
$env:OMP_NUM_THREADS = '2'
New-Item -ItemType Directory -Path $logs -Force | Out-Null

function Resolve-OwnedProcess($Entry) {
    $process = Get-Process -Id $Entry.pid -ErrorAction SilentlyContinue
    if ($process -and [Math]::Abs($process.StartTime.ToUniversalTime().Ticks - [long]$Entry.ticks) -lt 100000) {
        return $process
    }
}

function Start-ProjectService($Name, $Executable, $CommandArguments, $WorkingDirectory) {
    $process = Start-Process -FilePath $Executable -ArgumentList $CommandArguments -WorkingDirectory $WorkingDirectory -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs "$Name.out.log") -RedirectStandardError (Join-Path $logs "$Name.err.log")
    return [PSCustomObject]@{name=$Name;pid=$process.Id;ticks=$process.StartTime.ToUniversalTime().Ticks.ToString()}
}

$known = @()
if (Test-Path -LiteralPath $statePath) {
    $saved = Get-Content -Raw -LiteralPath $statePath | ConvertFrom-Json
    foreach ($entry in $saved) { $known += $entry }
}
if ($Action -eq 'stop') {
    foreach ($entry in $known) {
        $owned = Resolve-OwnedProcess $entry
        if ($owned) {
            & taskkill.exe /PID $owned.Id /T /F | Out-Null
            if (!$owned.WaitForExit(4000)) { throw "Tien trinh $($entry.name) chua dung." }
        }
    }
    if (Test-Path -LiteralPath $statePath) { Remove-Item -LiteralPath $statePath }
    Write-Output 'Da dung cac tien trinh cua PC Insight AI.'
    exit 0
}

$python = Join-Path $project '.venv\Scripts\python.exe'
$front = Join-Path $project 'frontend'
if (!(Test-Path -LiteralPath $python) -or !(Test-Path -LiteralPath (Join-Path $front 'node_modules\vite\bin\vite.js'))) {
    throw 'Hay chay setup.bat de cai dat PC Insight AI.'
}
$ports = @{8000='backend';5173='frontend'}
foreach ($port in 8000,5173) {
    if ((Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) -and !($known | Where-Object { $_.name -eq $ports[$port] -and (Resolve-OwnedProcess $_) })) {
        throw "Cong $port dang duoc su dung. Kiem tra tien trinh dang chay truoc khi khoi dong."
    }
}
$definitions = @(
    @{name='backend'; exe=$python; arg='-m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000'; cwd=$project},
    @{name='frontend'; exe=(Get-Command node.exe).Source; arg='node_modules/vite/bin/vite.js'; cwd=$front},
    @{name='worker'; exe=$python; arg='-m pipeline.worker'; cwd=$project}
)
foreach ($definition in $definitions) {
    $name = $definition.name
    if ($known | Where-Object { $_.name -eq $name -and (Resolve-OwnedProcess $_) }) { continue }
    $known = @($known | Where-Object { $_.name -ne $name })
    $known += Start-ProjectService $name $definition.exe $definition.arg $definition.cwd
    ConvertTo-Json -InputObject $known -Compress | Set-Content -LiteralPath $statePath -Encoding UTF8
}
$ready = $false
for ($i = 0; $i -lt 20; $i++) {
    try {
        $api = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 2
        $site = Invoke-WebRequest -Uri 'http://127.0.0.1:5173/' -UseBasicParsing -TimeoutSec 2
        if ($api.status -eq 'ok' -and $site.StatusCode -eq 200) { $ready = $true; break }
    } catch { }
    Start-Sleep -Seconds 1
}
if (!$ready) { throw "Kiem tra log tai $logs. Website chua san sang." }
if (!($known | Where-Object { $_.name -eq 'worker' -and (Resolve-OwnedProcess $_) })) { throw "Worker chua san sang. Kiem tra log tai $logs." }
Write-Output 'Website   http://127.0.0.1:5173/'
Write-Output 'Swagger   http://127.0.0.1:8000/docs'
