# Run inside the disposable N15 checkout after the Windows suites.
param([Parameter(Mandatory)][string]$Source,[Parameter(Mandatory)][string]$Lab)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
if((git rev-parse HEAD) -ne '552f2a67115de3059dda6f0def6032912c61b811' -or (Resolve-Path $Source).Path -eq $PWD.Path){throw 'disposable N15 checkout required'}
function Wait-Suite([string]$key){
    while(!(Test-Path "target/$key.exit")){Start-Sleep 10}
    if((Get-Content "target/$key.exit") -ne 0){throw $key}
}
Wait-Suite 'cases16arm'
Wait-Suite 'cases16ia32'
python -B tools/n15/examples.py arm --life --defaults *>target/reload16.log
if($LASTEXITCODE){throw 'reload'}
python -B tools/n15/trace.py *>target/activity16.log
Set-Content target/activity16.exit $LASTEXITCODE
if($LASTEXITCODE){throw 'activity'}
Wait-Suite 'n14/accept'
# Preserve prior pairs in the disposable checkout, do not resume them.
$stash=New-Item -ItemType Directory target/old-pairs
foreach($a in 'arm','ia32'){
    foreach($k in 'edge','held'){
        Move-Item -LiteralPath "results/open-assembly/n15/pairs-$a-$k.json" -Destination $stash.FullName
    }
}
python -B tools/n15/pairs.py *>target/timing16.log
Set-Content target/timing16.exit $LASTEXITCODE
if($LASTEXITCODE){throw 'timing'}
python -B "$Source/tools/n16/regression.py" $Lab "$Source/results/open-assembly/n16"
if($LASTEXITCODE){throw 'regression'}
Push-Location $Source
try {
    python -B tools/n16/paired.py *>target/n16/paired.log
    if($LASTEXITCODE){throw 'cold timing'}
} finally {Pop-Location}
